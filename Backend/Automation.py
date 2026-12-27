import asyncio
import os
import re
import subprocess
import webbrowser
from typing import List, Optional

import keyboard
import requests
from AppOpener import close as app_close, open as app_open
from dotenv import dotenv_values
from groq import Groq
from pywhatkit import playonyt
from rich import print

env_vars = dotenv_values(".env")
GroqAPIKey = (env_vars.get("GroqAPIKey") or "").strip()
GroqModel = (env_vars.get("GroqModel") or "llama-3.3-70b-versatile").strip()
Username = (env_vars.get("Username") or "Shivam Patel").strip()
Assistantname = (env_vars.get("Assistantname") or "subbu").strip()

WEB_APPS = {
    "youtube": "https://www.youtube.com",
    "yt": "https://www.youtube.com",
    "instagram": "https://www.instagram.com",
    "insta": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "fb": "https://www.facebook.com",
    "whatsapp": "https://web.whatsapp.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "chatgpt": "https://chatgpt.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "linkedin": "https://www.linkedin.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
}

client: Optional[Groq] = Groq(api_key=GroqAPIKey) if GroqAPIKey else None
messages: List[dict] = []

SystemChatBot = [
    {
        "role": "system",
        "content": (
            f"Hello, I am {Username}. You are {Assistantname}, a helpful content writer. "
            "Write letters, codes, applications, notes, essays, and poems clearly."
        ),
    }
]

os.makedirs("Data", exist_ok=True)


def GoogleSearch(Topic: str) -> bool:
    query = Topic.strip()
    if not query:
        return False
    url = f"https://www.google.com/search?q={requests.utils.quote(query)}"
    webbrowser.open(url)
    return True


def Content(Topic: str) -> bool:
    clean_topic = Topic.replace("content", "", 1).strip() or Topic.strip()
    safe_name = "".join(ch if ch.isalnum() or ch in (" ", "_", "-") else "_" for ch in clean_topic).strip()
    file_path = os.path.join("Data", f"{safe_name.lower().replace(' ', '_')}.txt")

    def OpenNotepad(path: str) -> None:
        subprocess.Popen(["notepad.exe", path])

    def ContentWriterAI(prompt: str) -> str:
        if client is None:
            msg = f"{clean_topic}\n\n(GroqAPIKey is missing in .env)"
            print("[red]GroqAPIKey missing in .env[/red]")
            return msg

        try:
            messages.append({"role": "user", "content": prompt})
            completion = client.chat.completions.create(
                model=GroqModel,
                messages=SystemChatBot + messages,
                max_tokens=2048,
                temperature=0.7,
                top_p=1,
                stream=True,
            )

            answer = ""
            for chunk in completion:
                delta = chunk.choices[0].delta.content if chunk.choices and chunk.choices[0].delta else None
                if delta:
                    answer += delta

            answer = answer.replace("</s>", "").strip()
            messages.append({"role": "assistant", "content": answer})
            return answer
        except Exception as e:
            print(f"[red]ContentWriterAI error:[/red] {e}")
            return f"{clean_topic}\n\n(Error generating content: {e})"

    content_by_ai = ContentWriterAI(clean_topic)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content_by_ai)

    OpenNotepad(file_path)
    return True


def YouTubeSearch(Topic: str) -> bool:
    query = Topic.strip()
    if not query:
        return False
    url = f"https://www.youtube.com/results?search_query={requests.utils.quote(query)}"
    webbrowser.open(url)
    return True


def PlayYoutube(query: str) -> bool:
    clean = query.strip()
    if not clean:
        return False

    search_query = f"{clean} official video" if "song" in clean.lower() else clean

    try:
        search_url = f"https://www.youtube.com/results?search_query={requests.utils.quote(search_query)}"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }
        resp = requests.get(search_url, headers=headers, timeout=10)
        if resp.status_code == 200:
            ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)
            for vid in ids:
                if f"/shorts/{vid}" not in resp.text:
                    webbrowser.open(f"https://www.youtube.com/watch?v={vid}")
                    return True
    except Exception as e:
        print(f"[yellow]PlayYoutube fallback:[/yellow] {e}")

    try:
        playonyt(search_query)
        return True
    except Exception:
        YouTubeSearch(search_query)
        return False


