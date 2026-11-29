@echo off
chcp 65001 >nul
title 미술팀 도구 설치 (한 번만)
rem 2026-11-29: 그래픽카드 없이도 설치할 수 있는 것을 미리 넣는다. 모두 상업 이용이 허가된 공개 프로그램·모델.
set APP=C:\comfy\ComfyUI_windows_portable
set EPY=%APP%\python_embeded\python.exe
set NODES=%APP%\ComfyUI\custom_nodes
set CN=%APP%\ComfyUI\models\controlnet
set TG=D:\art_train\모델\wd-vit-tagger-v3
echo.
echo 내려받을 것 (공식 배포처, 무료, 상업 이용 허가 확인함)
echo  1. 자세·깊이 뽑기 확장 comfyui_controlnet_aux      - 아파치 2.0  수십 MB
echo  2. 자세 제어 모델 controlnet-union-sdxl (xinsir)   - 아파치 2.0  2.5GB
echo  3. 그림 꼬리표 모델 wd-vit-tagger-v3 (SmilingWolf)  - 아파치 2.0  약 0.4GB
echo  4. 꼬리표 모델 실행 도구 onnxruntime
echo.
if not exist "%EPY%" (
  echo 그림생성 프로그램이 아직 없습니다. 2_그림생성_설치.bat 을 먼저 실행하세요.
  pause & exit /b
)

echo 설치를 시작합니다. 몇 분~수십 분 걸립니다. 진행 기록: D:\art_train\설치_기록.txt
if not exist D:\art_train mkdir D:\art_train
call :main > "D:\art_train\설치_기록.txt" 2>&1
type "D:\art_train\설치_기록.txt"
pause
exit /b

:main

echo [1/4] 자세·깊이 뽑기 확장
if not exist "%NODES%\comfyui_controlnet_aux\__init__.py" (
  cd /d "%NODES%"
  curl -L -o aux.zip https://github.com/Fannovel16/comfyui_controlnet_aux/archive/refs/heads/main.zip || goto fail
  tar -xf aux.zip || goto fail
  if exist comfyui_controlnet_aux rmdir /s /q comfyui_controlnet_aux
  ren comfyui_controlnet_aux-main comfyui_controlnet_aux
  del aux.zip
)
"%EPY%" -s -m pip install -q -r "%NODES%\comfyui_controlnet_aux\requirements.txt" || goto fail

echo [2/4] 자세 제어 모델 (2.5GB, 끊기면 이어 받음)
if not exist "%CN%" mkdir "%CN%"
if not exist "%CN%\union_sdxl.safetensors" (
  curl -L -C - -o "%CN%\union_sdxl.safetensors.part" https://huggingface.co/xinsir/controlnet-union-sdxl-1.0/resolve/main/diffusion_pytorch_model_promax.safetensors || goto fail
  ren "%CN%\union_sdxl.safetensors.part" union_sdxl.safetensors
)

echo [3/4] 그림 꼬리표 모델
if not exist "%TG%" mkdir "%TG%"
if not exist "%TG%\model.onnx" (
  curl -L -C - -o "%TG%\model.onnx.part" https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/model.onnx || goto fail
  ren "%TG%\model.onnx.part" model.onnx
)
if not exist "%TG%\selected_tags.csv" curl -L -o "%TG%\selected_tags.csv" https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/selected_tags.csv || goto fail

echo [4/4] 꼬리표 모델 실행 도구
"%EPY%" -s -m pip install -q onnxruntime || goto fail

echo.
echo 시험: 모은 그림 한 장에 꼬리표 달기 (그래픽카드 없이)
"%EPY%" -c "import sys;sys.path.insert(0,r'D:\croll\코드');import glob,tagger;f=(glob.glob(r'D:\art_train\data\commons\*.jpg')+glob.glob(r'D:\art_train\data\aic\*.jpg'))[:1];print('그림:',f);t,r=tagger.tags(f[0]) if f else ({},'');print('등급:',r);print('꼬리표:',', '.join(list(t)[:15]))"
echo.
echo 설치 끝. 이제 매시간 자동 실행이 모은 그림에 꼬리표를 답니다.
exit /b 0
:fail
echo.
echo 실패. 다시 실행하면 받은 데부터 이어 합니다.
exit /b 1
