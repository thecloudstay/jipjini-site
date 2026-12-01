@echo off
chcp 65001 >nul
title 미술팀 관제창
rem 컴퓨터를 켤 때 한 번: 순찰은 창 없이, 관제창은 이 창 하나만 보이게
set PY=C:\Users\thecl\AppData\Local\Python\bin\python.exe
powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -WindowStyle Hidden -FilePath '%PY%' -ArgumentList '-u','D:\croll\코드\도구\자원순찰.py','감시'"
"%PY%" -u D:\croll\코드\도구\관제창.py
