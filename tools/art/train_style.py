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

RES = int(os.environ.get("JJ_RES", "896"))      # 2026-11-30 소품 학습이 환경 값으로 바꿀 수 있게(기본은 그대로)
LR = os.environ.get("JJ_LR", "1e-4")

def wait_gpu(max_h=6):
    """3060 에 그림 프로그램이 아닌 다른 계산이 1GB 넘게 올라 있으면 끝날 때까지 기다린다(2026-11-30 소품 학습). 기다린 분을 돌려줌."""
    t = time.time()
    while time.time() - t < max_h * 3600:
        try:
            uid, _ = pick_card()
            o = subprocess.run(["nvidia-smi", "--query-compute-apps=gpu_uuid,pid,used_memory", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=30, creationflags=NOWIN).stdout
            busy = []
            for l in o.strip().splitlines():
                p = [x.strip() for x in l.split(",")]
                if len(p) < 3 or (uid and p[0] != uid) or int(p[2] or 0) < 1000 or int(p[1]) == os.getpid(): continue
                cl = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command",
                                     f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(p[1])}').CommandLine"],
                                    capture_output=True, text=True, timeout=30, creationflags=NOWIN).stdout
                if any(k in cl for k in ("ComfyUI", "sdxl_train_network", "jj_train")): continue   # 그림 프로그램·남은 옛 학습은 바로 아래에서 끈다
                busy.append((p[1], p[2], cl.strip()[:120]))
            if not busy: return round((time.time() - t) / 60)
            print(time.strftime("%H:%M"), "카드 쓰는 중이라 기다림:", busy, flush=True)
        except Exception as e:
            print("카드 확인 실패(그냥 진행):", e, flush=True); return 0
        time.sleep(120)
    return round((time.time() - t) / 60)

def free_comfy():
    """그림생성 프로그램이 잡고 있는 그래픽카드 메모리를 비운다(안 비우면 학습이 공유 메모리로 넘쳐 몇 배 느려짐)."""
    try:
        req = urllib.request.Request("http://127.0.0.1:8188/free", data=json.dumps({"unload_models": True, "free_memory": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=20); print("그림생성 프로그램 메모리 비움"); time.sleep(8)
    except Exception as e:
        print("그림생성 프로그램 메모리 비우기 건너뜀(꺼져 있음):", type(e).__name__)

GAME = os.path.join(os.path.dirname(CODE), "game_on.txt")

def game_mode(on):
    """학습하는 동안 「게임 모드」를 켜 둔다 → 10분 처리기가 평면도 수집·변환·학습 같은 집지니 예약 작업을 멈춰 램·처리기를 비운다.
    끝나면 off 로 적어 다시 켠다(game_check.flag_on 이 off 를 꺼짐으로 읽음)."""
    try: open(GAME, "w", encoding="utf-8").write(("on 학습 " if on else "off 학습끝 ") + time.strftime("%Y-%m-%d %H:%M"))
    except Exception as e: print("게임 모드 표시 실패:", e, flush=True)

def snapshot(tag):
    """램·카드·처리기를 많이 쓰는 프로세스를 기록에 남긴다(무엇이 자원을 쥐는지 다음에 바로 보이게)."""
    out = os.path.join(ART, "학습", "자원_기록.txt")
    ps = ("$p = Get-CimInstance Win32_Process | Sort-Object WorkingSetSize -Descending | Select-Object -First 15; "
          "$p | ForEach-Object { '{0,8:N0}MB  {1,-28} {2}' -f ($_.WorkingSetSize/1MB), $_.Name, (($_.CommandLine + '') -replace '\\s+',' ').Substring(0, [Math]::Min(150, ($_.CommandLine + '').Length)) }; "
          "$os = Get-CimInstance Win32_OperatingSystem; '빈 램 {0:N1}GB / {1:N1}GB' -f ($os.FreePhysicalMemory/1MB), ($os.TotalVisibleMemorySize/1MB)")
    try:
        a = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], capture_output=True, timeout=90, creationflags=NOWIN).stdout
        g = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.used,memory.total,utilization.gpu", "--format=csv,noheader"],
                           capture_output=True, timeout=30, creationflags=NOWIN).stdout
        g2 = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader"],
                            capture_output=True, timeout=30, creationflags=NOWIN).stdout
        txt = "\n".join(x.decode("utf-8", "replace") if isinstance(x, bytes) else x for x in (a, g, g2))
        with open(out, "a", encoding="utf-8") as f: f.write(f"\n===== {time.strftime('%H:%M:%S')} {tag}\n{txt}\n")
    except Exception as e:
        print("자원 기록 실패:", e, flush=True)

