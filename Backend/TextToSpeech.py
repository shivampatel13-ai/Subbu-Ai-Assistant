import asyncio
import os
import random
import threading
import uuid
import edge_tts
import pygame
from dotenv import dotenv_values

env_vars = dotenv_values(".env")
AssistantVoice = (env_vars.get("AssistantVoice") or "en-GB-RyanNeural").strip()
AssistantVoiceHi = (env_vars.get("AssistantVoiceHi") or "hi-IN-MadhurNeural").strip()

os.makedirs("Data", exist_ok=True)
DATA_DIR = "Data"
SPEECH_FILE = os.path.join(DATA_DIR, "speech.mp3")

_mixer_lock = threading.Lock()
_mixer_ready = False

_HINGLISH_MAP = {
    "mera": "मेरा",
    "meri": "मेरी",
    "mere": "मेरे",
    "naam": "नाम",
    "hai": "है",
    "hain": "हैं",
    "hoon": "हूँ",
    "hun": "हूँ",
    "kaise": "कैसे",
    "ho": "हो",
    "kya": "क्या",
    "hello": "हेलो",
}


def _normalize_hinglish(text: str) -> str:
    tokens = text.split()
    hindi_hits = sum(1 for t in tokens if t.strip(".,!?").lower() in _HINGLISH_MAP)
    if hindi_hits >= 2:
        return " ".join(
            _HINGLISH_MAP.get(t.strip(".,!?").lower(), t)
            for t in tokens
        )
    return text


def _ensure_mixer() -> bool:
    global _mixer_ready
    with _mixer_lock:
        if _mixer_ready and pygame.mixer.get_init():
            return True
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            _mixer_ready = True
            return True
        except Exception as e:
            print(f"Mixer init error: {e}", flush=True)
            _mixer_ready = False
            return False


def _stop_and_unload_music() -> None:
    if not pygame.mixer.get_init():
        return
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    try:
        pygame.mixer.music.unload()
    except Exception:
        pass


def _safe_remove(path: str) -> None:
    if not path or not os.path.exists(path):
        return
    try:
        os.remove(path)
    except OSError:
        pass


def _pick_voice_and_style(text: str, voice: str = None):
    if voice:
        return voice.strip(), "+0%", "+0Hz"

    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
    if has_devanagari:
        return AssistantVoiceHi, "-2%", "-1Hz"

    return AssistantVoice, "+2%", "-2Hz"


async def _synthesize_to_path(
    text: str,
    out_path: str,
    voice: str,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await communicate.save(out_path)


def TTS(
    Text: str,
    func=lambda r=None: True,
    voice: str = None,
    rate: str = None,
    pitch: str = None,
):
    normalized_text = _normalize_hinglish(Text)
    auto_voice, auto_rate, auto_pitch = _pick_voice_and_style(normalized_text, voice)
    selected_voice = auto_voice
    selected_rate = rate if rate is not None else auto_rate
    selected_pitch = pitch if pitch is not None else auto_pitch

    _safe_remove(f"{SPEECH_FILE}.tmp")
    tmp_audio_file = os.path.join(DATA_DIR, f"speech_{uuid.uuid4().hex}.mp3")
    play_target = SPEECH_FILE
    replaced_main = False

    try:
        asyncio.run(
            _synthesize_to_path(
                normalized_text,
                tmp_audio_file,
                selected_voice,
                rate=selected_rate,
                pitch=selected_pitch,
            )
        )

        if not _ensure_mixer():
            return False

        with _mixer_lock:
            _stop_and_unload_music()
            try:
                os.replace(tmp_audio_file, SPEECH_FILE)
                replaced_main = True
                play_target = SPEECH_FILE
            except PermissionError:
                play_target = tmp_audio_file

            pygame.mixer.music.load(play_target)
            pygame.mixer.music.play()

        clock = pygame.time.Clock()
        while True:
            with _mixer_lock:
                busy = pygame.mixer.get_init() and pygame.mixer.music.get_busy()
            if not busy:
                break
            if func() is False:
                with _mixer_lock:
                    _stop_and_unload_music()
                break
            clock.tick(10)

        return True
    except Exception as e:
        print(f"TTS error: {e}", flush=True)
        return False
    finally:
        with _mixer_lock:
            _stop_and_unload_music()
        if not replaced_main:
            _safe_remove(tmp_audio_file)


def TextToSpeech(Text: str, func=lambda r=None: True):
    if not Text or not Text.strip():
        return

    Data = [str(x).strip() for x in Text.split(".") if str(x).strip()]
    responses = [
        "The rest of the result has been printed to the chat screen, kindly check it out sir.",
        "The rest of the text is now on the chat screen, sir, please check it.",
        "You can see the rest of the text on the chat screen, sir.",
        "The remaining part of the text is now on the chat screen, sir.",
        "Sir, you'll find more text on the chat screen for you to see.",
        "The rest of the answer is now on the chat screen, sir.",
        "Sir, please look at the chat screen, the rest of the answer is there.",
        "You'll find the complete answer on the chat screen, sir.",
        "The next part of the text is on the chat screen, sir.",
        "Sir, please check the chat screen for more information.",
        "There's more text on the chat screen for you, sir.",
        "Sir, take a look at the chat screen for additional text.",
        "You'll find more to read on the chat screen, sir.",
        "Sir, check the chat screen for the rest of the text.",
        "The chat screen has the rest of the text, sir.",
        "There's more to see on the chat screen, sir, please look.",
        "Sir, the chat screen holds the continuation of the text.",
        "You'll find the complete answer on the chat screen, kindly check it out sir.",
    ]

    if len(Data) > 4 and len(Text) >= 250:
        short_text = " ".join(Data[0:2]) + ". " + random.choice(responses)
        TTS(short_text, func)
    else:
        TTS(Text, func)


if __name__ == "__main__":
    try:
        while True:
            user_text = input("Enter the text: ").strip()
            if not user_text:
                continue
            TextToSpeech(user_text)
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        with _mixer_lock:
            _stop_and_unload_music()
            try:
                if pygame.mixer.get_init():
                    pygame.mixer.quit()
            except Exception:
                pass