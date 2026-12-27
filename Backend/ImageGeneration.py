import asyncio
import base64
import io
import os
import re
from random import randint
from time import sleep
from typing import Optional

import requests
from dotenv import dotenv_values
from PIL import Image, UnidentifiedImageError

DATA_DIR = "Data"
DATA_FILE = os.path.join("Frontend", "Files", "ImageGeneration.data")

env_vars = dotenv_values(".env")
HF_API_KEY = (env_vars.get("HuggingFaceAPIKey") or "").strip()
IMAGE_GEN_API = (env_vars.get("ImageGenAPI") or "").strip()

MODEL_ID = (env_vars.get("HuggingFaceImageModel") or "black-forest-labs/FLUX.1-schnell").strip()
ROUTER_IMAGES_URL = "https://router.huggingface.co/v1/images/generations"
HF_INFERENCE_URL = f"https://router.huggingface.co/hf-inference/models/{MODEL_ID}"

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)


def _safe_prefix(prompt: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", prompt.strip()).strip("_")
    return cleaned or "generated_image"


def _is_valid_image_bytes(data: Optional[bytes]) -> bool:
    if not data or len(data) < 1024:
        return False
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        return True
    except (IOError, UnidentifiedImageError, Exception):
        return False


def open_images(prompt: str) -> None:
    prefix = _safe_prefix(prompt)
    files = [f"{prefix}{i}.jpg" for i in range(1, 5)]

    for jpg_file in files:
        image_path = os.path.join(DATA_DIR, jpg_file)
        if not os.path.exists(image_path):
            print(f"Missing image: {image_path}")
            continue
        try:
            with Image.open(image_path) as img:
                img.verify()
            img = Image.open(image_path)
            print(f"Opening image: {image_path}")
            img.show()
            sleep(1)
        except (IOError, UnidentifiedImageError) as exc:
            print(f"Unable to open {image_path}: {exc}")


async def query(payload: dict) -> Optional[bytes]:
    prompt_text = (payload.get("inputs") or "").strip()
    seed = randint(0, 1000000)

    # 1. Try Hugging Face Router OpenAI-compatible images endpoint
    if HF_API_KEY:
        headers = {
            "Authorization": f"Bearer {HF_API_KEY}",
            "Content-Type": "application/json",
        }
        try:
            resp = await asyncio.to_thread(
                requests.post,
                ROUTER_IMAGES_URL,
                headers=headers,
                json={
                    "model": MODEL_ID,
                    "prompt": prompt_text,
                    "n": 1,
                    "size": "1024x1024",
                },
                timeout=60,
            )
            if resp.status_code == 200:
                data = resp.json()
                item = (data.get("data") or [{}])[0]
                img_bytes: Optional[bytes] = None
                if item.get("b64_json"):
                    img_bytes = base64.b64decode(item["b64_json"])
                elif item.get("url"):
                    img_resp = await asyncio.to_thread(requests.get, item["url"], timeout=60)
                    if img_resp.status_code == 200:
                        img_bytes = img_resp.content
                if _is_valid_image_bytes(img_bytes):
                    return img_bytes
        except Exception:
            pass

        # 2. Try Hugging Face hf-inference router endpoint
        try:
            response = await asyncio.to_thread(
                requests.post,
                HF_INFERENCE_URL,
                headers={"Authorization": f"Bearer {HF_API_KEY}"},
                json=payload,
                timeout=60,
            )
            ctype = (response.headers.get("Content-Type") or "").lower()
            if response.status_code == 200 and "image" in ctype and _is_valid_image_bytes(response.content):
                return response.content
        except Exception:
            pass

    # 3. Fallback: ImageGenAPI template from .env or Pollinations
    encoded_prompt = requests.utils.quote(prompt_text)
    if IMAGE_GEN_API:
        try:
            url = IMAGE_GEN_API.format(prompt=encoded_prompt, seed=seed)
        except Exception:
            url = IMAGE_GEN_API
    else:
        url = (
            f"https://image.pollinations.ai/prompt/{encoded_prompt}"
            f"?width=1024&height=1024&seed={seed}&nologo=true"
        )

    try:
        img_resp = await asyncio.to_thread(requests.get, url, timeout=90)
        if img_resp.status_code == 200 and _is_valid_image_bytes(img_resp.content):
            return img_resp.content
        print(f"Fallback image error: {img_resp.status_code}")
    except Exception as exc:
        print(f"Fallback image exception: {exc}")

    return None


async def generate_images(prompt: str) -> int:
    prefix = _safe_prefix(prompt)
    tasks = []

    for _ in range(4):
        payload = {
            "inputs": (
                f"{prompt}, quality=4K, sharpness=maximum, Ultra High details, "
                f"high resolution, seed = {randint(0, 1000000)}"
            )
        }
        tasks.append(asyncio.create_task(query(payload)))

    image_bytes_list = await asyncio.gather(*tasks)
    saved_count = 0

    for i, image_bytes in enumerate(image_bytes_list):
        if not _is_valid_image_bytes(image_bytes):
            continue
        out_path = os.path.join(DATA_DIR, f"{prefix}{i + 1}.jpg")
        with open(out_path, "wb") as f:
            f.write(image_bytes)
        saved_count += 1

    return saved_count


def GenerateImages(prompt: str) -> int:
    saved = asyncio.run(generate_images(prompt))
    if saved > 0:
        open_images(prompt)
    else:
        print("No valid images were generated; skipping Image.show().")
    return saved


def monitor_loop() -> None:
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            f.write("False,False")

    while True:
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = f.read().strip()

            parts = [p.strip() for p in data.split(",", 1)]
            if len(parts) != 2:
                sleep(1)
                continue

            prompt, status = parts
            if status.lower() == "true":
                print("Generating Images ...")
                saved = GenerateImages(prompt=prompt)

                with open(DATA_FILE, "w", encoding="utf-8") as f:
                    f.write("False,False")

                if saved > 0:
                    break
                sleep(3)
            else:
                sleep(1)

        except KeyboardInterrupt:
            print("Stopped by user.")
            break
        except Exception as exc:
            print(f"Monitor error: {exc}")
            sleep(2)


if __name__ == "__main__":
    monitor_loop()