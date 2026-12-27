import os
import time
from dotenv import dotenv_values
from groq import Groq
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

env_vars = dotenv_values(".env")
InputLanguage = (env_vars.get("InputLanguage") or "hi-IN").strip()
groq_client = Groq(api_key=env_vars.get("GroqAPIKey"))

HtmlCode = '''<!DOCTYPE html>
<html lang="en">
<head>
    <title>Speech Recognition</title>
</head>
<body>
    <button id="start" onclick="startRecognition()">Start Recognition</button>
    <button id="end" onclick="stopRecognition()">Stop Recognition</button>
    <p id="output"></p>
    <script>
        const output = document.getElementById('output');
        let recognition = null;
        let isRecognizing = false;
        let manualStop = false;

        function startRecognition() {
            const SpeechRecognitionAPI = window.webkitSpeechRecognition || window.SpeechRecognition;
            if (!SpeechRecognitionAPI) {
                console.error("SpeechRecognition not supported");
                return;
            }
            if (isRecognizing) return;

            manualStop = false;
            recognition = new SpeechRecognitionAPI();
            recognition.lang = '';
            recognition.continuous = true;
            recognition.interimResults = false;

            recognition.onstart = function() {
                isRecognizing = true;
            };

            recognition.onresult = function(event) {
                let finalText = '';
                for (let i = event.resultIndex; i < event.results.length; i++) {
                    if (event.results[i].isFinal) {
                        finalText += event.results[i][0].transcript;
                    }
                }
                if (finalText) {
                    output.textContent += finalText + ' ';
                }
            };

            recognition.onerror = function(event) {
                console.error("Speech error:", event.error);
                if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
                    manualStop = true;
                }
                isRecognizing = false;
            };

            recognition.onend = function() {
                isRecognizing = false;
                if (!manualStop) {
                    setTimeout(() => {
                        if (!manualStop && !isRecognizing) {
                            startRecognition();
                        }
                    }, 300);
                }
            };

            try {
                recognition.start();
            } catch (e) {
                isRecognizing = false;
                console.error("Start failed:", e);
            }
        }

        function stopRecognition() {
            manualStop = true;
            isRecognizing = false;
            if (recognition) {
                try { recognition.stop(); } catch (e) {}
            }
        }
    </script>
</body>
</html>'''

HtmlCode = HtmlCode.replace("recognition.lang = '';", f"recognition.lang = '{InputLanguage}';")

os.makedirs("Data", exist_ok=True)
voice_html_path = os.path.join("Data", "Voice.html")
with open(voice_html_path, "w", encoding="utf-8") as f:
    f.write(HtmlCode)

current_dir = os.getcwd()
Link = f"file:///{current_dir.replace(os.sep, '/')}/Data/Voice.html"

TempDirPath = os.path.join(current_dir, "Frontend", "Files")
os.makedirs(TempDirPath, exist_ok=True)

_service = Service(ChromeDriverManager().install())


def create_driver():
    chrome_options = Options()
    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    chrome_options.add_argument(f"user-agent={user_agent}")
    chrome_options.add_argument("--use-fake-ui-for-media-stream")
    chrome_options.add_argument("--use-fake-device-for-media-stream")
    chrome_options.add_argument("--headless=new")
    return webdriver.Chrome(service=_service, options=chrome_options)


driver = create_driver()
page_loaded = False


def restart_driver():
    global driver, page_loaded
    try:
        driver.quit()
    except Exception:
        pass
    time.sleep(1)
    driver = create_driver()
    page_loaded = False


def SetAssistantStatus(Status):
    with open(os.path.join(TempDirPath, "Status.data"), "w", encoding="utf-8") as file:
        file.write(Status)


def QueryModifier(Query):
    new_query = Query.lower().strip()
    query_words = new_query.split()
    question_words = [
        "how", "what", "who", "where", "when", "why", "which",
        "whose", "whom", "can you", "what's", "where's", "how's"
    ]

    if not query_words:
        return ""

    if any(word + " " in new_query for word in question_words):
        if query_words[-1][-1] in [".", "?", "!"]:
            new_query = new_query[:-1] + "?"
        else:
            new_query += "?"
    else:
        if query_words[-1][-1] in [".", "?", "!"]:
            new_query = new_query[:-1] + "."
        else:
            new_query += "."

    return new_query.capitalize()


def UniversalTranslator(Text):
    try:
        resp = groq_client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Translate the user's Hindi/Hinglish speech into natural English. "
                        "Return ONLY the English translation."
                    ),
                },
                {"role": "user", "content": Text},
            ],
            temperature=0.2,
        )
        translated = (resp.choices[0].message.content or "").strip()
        return translated.capitalize() if translated else Text
    except Exception as e:
        print("Translate error:", e)
        return Text


def SpeechRecognition():
    global page_loaded
    try:
        if not page_loaded:
            driver.get(Link)
            page_loaded = True
        driver.find_element(by=By.ID, value="start").click()
    except Exception as e:
        msg = str(e).lower()
        if "invalid session id" in msg or "no such window" in msg or "disconnected" in msg:
            print("Chrome session closed. Restarting driver...")
            restart_driver()
            return ""
        print("Start error:", e)
        return ""

    while True:
        try:
            Text = driver.find_element(by=By.ID, value="output").text.strip()
            if Text:
                driver.find_element(by=By.ID, value="end").click()
                driver.execute_script("document.getElementById('output').textContent = '';")
                lang = InputLanguage.lower()
                if lang.startswith("en"):
                    return QueryModifier(Text)
                SetAssistantStatus("Translating...")
                return QueryModifier(UniversalTranslator(Text))
        except Exception as e:
            msg = str(e).lower()
            if "invalid session id" in msg or "no such window" in msg or "disconnected" in msg:
                print("Chrome session closed. Restarting driver...")
                restart_driver()
                return ""
            print("Loop error:", e)
        time.sleep(0.2)


if __name__ == "__main__":
    try:
        while True:
            Text = SpeechRecognition()
            if Text:
                print(Text)
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        try:
            driver.quit()
        except Exception:
            pass