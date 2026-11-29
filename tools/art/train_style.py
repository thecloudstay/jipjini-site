# -*- coding: utf-8 -*-
r"""우리 그림체 학습 (3060 12GB 기준) — train_style.bat 이 부른다. 창 없이 돈다.

2026-11-30 배치 파일을 파이썬으로 옮긴 까닭: 한글·UTF-8·LF 줄바꿈 배치 파일을 명령창이 줄을 잘못 읽어
「'공유' 은(는) 명령이 아닙니다」 같은 오류로 38초 만에 멈춤. 배치 파일은 영문 두 줄만 남기고 할 일은 여기서 한다.

자료: D:\art_train\학습자료\<되풀이>_<이름>\ (그림 + 같은 이름 .txt 설명 글)
결과: D:\art_train\학습\우리그림체_판YYYYMMDD.safetensors — 바로 채택하지 않고 비교 시험 뒤 대표 승인으로 채택
"""
import json, os, subprocess, sys, time, urllib.request

ART = r"D:\art_train"
CODE = r"D:\croll\코드"
CK = r"C:\comfy\ComfyUI_windows_portable\ComfyUI\models\checkpoints\animagine-xl-4.0.safetensors"
ENV = os.path.join(ART, "env", "Scripts", "python.exe")
SD = os.path.join(ART, "sd-scripts")
NOWIN = 0x08000000 if os.name == "nt" else 0
# 2026-11-30 6차: 첫 걸음 전에 16분 멈춤 → 일꾼 0 + 해상도 896·크기 16 으로 메모리 넘침 가능성까지 한 번에 막음
EPOCHS = int(os.environ.get("JJ_EPOCHS", "6"))   # 7차 실측 걸음당 13초(카드 메모리 넘침) → 6바퀴, 2바퀴마다 저장해 중간 판으로 먼저 비교      # 108장 × 되풀이 2 × 8 = 약 1,700걸음

