from googlesearch import search
from groq import Groq
from json import load, dump
import datetime
from dotenv import dotenv_values

env_vars = dotenv_values(".env")

Username = env_vars.get("Username", "User")
Assistantname = env_vars.get("Assistantname", "subbu")
GroqAPIKey = env_vars.get("GroqAPIKey")

client = Groq(api_key=GroqAPIKey)

System = (
    f"Hello, I am {Username}. You are a very accurate and advanced AI chatbot named {Assistantname} "
    "which has real-time up-to-date information from the internet."
)

try:
    with open(r"Data\ChatLog.json", "r", encoding="utf-8") as f:
        messages = load(f)
except FileNotFoundError:
    with open(r"Data\ChatLog.json", "w", encoding="utf-8") as f:
        dump([], f)
    messages = []


def GoogleSearch(query: str) -> str:
    results = list(search(query, advanced=True, num_results=5))
    Answer = f"The search results for '{query}' are:\n[start]\n"

    for i in results:
        Answer += f"Title: {i.title}\nDescription: {i.description}\n\n"

    Answer += "[end]"
    return Answer


def AnswerModifier(Answer: str) -> str:
    lines = Answer.split("\n")
    non_empty_lines = [line.strip() for line in lines if line.strip()]
    modified_answer = "\n".join(non_empty_lines)
    return modified_answer


SystemChatBot = [
    {"role": "system", "content": System},
    {"role": "user", "content": "Hi"},
    {"role": "assistant", "content": "Hello, how can I help you?"},
]


def Information() -> str:
    current_date_time = datetime.datetime.now()
    data = (
        f"Use This Real-time Information if needed:\n"
        f"Day: {current_date_time.strftime('%A')}\n"
        f"Date: {current_date_time.strftime('%d')}\n"
        f"Month: {current_date_time.strftime('%B')}\n"
        f"Year: {current_date_time.strftime('%Y')}\n"
        f"Time: {current_date_time.strftime('%H')} hours, "
        f"{current_date_time.strftime('%M')} minutes, "
        f"{current_date_time.strftime('%S')} seconds.\n"
    )
    return data


def RealtimeSearchEngine(prompt: str) -> str:
    global SystemChatBot, messages

    try:
        with open(r"Data\ChatLog.json", "r", encoding="utf-8") as f:
            messages = load(f)
    except Exception:
        messages = []

    messages.append({"role": "user", "content": f"{prompt}"})
    SystemChatBot.append({"role": "system", "content": GoogleSearch(prompt)})

    try:
        completion = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=SystemChatBot
            + [{"role": "system", "content": Information()}]
            + messages,
            temperature=0.7,
            max_tokens=2048,
            top_p=1,
            stream=True,
            stop=None,
        )

        Answer = ""
        for chunk in completion:
            if chunk.choices[0].delta.content:
                Answer += chunk.choices[0].delta.content

        Answer = Answer.strip().replace("</s>", "")
        messages.append({"role": "assistant", "content": Answer})

        with open(r"Data\ChatLog.json", "w", encoding="utf-8") as f:
            dump(messages, f, indent=4)

        SystemChatBot.pop()
        return AnswerModifier(Answer=Answer)

    except Exception as e:
        if len(SystemChatBot) > 3:
            SystemChatBot.pop()
        print(f"Error: {e}")
        return "Sorry, I ran into a temporary issue while fetching real-time data."


if __name__ == "__main__":
    while True:
        prompt = input("Enter your query: ")
        print(RealtimeSearchEngine(prompt))