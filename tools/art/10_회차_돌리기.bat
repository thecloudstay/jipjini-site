@echo off
chcp 65001 >nul
title 그림체 회차 돌리기
rem 초안 → 자세 뼈대 → 채점 → 상위만 완성 → 채점 → 고르기 16장. 회차 이름을 주지 않으면 고정시험(50건)
set RN=%1
if "%RN%"=="" set RN=고정시험
"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe" -u "D:\croll\코드\loop.py" %RN%
start "" "D:\art_train\고르기\%RN%\모아보기.jpg"
pause
