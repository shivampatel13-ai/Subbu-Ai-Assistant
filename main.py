import asyncio
import atexit
import faulthandler
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from time import sleep
from zoneinfo import ZoneInfo
from dotenv import dotenv_values

from Backend.Automation import Automation
from Backend.Chatbot import ChatBot
from Backend.Model import FirstLayerDMM
from Backend.RealtimeSearchEngine import RealtimeSearchEngine
from Backend.SpeechToText import SpeechRecognition
from Backend.TextToSpeech import TextToSpeech
from Frontend.GUI import (
    AnswerModifier,
    GraphicalUserInterface,
    QueryModifier,
    TempDirectoryPath,
)

env_vars = dotenv_values(".env")
Username = (env_vars.get("Username") or "User").strip()
Assistantname = (env_vars.get("Assistantname") or "subbu").strip()
DefaultWeatherCity = (env_vars.get("DefaultWeatherCity") or "Khandwa").strip()
DefaultMessage = (
    f"{Username} : Hello {Assistantname}, How are you?\n"
    f"{Assistantname} : {Username}, I am doing well. How may I help you?"
)

subprocesses = []
Functions = ["open", "close", "play", "system", "content", "google search", "youtube search"]

_WEATHER_KEYWORDS = ("weather", "temperature", "forecast", "humidity", "rain", "मौसम", "बारिश", "तापमान")
_TIME_KEYWORDS = (
    "current time", "time now", "what time", "correct time",
    "time", "समय", "टाइम", "क्या टाइम", "बजे", "बज रहे", "कितना बजा", "कितने बजे", "वक्त", "घड़ी",
    "samay", "kitne baje", "kitna baja",
)
_DATE_KEYWORDS = ("today's date", "current date", "what date", "today", "तारीख", "आज", "tarikh")


def _load_ist_zone():
    try:
        return ZoneInfo("Asia/Kolkata")
    except Exception:
        return timezone(timedelta(hours=5, minutes=30), name="IST")


_IST_ZONE = _load_ist_zone()

_HINDI_MONTHS = (
    "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
    "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर",
)
_HINDI_DAYS = (
    "सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार",
)

_io_lock = threading.Lock()
_audio_lock = threading.Lock()
_exit_event = threading.Event()


def _atomic_write_text(filename: str, content: str) -> None:
    target_path = TempDirectoryPath(filename)
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    tmp_path = f"{target_path}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp"
    with _io_lock:
        try:
            with open(tmp_path, "w", encoding="utf-8") as file:
                file.write(content)
            os.replace(tmp_path, target_path)
        except OSError:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass


def _safe_read_text(filename: str, default: str = "") -> str:
    path = TempDirectoryPath(filename)
    with _io_lock:
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as file:
                return file.read().strip()
        except (OSError, PermissionError):
            return default


def _safe_set_status(status: str) -> None:
    current = _safe_read_text("Status.data", default="")
    if current != status:
        _atomic_write_text("Status.data", status)


def _safe_get_status() -> str:
    return _safe_read_text("Status.data", default="Ready")


def _safe_set_mic_status(command: str) -> None:
    _atomic_write_text("Mic.data", command)


def _safe_get_mic_status() -> str:
    val = _safe_read_text("Mic.data", default="False")
    return val if val else "False"


def _safe_show_text(text: str) -> None:
    _atomic_write_text("Responses.data", text)


def _safe_speak(text: str) -> None:
    if not text:
        return
    t0 = time.perf_counter()
    acquired = _audio_lock.acquire(timeout=15.0)
    if not acquired:
        print("TTS lock timeout; skipping duplicate audio.", flush=True)
        return
    try:
        TextToSpeech(text)
    except Exception as e:
        print(f"TTS error: {e}", flush=True)
    finally:
        _audio_lock.release()
        print(f"[TIMING] TTS: {time.perf_counter() - t0:.2f}s", flush=True)


