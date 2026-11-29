@echo off
chcp 65001 >nul
title 첫 시험 8장 그리기
rem 그래픽카드를 꽂고 구동 프로그램을 설치한 뒤 실행. 새댁 표정 4종 × 그림자 없음(가)/한 단계(나)
"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe" -u "D:\croll\코드\painter.py" 첫시험 완성
start "" "D:\art_train\결과\첫시험\완성"
echo 그림 8장이 열린 폴더에 있습니다. 클로드에게 「첫시험 끝」이라고 말씀해 주세요.
pause
