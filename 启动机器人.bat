@echo off
chcp 65001 >nul
title 风与路人聊天机器人
set PYTHONIOENCODING=utf-8

echo ============================================
echo    风与路人 聊天机器人
echo ============================================
echo.

cd /d "%~dp0"

echo [INFO] Starting chatbot...
echo.

python app.py --config config.json --friend 风与路人 --display-name "刘晓辉"
pause