def pick_card():
    """3060(가장 큰 카드)의 고유번호. 버스 순서로 고정해 다른 카드에 잘못 실리지 않게."""
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,uuid", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                           timeout=30, creationflags=NOWIN).stdout
        g = [l.split(",") for l in o.strip().splitlines() if l.count(",") >= 2]
        g = sorted(g, key=lambda x: ("3060" in x[0], int(x[1].strip() or 0)))
        return g[-1][2].strip(), g[-1][0].strip()
    except Exception as e:
        print("카드 고르기 실패:", e, flush=True); return "", ""

def kill_cmdline(pattern):
    """명령 줄에 pattern 이 들어간 프로세스를 창 없이 끈다(파워셸)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + pattern + "*' -and $_.ProcessId -ne $PID -and $_.Name -ne 'powershell.exe' } | "
          "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }")
    try:
        o = subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], capture_output=True, text=True,
                           timeout=60, creationflags=NOWIN).stdout.split()
        if o: print("끈 프로세스", pattern, o, flush=True)
    except Exception as e:
        print("프로세스 끄기 건너뜀:", pattern, e, flush=True)

def main():
    # 9차: 시작 19초 만에 「^C 일괄 작업을 끝내시겠습니까」로 죽음 — 어딘가에서 온 Ctrl+C 가 배치 파일·이 실행기를 끊음
    # (5·6차에 실행기만 먼저 죽고 학습이 남던 것도 같은 원인으로 봄). 실행기는 Ctrl+C 를 무시하고, 학습은 따로 묶어 전달되지 않게 한다.
    import signal
    for sg in ("SIGINT", "SIGBREAK"):
        if hasattr(signal, sg): signal.signal(getattr(signal, sg), signal.SIG_IGN)
    try:
        return _main()
    finally:
        game_mode(False)                  # 어떤 식으로 끝나든 집지니 예약 작업을 다시 켠다

def _main():
    for p, what in ((ENV, "학습용 파이썬"), (os.path.join(SD, "sdxl_train_network.py"), "학습 도구"), (CK, "바탕 모델")):
        if not os.path.exists(p): print("없음:", what, p); return 1
    # 2026-11-30 5차: 학습이 0걸음에서 10분 넘게 멈춤. 그림생성 프로그램이 카드 메모리 8.9GB를 쥐고 있어 학습이 공유 메모리로 넘친 것으로 봄.
    # 메모리 비우기 요청만으로는 부족해서, 학습 동안은 그림생성 프로그램을 아예 끈다(그릴 때 painter 가 다시 켬).
    # 앞선 학습이 남아 있으면 같이 끈다(두 학습이 카드를 나눠 쓰지 않게).
    print("카드 기다린 분:", wait_gpu(), flush=True)
    free_comfy()
    game_mode(True)                       # 집지니 예약 작업을 쉬게 함(10분 처리기가 읽음)
    kill_cmdline("chrome-headless-shell")  # 수집용 화면 없는 브라우저(처리기 28%·램 1GB 넘게 씀)
    kill_cmdline("sdxl_train_network")
    kill_cmdline("ComfyUI\\main.py")
    time.sleep(10)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    uid, nm = pick_card()
    env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
    if uid: env["CUDA_VISIBLE_DEVICES"] = uid
    print("학습 카드:", nm, uid, flush=True)
    name = os.environ.get("JJ_NAME") or ("우리그림체_판" + time.strftime("%Y%m%d"))   # 인물 전용 학습은 char_lora.py 가 이름·자료를 넘김
    out = os.path.join(ART, "학습"); os.makedirs(out, exist_ok=True)
    # 카드가 둘이라 가속 도구(accelerate launch)가 설정 파일의 「여러 카드 분산」을 따라가 윈도에서 멈춤(use_libuv 오류).
    # 명령 줄로 한 장을 줘도 설정 파일이 이겨서, 가속 도구를 거치지 않고 학습 파일을 바로 실행한다(카드 하나면 이것으로 충분).
    env["USE_LIBUV"] = "0"
    cmd = [ENV, os.path.join(ART, "jj_train.py"),   # 학습 도구를 감싼 실행 파일(글 이해 부분을 미리 계산 뒤 메모리에서 내림)
           "--pretrained_model_name_or_path", CK, "--train_data_dir", os.environ.get("JJ_DATA") or os.path.join(ART, "학습자료"),
           "--output_dir", out, "--output_name", name,
           "--resolution", f"{RES},{RES}", "--enable_bucket", "--min_bucket_reso", "512", "--max_bucket_reso", "1152",
           "--caption_extension", ".txt",
           # 설명 글 섞기(shuffle_caption)는 글 미리 계산(cache_text_encoder_outputs)과 함께 쓸 수 없어 뺐음
           "--network_module", "networks.lora", "--network_dim", os.environ.get("JJ_DIM", "16"), "--network_alpha", os.environ.get("JJ_ALPHA", "8"), "--network_train_unet_only",
           "--learning_rate", LR, "--unet_lr", LR, "--optimizer_type", "Adafactor",
           "--optimizer_args", "scale_parameter=False", "relative_step=False", "warmup_init=False",
           "--lr_scheduler", "cosine", "--lr_warmup_steps", "50", "--train_batch_size", "2",   # 10차 실측: 카드 12GB 중 7.5GB만 씀 → 한 번에 두 장씩(같은 학습을 약 1.5배 빨리)
           "--max_train_epochs", str(EPOCHS), "--save_every_n_epochs", "2",
           "--mixed_precision", "bf16", "--save_precision", "fp16",
           # 7차: 896·크기 16 으로도 걸음당 13초(정상 1.5~2.5초) — 12GB 카드에서 공유 메모리로 넘친 것.
           # 바탕 모델 그림 부분을 8비트로 싣고(--fp8_base) 학습 값도 bf16 으로만 들어 메모리를 크게 줄인다
           # 8차: 8비트 변환 단계에서 램이 모자라 죽음 → 빼고, 모델을 램 대신 카드로 바로 싣는다(--lowram)
           "--full_bf16", "--lowram", "--gradient_checkpointing", "--sdpa",
           "--cache_latents", "--cache_latents_to_disk", "--cache_text_encoder_outputs", "--seed", "42",
           # 윈도에서는 자료 읽기 일꾼마다 파이썬을 새로 띄워 학습 도구를 다시 불러옴(이 컴퓨터는 처음 불러오기에 10분).
           # 기본 8명이 한꺼번에 불러오느라 첫 걸음 전에 오래 멈춤 → 그림은 미리 계산해 두었으니 일꾼 없이 읽는다
           "--max_data_loader_n_workers", "0"]
    if os.environ.get("JJ_WEIGHTS") and os.path.exists(os.environ["JJ_WEIGHTS"]):
        # 2026-11-30 소품 이어 학습: 기존 학습 파일 값을 불러와 이어서(최적화 상태는 없이 값만). 크기는 파일에서 읽음
        cmd += ["--network_weights", os.environ["JJ_WEIGHTS"], "--dim_from_weights"]
        print("이어 학습:", os.environ["JJ_WEIGHTS"], flush=True)
    if os.environ.get("JJ_SAVE_STEPS"):
        # 2026-12-01 낮은 순위 후보 작업(char_night.py): 학습 상태(옵티마이저 포함)를 N걸음마다 저장해 그리기에 자리를 내주고 저장 지점부터 이어 돈다
        cmd += ["--save_every_n_steps", os.environ["JJ_SAVE_STEPS"], "--save_state"]
    if os.environ.get("JJ_RESUME") and os.path.isdir(os.environ["JJ_RESUME"]):
        cmd += ["--resume", os.environ["JJ_RESUME"]]; print("저장 지점에서 이어 학습:", os.environ["JJ_RESUME"], flush=True)
    snapshot("학습 직전")
    log = os.path.join(out, name + "_기록.txt")
    print("학습 시작:", time.strftime("%H:%M:%S"), "· 기록:", log, flush=True)
    t = time.time()
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        pr = subprocess.Popen(cmd, cwd=SD, env=env, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN | 0x00000200)   # 새 묶음: Ctrl+C 가 학습까지 가지 않게
        last, size, snap = time.time(), 0, time.time()
        while pr.poll() is None:
            if time.time() - snap > 300: snapshot("학습 중"); snap = time.time()   # 5분마다 자원 기록                     # 오류가 찍힌 뒤 기록이 10분 넘게 멈추면 매달린 것 → 끝냄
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
    game_mode(False)                      # 집지니 예약 작업 다시 켬
    snapshot("학습 끝")
    if rc != 0 and env.get("JJ_FREE_TE", "1") == "1":
        try: tail = open(log, "rb").read()[-6000:].decode("utf-8", "replace")
        except Exception: tail = ""
        if "meta" in tail or "Traceback" in tail:
            print("글 이해 내리기를 끄고 다시 학습", flush=True)
            env["JJ_FREE_TE"] = "0"
            with open(log, "a", encoding="utf-8", errors="replace") as f:
                rc = subprocess.run(cmd, cwd=SD, env=env, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN | 0x00000200).returncode
    print(f"학습 끝: 돌려준 값 {rc} · {(time.time() - t) / 60:.0f}분 · 결과 {os.path.join(out, name + '.safetensors')}")
    return rc

if __name__ == "__main__":
    sys.exit(main())
