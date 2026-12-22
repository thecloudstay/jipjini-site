@echo off
chcp 65001 >nul
set OUT=%USERPROFILE%\Desktop\석모점_발급진단.txt
echo ===== 석모점 카드 발급 방식 진단 (읽기 전용) ===== > "%OUT%"
echo 생성시각 %date% %time% >> "%OUT%"
echo. >> "%OUT%"
echo [1] LockSDK DLL 실제 위치 (어디에 있는지) >> "%OUT%"
where /r C:\ LockSDK*.dll 2>nul >> "%OUT%"
echo. >> "%OUT%"
echo [2] 웅진 인코더 포트 10003 수신 여부 (비어 있으면 웅진 아님) >> "%OUT%"
netstat -ano | findstr ":10003" >> "%OUT%"
echo --(끝)-- >> "%OUT%"
echo. >> "%OUT%"
echo [3] 키오스크 발급 프로파일 설정 >> "%OUT%"
dir /b "%APPDATA%\vendit-kiosk-boilerplate\*.toml" >> "%OUT%" 2>nul
echo ----- locksdk-config.toml 내용 ----- >> "%OUT%"
type "%APPDATA%\vendit-kiosk-boilerplate\kiosk-locksdk-config.toml" >> "%OUT%" 2>nul
echo. >> "%OUT%"
echo [4] 벤디트 키오스크 앱 폴더 위치 >> "%OUT%"
dir /s /b "%LOCALAPPDATA%\Programs" 2>nul | findstr /i "vendit-kiosk" >> "%OUT%"
echo. >> "%OUT%"
echo [5] 카드 라이터 COM 포트 목록 >> "%OUT%"
powershell -NoProfile -Command "Get-CimInstance Win32_SerialPort | Select-Object DeviceID,Description | Format-Table -AutoSize | Out-String" >> "%OUT%" 2>nul
echo. >> "%OUT%"
echo 완료. 바탕화면의 [석모점_발급진단.txt] 를 열어 내용을 클로드에게 그대로 보내세요.
notepad "%OUT%"
