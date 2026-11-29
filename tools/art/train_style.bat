@echo off
chcp 65001 >nul
rem 우리 그림체 학습 (3060 12GB 기준). 4_학습도구_설치.bat 을 먼저 한 번 실행해 둔다.
rem 자료: D:\art_train\학습자료\10_jjstyle (make_dataset.py 가 대표가 고른 그림만 넣음, 30장 이상 권장)
rem 결과: D:\art_train\학습\우리그림체_판%DATE:~0,4%%DATE:~5,2%%DATE:~8,2%.safetensors — 바로 쓰지 않고 고정 시험으로 이전 판과 비교한 뒤 대표 승인으로 채택
set ROOT=D:\art_train
set CK=C:\comfy\ComfyUI_windows_portable\ComfyUI\models\checkpoints\animagine-xl-4.0.safetensors
set NAME=우리그림체_판%DATE:~0,4%%DATE:~5,2%%DATE:~8,2%
rem 2026-11-30: 그림생성 프로그램이 잡고 있는 그래픽카드 메모리를 먼저 비운다(안 비우면 12GB 카드에서 학습이 공유 메모리로 넘쳐 몇 배 느려짐)
C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe -c "import urllib.request,json;urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8188/free',data=json.dumps({'unload_models':True,'free_memory':True}).encode(),headers={'Content-Type':'application/json'}),timeout=20)" 2>nul
ping -n 9 127.0.0.1 >nul
rem 카드가 둘이면 큰 카드(3060)에서만 학습(작은 카드는 평면도 몫)
for /f "delims=" %%u in ('C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe -c "import sys;sys.path.insert(0,r'D:\croll\코드');import comfy;print(comfy.gpu_uuid('big') or '')"') do set CUDA_VISIBLE_DEVICES=%%u
cd /d %ROOT%\sd-scripts
..\env\Scripts\python.exe -m accelerate.commands.launch --num_cpu_threads_per_process 2 sdxl_train_network.py ^
 --pretrained_model_name_or_path "%CK%" --train_data_dir "%ROOT%\학습자료" --output_dir "%ROOT%\학습" --output_name %NAME% ^
 --resolution 1024,1024 --enable_bucket --min_bucket_reso 512 --max_bucket_reso 1536 --caption_extension .txt --shuffle_caption --keep_tokens 1 ^
 --network_module networks.lora --network_dim 32 --network_alpha 16 --network_train_unet_only ^
 --learning_rate 1e-4 --unet_lr 1e-4 --optimizer_type Adafactor --optimizer_args "scale_parameter=False" "relative_step=False" "warmup_init=False" ^
 --lr_scheduler cosine --lr_warmup_steps 50 --train_batch_size 1 --max_train_epochs 12 --save_every_n_epochs 3 ^
 --mixed_precision bf16 --save_precision fp16 --gradient_checkpointing --sdpa --cache_latents --cache_latents_to_disk --cache_text_encoder_outputs ^
 --seed 42 --logging_dir "%ROOT%\logs" > "%ROOT%\학습\%NAME%_기록.txt" 2>&1
echo 끝: %ROOT%\학습\%NAME%.safetensors (기록: %NAME%_기록.txt)
