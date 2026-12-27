# subbu — AI Desktop Voice Assistant

A Python-based AI desktop voice assistant built with a custom GUI (`Frontend/`), modular backend (`Backend/`), speech-to-text, text-to-speech, automation, and a local IST time/date bypass so Hindi, Hinglish, and English time queries do not hit `RealtimeSearchEngine`.

## Project Structure
- `main.py` — Main entry point, GUI thread orchestration, routing, and local IST time/date bypass
- `Backend/` — `Automation.py`, `Chatbot.py`, `ImageGeneration.py`, `Model.py`, `RealtimeSearchEngine.py`, `SpeechToText.py`, `TextToSpeech.py`
- `Frontend/` — `GUI.py`, graphics assets, and runtime temp files
- `Data/` — Local data assets (runtime logs and generated `.mp3` files are ignored via `.gitignore`)
- `Requirements.txt` — Python dependencies
- `Run_Subbu.bat` — Windows launch script

## Setup & Run (Windows / VS Code)
1. Clone the repository:
   ```bash
   git clone https://github.com/shivampatel13-ai/Subbu-Ai-Assistant.git
   cd Subbu-Ai-Assistant