def free_comfy():
    """그림생성 프로그램이 잡고 있는 그래픽카드 메모리를 비운다(안 비우면 학습이 공유 메모리로 넘쳐 몇 배 느려짐)."""
    try:
        req = urllib.request.Request("http://127.0.0.1:8188/free", data=json.dumps({"unload_models": True, "free_memory": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=20); print("그림생성 프로그램 메모리 비움"); time.sleep(8)
    except Exception as e:
        print("그림생성 프로그램 메모리 비우기 건너뜀(꺼져 있음):", type(e).__name__)

def kill_cmdline(pattern):
    """명령 줄에 pattern 이 들어간 프로세스를 창 없이 끈다(파워셸)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + pattern + "*' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }")
    try:
        o = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], capture_output=True, text=True,
                           timeout=60, creationflags=NOWIN).stdout.split()
        if o: print("끈 프로세스", pattern, o, flush=True)
    except Exception as e:
        print("프로세스 끄기 건너뜀:", pattern, e, flush=True)

def main():
    for p, what in ((ENV, "학습용 파이썬"), (os.path.join(SD, "sdxl_train_network.py"), "학습 도구"), (CK, "바탕 모델")):
        if not os.path.exists(p): print("없음:", what, p); return 1
    # 2026-11-30 5차: 학습이 0걸음에서 10분 넘게 멈춤. 그림생성 프로그램이 카드 메모리 8.9GB를 쥐고 있어 학습이 공유 메모리로 넘친 것으로 봄.
    # 메모리 비우기 요청만으로는 부족해서, 학습 동안은 그림생성 프로그램을 아예 끈다(그릴 때 painter 가 다시 켬).
    # 앞선 학습이 남아 있으면 같이 끈다(두 학습이 카드를 나눠 쓰지 않게).
    free_comfy()
    kill_cmdline("sdxl_train_network")
    kill_cmdline("ComfyUI\\main.py")
    time.sleep(10)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        sys.path.insert(0, CODE); import comfy
        big = comfy.gpu_uuid("big")
        if big: env["CUDA_VISIBLE_DEVICES"] = big; print("학습 카드:", big)
    except Exception as e:
        print("카드 고르기 건너뜀:", e)
    name = "우리그림체_판" + time.strftime("%Y%m%d")
    out = os.path.join(ART, "학습"); os.makedirs(out, exist_ok=True)
    # 카드가 둘이라 가속 도구(accelerate launch)가 설정 파일의 「여러 카드 분산」을 따라가 윈도에서 멈춤(use_libuv 오류).
    # 명령 줄로 한 장을 줘도 설정 파일이 이겨서, 가속 도구를 거치지 않고 학습 파일을 바로 실행한다(카드 하나면 이것으로 충분).
    env["USE_LIBUV"] = "0"
    cmd = [ENV, "sdxl_train_network.py",
           "--pretrained_model_name_or_path", CK, "--train_data_dir", os.path.join(ART, "학습자료"),
           "--output_dir", out, "--output_name", name,
           "--resolution", "896,896", "--enable_bucket", "--min_bucket_reso", "512", "--max_bucket_reso", "1152",
           "--caption_extension", ".txt",
           # 설명 글 섞기(shuffle_caption)는 글 미리 계산(cache_text_encoder_outputs)과 함께 쓸 수 없어 뺐음
           "--network_module", "networks.lora", "--network_dim", "16", "--network_alpha", "8", "--network_train_unet_only",
           "--learning_rate", "1e-4", "--unet_lr", "1e-4", "--optimizer_type", "Adafactor",
           "--optimizer_args", "scale_parameter=False", "relative_step=False", "warmup_init=False",
           "--lr_scheduler", "cosine", "--lr_warmup_steps", "50", "--train_batch_size", "1",
           "--max_train_epochs", str(EPOCHS), "--save_every_n_epochs", "2",
           "--mixed_precision", "bf16", "--save_precision", "fp16",
           # 7차: 896·크기 16 으로도 걸음당 13초(정상 1.5~2.5초) — 12GB 카드에서 공유 메모리로 넘친 것.
           # 바탕 모델 그림 부분을 8비트로 싣고(--fp8_base) 학습 값도 bf16 으로만 들어 메모리를 크게 줄인다
           "--fp8_base", "--full_bf16", "--gradient_checkpointing", "--sdpa",
           "--cache_latents", "--cache_latents_to_disk", "--cache_text_encoder_outputs", "--seed", "42",
           # 윈도에서는 자료 읽기 일꾼마다 파이썬을 새로 띄워 학습 도구를 다시 불러옴(이 컴퓨터는 처음 불러오기에 10분).
           # 기본 8명이 한꺼번에 불러오느라 첫 걸음 전에 오래 멈춤 → 그림은 미리 계산해 두었으니 일꾼 없이 읽는다
           "--max_data_loader_n_workers", "0"]
    log = os.path.join(out, name + "_기록.txt")
    print("학습 시작:", time.strftime("%H:%M:%S"), "· 기록:", log, flush=True)
    t = time.time()
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        pr = subprocess.Popen(cmd, cwd=SD, env=env, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN)
        last, size = time.time(), 0
        while pr.poll() is None:                     # 오류가 찍힌 뒤 기록이 10분 넘게 멈추면 매달린 것 → 끝냄
            time.sleep(30); f.flush()
            n = os.path.getsize(log)
            if n != size: size, last = n, time.time(); continue
            if time.time() - last > 600:
                with open(log, "rb") as g:
                    g.seek(max(0, n - 4000)); tail = g.read().decode("utf-8", "replace")
                if "Traceback" in tail:   # 경고 문구의 Error 는 보지 않음
                    subprocess.run(["taskkill", "/PID", str(pr.pid), "/T", "/F"], capture_output=True, creationflags=NOWIN)
                    print("오류 뒤 매달려 끝냄"); break
        rc = pr.wait()
    print(f"학습 끝: 돌려준 값 {rc} · {(time.time() - t) / 60:.0f}분 · 결과 {os.path.join(out, name + '.safetensors')}")
    return rc

if __name__ == "__main__":
    sys.exit(main())