def OpenApp(app: str) -> bool:
    app_name = app.strip()
    if not app_name:
        return False

    lower = app_name.lower()

    if lower.startswith(("http://", "https://")):
        webbrowser.open(app_name)
        return True

    for key, url in WEB_APPS.items():
        if lower == key or lower.endswith(f" {key}"):
            webbrowser.open(url)
            return True

    try:
        app_open(app_name, match_closest=True, output=True, throw_error=True)
        return True
    except Exception:
        pass

    if "." in app_name and " " not in app_name:
        webbrowser.open(f"https://{app_name}")
    else:
        webbrowser.open(f"https://www.google.com/search?q={requests.utils.quote(app_name)}")
    return True


def CloseApp(app: str) -> bool:
    app_name = app.strip().lower()
    if "chrome" in app_name:
        return False
    try:
        app_close(app_name, match_closest=True, output=True, throw_error=True)
        return True
    except Exception:
        return False


def System(command: str) -> bool:
    cmd = command.strip().lower()

    if cmd in ("mute", "unmute"):
        keyboard.press_and_release("volume mute")
    elif cmd == "volume up":
        keyboard.press_and_release("volume up")
    elif cmd == "volume down":
        keyboard.press_and_release("volume down")
    return True


async def TranslateAndExecute(commands: List[str]):
    funcs = []

    for command in commands:
        cmd = command.strip()
        lower = cmd.lower()

        if lower.startswith("open "):
            if "open it" in lower or "open file" in lower:
                continue
            funcs.append(asyncio.to_thread(OpenApp, cmd[5:].strip()))

        elif lower.startswith("close "):
            funcs.append(asyncio.to_thread(CloseApp, cmd[6:].strip()))

        elif lower.startswith("play "):
            funcs.append(asyncio.to_thread(PlayYoutube, cmd[5:].strip()))

        elif lower.startswith("content "):
            funcs.append(asyncio.to_thread(Content, cmd[8:].strip()))

        elif lower.startswith("google search "):
            funcs.append(asyncio.to_thread(GoogleSearch, cmd[14:].strip()))

        elif lower.startswith("youtube search "):
            funcs.append(asyncio.to_thread(YouTubeSearch, cmd[15:].strip()))

        elif lower.startswith("system "):
            funcs.append(asyncio.to_thread(System, cmd[7:].strip()))

        else:
            print(f"[yellow]No Function Found for:[/yellow] {command}")

    if funcs:
        results = await asyncio.gather(*funcs, return_exceptions=True)
        for result in results:
            yield result


async def Automation(commands: List[str]) -> bool:
    async for _ in TranslateAndExecute(commands):
        pass
    return True


def _split_commands(raw: str) -> List[str]:
    parts = [p.strip() for p in re.split(r"\s+and\s+|,\s*", raw.strip(), flags=re.IGNORECASE) if p.strip()]
    return parts or [raw.strip()]


def _normalize_one_command(raw: str) -> str:
    text = raw.strip()
    lower = text.lower()

    if lower.startswith("ओपन "):
        return "open " + text[5:].strip()
    if lower.startswith("बंद करो "):
        return "close " + text[8:].strip()

    content_keywords = ("application", "letter", "essay", "leave", "resume", "email", "poem", "notes")
    if lower.startswith(("content ", "write ", "draft ", "make ", "likho ", "likh do ")):
        if lower.startswith("content "):
            return text
        if any(k in lower for k in content_keywords) or lower.startswith(("likho ", "likh do ")):
            return "content " + text

    if lower.startswith("play "):
        cleaned = lower.removeprefix("play ").strip()
        for filler in (" kar do", " karo", " chalao", " laga do"):
            if cleaned.endswith(filler):
                cleaned = cleaned[: -len(filler)].strip()
        if cleaned in ("any song", "a song", "some song", "koi gana", "koi song"):
            cleaned = "hindi hit songs"
        return "play " + cleaned

    if " play " in lower or lower.endswith((" play kar do", " play karo", " chalao")):
        cleaned = lower.replace("ka latest video", "latest video")
        for phrase in ("play kar do", "play karo", "chalao", "laga do"):
            cleaned = cleaned.replace(phrase, "").strip()
        return "play " + cleaned

    return text


if __name__ == "__main__":
    print(f"[cyan]{Assistantname} Automation ready.[/cyan] Type 'exit' to quit.")
    while True:
        try:
            user_cmd = input("Command: ").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if not user_cmd:
            continue
        if user_cmd.lower() in ("exit", "quit"):
            break

        cmds = [_normalize_one_command(p) for p in _split_commands(user_cmd)]
        asyncio.run(Automation(cmds))