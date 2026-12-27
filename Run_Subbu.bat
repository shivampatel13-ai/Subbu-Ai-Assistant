@echo off
cd /d "D:\Projects\Project1 - Personal AI Assistant 'Subbu'"
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
".venv312\Scripts\python.exe" -u -X faulthandler "main.py"