def _ensure_data_files() -> None:
    os.makedirs("Data", exist_ok=True)
    os.makedirs(TempDirectoryPath(""), exist_ok=True)

    chatlog_path = os.path.join("Data", "ChatLog.json")
    if not os.path.exists(chatlog_path):
        with open(chatlog_path, "w", encoding="utf-8") as f:
            json.dump([], f)

    db_path = TempDirectoryPath("Database.data")
    if not os.path.exists(db_path):
        with open(db_path, "w", encoding="utf-8") as f:
            f.write("")


def ReadChatLogJson() -> list:
    _ensure_data_files()
    chatlog_path = os.path.join("Data", "ChatLog.json")
    try:
        with open(chatlog_path, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def ChatLogIntegration() -> bool:
    json_data = ReadChatLogJson()
    if not json_data:
        return False

    formatted_chatlog = ""
    for entry in json_data:
        if not isinstance(entry, dict):
            continue
        role = entry.get("role")
        content = entry.get("content", "")
        if role == "user":
            formatted_chatlog += f"{Username} : {content}\n"
        elif role == "assistant":
            formatted_chatlog += f"{Assistantname} : {content}\n"

    formatted_chatlog = AnswerModifier(formatted_chatlog).strip()
    if not formatted_chatlog:
        return False

    _atomic_write_text("Database.data", formatted_chatlog)
    return True


def ShowDefaultChatIfNoChats() -> None:
    _atomic_write_text("Database.data", "")
    _safe_show_text(DefaultMessage)


def ShowChatsOnGUI() -> None:
    _ensure_data_files()
    data = _safe_read_text("Database.data", default="")
    if data:
        _safe_show_text(data)


def InitialExecution() -> None:
    _ensure_data_files()
    _safe_set_mic_status("False")
    _safe_set_status("Available ...")
    if ChatLogIntegration():
        ShowChatsOnGUI()
    else:
        ShowDefaultChatIfNoChats()


def _cleanup_subprocesses() -> None:
    for proc in subprocesses:
        if proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass


atexit.register(_cleanup_subprocesses)


def _is_hindi_or_hinglish(query: str) -> bool:
    text = (query or "").strip()
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return True
    tokens = {t.strip(".,!?\"'").lower() for t in text.split()}
    return bool(tokens & {"kya", "hai", "kitna", "kitne", "baje", "samay", "aaj", "tarikh", "batao", "waqt"})


def _try_local_time_or_date_answer(query: str) -> str | None:
    raw = (query or "").strip()
    q = raw.lower()
    wants_time = (
        any(k in q for k in _TIME_KEYWORDS)
        or ("time" in q and "weather" not in q)
        or ("बज" in raw)
    )
    wants_date = any(k in q for k in _DATE_KEYWORDS)

    if not wants_time and not wants_date:
        return None

    now = datetime.now(_IST_ZONE)
    hindi = _is_hindi_or_hinglish(raw)
    day_hi = _HINDI_DAYS[now.weekday()]
    month_hi = _HINDI_MONTHS[now.month - 1]
    hour_12 = now.strftime("%I").lstrip("0") or "12"
    period_hi = "सुबह" if now.hour < 12 else ("दोपहर" if now.hour < 17 else ("शाम" if now.hour < 21 else "रात"))

    if wants_time and wants_date:
        if hindi:
            return f"अभी भारत में {period_hi} के {hour_12}:{now.strftime('%M')} बज रहे हैं, और आज {day_hi}, {now.day} {month_hi} {now.year} है।"
        return f"The current time in India is {now.strftime('%I:%M %p IST')} on {now.strftime('%A, %B %d, %Y')}."

    if wants_time:
        if hindi:
            return f"अभी भारत में {period_hi} के {hour_12}:{now.strftime('%M')} बज रहे हैं।"
        return f"The current time in India is {now.strftime('%I:%M %p IST')}."

    if hindi:
        return f"आज {day_hi}, {now.day} {month_hi} {now.year} है।"
    return f"Today is {now.strftime('%A, %B %d, %Y')}."


def _needs_realtime_override(query: str) -> bool:
    q = (query or "").lower().strip()
    return (
        any(k in q for k in _WEATHER_KEYWORDS)
        or any(k in q for k in _TIME_KEYWORDS)
        or any(k in q for k in _DATE_KEYWORDS)
    )


def _normalize_realtime_query(query: str) -> str:
    raw = (query or "").strip()
    q = raw.lower()
    if any(k in q for k in _WEATHER_KEYWORDS):
        has_city = bool(re.search(r"\b(in|of|at|for)\s+[a-zA-Z]+", raw))
        if not has_city and DefaultWeatherCity:
            return f"current weather in {DefaultWeatherCity}, India"
        return f"current weather {raw}"
    return raw


def _run_chatbot_safe(query: str) -> str:
    local_ans = _try_local_time_or_date_answer(query)
    if local_ans:
        return local_ans
    t0 = time.perf_counter()
    try:
        reply = ChatBot(QueryModifier(query))
        return (reply or "").strip() or "I am ready to help."
    except Exception as e:
        print(f"ChatBot error: {e}", flush=True)
        return "Sorry, I ran into a temporary issue while generating a reply."
    finally:
        print(f"[TIMING] ChatBot: {time.perf_counter() - t0:.2f}s", flush=True)


def _run_realtime_safe(query: str) -> str:
    local_ans = _try_local_time_or_date_answer(query)
    if local_ans:
        return local_ans
    t0 = time.perf_counter()
    try:
        normalized = _normalize_realtime_query(query)
        reply = RealtimeSearchEngine(QueryModifier(normalized))
        return (reply or "").strip() or "No live results found right now."
    except Exception as e:
        print(f"RealtimeSearchEngine error: {e}", flush=True)
        return "Sorry, I ran into a temporary issue while searching."
    finally:
        print(f"[TIMING] Realtime: {time.perf_counter() - t0:.2f}s", flush=True)


def MainExecution() -> bool:
    TaskExecution = False
    ImageExecution = False
    ImageGenerationQuery = ""

    _safe_set_status("Listening ...")
    t_stt = time.perf_counter()
    try:
        Query = (SpeechRecognition() or "").strip()
    except Exception as e:
        print(f"STT error: {e}", flush=True)
        _safe_set_status("Available ...")
        return False
    finally:
        print(f"[TIMING] STT: {time.perf_counter() - t_stt:.2f}s", flush=True)

    if not Query:
        _safe_set_status("Available ...")
        return False

    _safe_show_text(f"{Username} : {Query}")
    _safe_set_status("Thinking ...")

    t_dmm = time.perf_counter()
    try:
        Decision = FirstLayerDMM(Query) or []
    except Exception as e:
        print(f"FirstLayerDMM error: {e}", flush=True)
        Decision = [f"general {Query}"]
    finally:
        print(f"[TIMING] DMM: {time.perf_counter() - t_dmm:.2f}s", flush=True)

    print(f"\nDecision : {Decision}\n", flush=True)
    print(f"[DEBUG_TIME] Query={Query!r} | IST={datetime.now(_IST_ZONE)}", flush=True)

    local_time_ans = _try_local_time_or_date_answer(Query)
    if local_time_ans:
        print("[LOCAL_TIME] Bypassed RealtimeSearchEngine", flush=True)
        _safe_show_text(f"{Assistantname} : {local_time_ans}")
        _safe_set_status("Answering ...")
        _safe_speak(local_time_ans)
        ChatLogIntegration()
        ShowChatsOnGUI()
        return True

    force_realtime = _needs_realtime_override(Query)
    G = any(str(i).startswith("general") for i in Decision)
    R = force_realtime or any(str(i).startswith("realtime") for i in Decision)

    Merged_query = " and ".join(
        [
            " ".join(str(i).split()[1:])
            for i in Decision
            if str(i).startswith("general") or str(i).startswith("realtime")
        ]
    ).strip() or Query

    for queries in Decision:
        q = str(queries)
        if "generate " in q:
            ImageGenerationQuery = q
            ImageExecution = True

    for queries in Decision:
        q = str(queries)
        if not TaskExecution and any(q.startswith(func) for func in Functions):
            with _audio_lock:
                try:
                    asyncio.run(Automation(list(Decision)))
                except Exception as e:
                    print(f"Automation error: {e}", flush=True)
            TaskExecution = True

    if ImageExecution:
        image_gen_path = os.path.join("Backend", "ImageGeneration.py")
        _atomic_write_text("ImageGeneration.data", f"{ImageGenerationQuery},True")
        try:
            p1 = subprocess.Popen(
                [sys.executable, image_gen_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                stdin=subprocess.PIPE,
                shell=False,
            )
            subprocesses.append(p1)
        except Exception as e:
            print(f"Error starting ImageGeneration.py: {e}", flush=True)

    try:
        if any(str(q).strip() == "exit" for q in Decision):
            Answer = _run_chatbot_safe("Okay, Bye!")
            _safe_show_text(f"{Assistantname} : {Answer}")
            _safe_set_status("Answering ...")
            _safe_speak(Answer)
            _safe_set_mic_status("False")
            _exit_event.set()
            _cleanup_subprocesses()
            return False

        if (G and R) or R:
            _safe_set_status("Searching ...")
            Answer = _run_realtime_safe(Merged_query)
            _safe_show_text(f"{Assistantname} : {Answer}")
            _safe_set_status("Answering ...")
            _safe_speak(Answer)
            ChatLogIntegration()
            ShowChatsOnGUI()
            return True

        for queries in Decision:
            q = str(queries)
            if q.startswith("general"):
                _safe_set_status("Thinking ...")
                QueryFinal = q.replace("general ", "", 1).strip() or Query
                Answer = _run_chatbot_safe(QueryFinal)
                _safe_show_text(f"{Assistantname} : {Answer}")
                _safe_set_status("Answering ...")
                _safe_speak(Answer)
                ChatLogIntegration()
                ShowChatsOnGUI()
                return True

            if q.startswith("realtime"):
                _safe_set_status("Searching ...")
                QueryFinal = q.replace("realtime ", "", 1).strip() or Query
                Answer = _run_realtime_safe(QueryFinal)
                _safe_show_text(f"{Assistantname} : {Answer}")
                _safe_set_status("Answering ...")
                _safe_speak(Answer)
                ChatLogIntegration()
                ShowChatsOnGUI()
                return True

        if TaskExecution or ImageExecution:
            _safe_set_status("Available ...")
            return True

        return False
    finally:
        if not _exit_event.is_set():
            _safe_set_status("Available ...")


def FirstThread() -> None:
    while not _exit_event.is_set():
        try:
            CurrentStatus = _safe_get_mic_status()
            if CurrentStatus == "True":
                MainExecution()
                sleep(0.4)
            else:
                AIStatus = _safe_get_status()
                if "Available ..." not in AIStatus:
                    _safe_set_status("Available ...")
                sleep(0.25)
        except Exception as e:
            print(f"FirstThread error: {e}", flush=True)
            sleep(0.5)


if __name__ == "__main__":
    if not faulthandler.is_enabled():
        faulthandler.enable()
    InitialExecution()

    def _start_worker_later() -> None:
        sleep(1.0)
        if not _exit_event.is_set():
            FirstThread()

    thread2 = threading.Thread(target=_start_worker_later, daemon=True)
    thread2.start()
    try:
        GraphicalUserInterface()
    finally:
        _exit_event.set()
        _cleanup_subprocesses()