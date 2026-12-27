import datetime
import os
from json import dump, load

from dotenv import dotenv_values
from groq import Groq

env_vars = dotenv_values(".env")

Username = (env_vars.get("Username") or "User").strip()
Assistantname = (env_vars.get("Assistantname") or "subbu").strip()
GroqAPIKey = (env_vars.get("GroqAPIKey") or "").strip()
MODEL_NAME = (env_vars.get("GroqChatModel") or "openai/gpt-oss-120b").strip()
FALLBACK_MODELS = [
    MODEL_NAME,
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
]
MAX_HISTORY_MESSAGES = 12

client = Groq(api_key=GroqAPIKey, timeout=15.0)

_HINGLISH_WORDS = {
    "kya", "hai", "hain", "hoon", "hun", "tumhara", "tera", "apna", "mera",
    "naam", "kaise", "ho", "karo", "kar", "do", "batao", "kyun", "kahan",
    "kab", "kaun", "achha", "accha", "theek", "thik", "bhai", "yaar", "nahi",
}


def _language_rule_for_query(query: str) -> str:
    text = (query or "").strip()
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        return "Language rule for THIS message: Reply strictly in natural Hindi (Devanagari script)."

    tokens = [t.strip(".,!?\"'").lower() for t in text.split()]
    hinglish_hits = sum(1 for t in tokens if t in _HINGLISH_WORDS)
    if hinglish_hits >= 2 or (tokens and tokens[0] in {"kya", "tumhara", "mera", "kaise", "batao"}):
        return "Language rule for THIS message: Reply strictly in natural Hindi (Devanagari script)."

    return "Language rule for THIS message: Reply strictly in English."


System = f"""Hello, I am {Username}, You are a very accurate and advanced AI chatbot named {Assistantname}.
*** Do not tell time until I ask, do not talk too much, just answer the question.***
*** Always match the user's language for each turn: English question -> English answer; Hindi or Hinglish question -> Hindi answer in Devanagari script.***
*** Do not provide notes in the output, just answer the question and never mention your training data. If you do not have live or verified information (like current sports stats), say you do not have live data instead of guessing. ***
"""

SystemChatBot = [{"role": "system", "content": System}]

CHATLOG_PATH = os.path.join("Data", "ChatLog.json")
os.makedirs("Data", exist_ok=True)

if not os.path.exists(CHATLOG_PATH):
    with open(CHATLOG_PATH, "w", encoding="utf-8") as f:
        dump([], f)


def RealtimeInformation() -> str:
    now = datetime.datetime.now()
    return (
        "Please use this real-time information if needed,\n"
        f"Day: {now.strftime('%A')}\n"
        f"Date: {now.strftime('%d')}\n"
        f"Month: {now.strftime('%B')}\n"
        f"Year: {now.strftime('%Y')}\n"
        f"Time: {now.strftime('%H')} hours :{now.strftime('%M')} minutes :{now.strftime('%S')} seconds.\n"
    )


def AnswerModifier(Answer: str) -> str:
    lines = [line for line in Answer.split("\n") if line.strip()]
    return "\n".join(lines)


def _load_chatlog() -> list:
    try:
        with open(CHATLOG_PATH, "r", encoding="utf-8") as f:
            data = load(f)
            return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _create_stream_completion(messages_payload: list):
    seen = set()
    models_to_try = []
    for m in FALLBACK_MODELS:
        name = (m or "").strip()
        if name and name not in seen:
            seen.add(name)
            models_to_try.append(name)

    last_error = None
    for model_id in models_to_try:
        try:
            return client.chat.completions.create(
                model=model_id,
                messages=messages_payload,
                max_tokens=512,
                temperature=0.6,
                top_p=1,
                stream=True,
                stop=None,
            )
        except Exception as e:
            last_error = e
            msg = str(e).lower()
            if "404" in msg or "model_not_found" in msg or "429" in msg or "rate_limit" in msg:
                print(f"Model fallback from {model_id}: {e}", flush=True)
                continue
            raise
    raise last_error


def ChatBot(Query: str) -> str:
    """Sends the user's query to Groq and returns a concise reply matching the query language."""
    if not GroqAPIKey:
        return "Groq API key is missing in .env."

    query_str = str(Query).strip()
    if not query_str:
        return "I am ready to help."

    try:
        messages = _load_chatlog()
        messages.append({"role": "user", "content": query_str})

        recent_history = [
            m for m in messages[-MAX_HISTORY_MESSAGES:]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        ]

        turn_language_msg = {"role": "system", "content": _language_rule_for_query(query_str)}

        completion = _create_stream_completion(
            SystemChatBot
            + [{"role": "system", "content": RealtimeInformation()}, turn_language_msg]
            + recent_history
        )

        chunks = []
        for chunk in completion:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                chunks.append(delta)

        answer = "".join(chunks).replace("</s>", "").strip()
        if not answer:
            answer = "मैं मदद के लिए तैयार हूँ।" if "Hindi" in turn_language_msg["content"] else "I am ready to help."

        messages.append({"role": "assistant", "content": answer})
        with open(CHATLOG_PATH, "w", encoding="utf-8") as f:
            dump(messages, f, indent=4, ensure_ascii=False)

        return AnswerModifier(answer)

    except Exception as e:
        print(f"Error: {e}", flush=True)
        return "Sorry, I ran into a temporary issue while generating a reply."


if __name__ == "__main__":
    while True:
        user_input = input("Enter Your Question: ").strip()
        if not user_input:
            continue
        print(ChatBot(user_input))