# -*- coding: utf-8 -*-
# 경량판시험 구동기(SDK작업 경량판시험 2026-12-03, 새 파일 — 깊이제어시험.py·qwen_edit.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "경량판시험", "인자": ["<주문 이름>", "<판>"]}   판 = int8 | q4 | q5
#        미리보기(그리지 않음): python 경량판시험.py <주문 이름> <판> 보기
#  int8 = 지금 판(qwen_image_2.1_int8_convrot + 제어 원본 bf16) — 깊이제어시험과 같음.
#  q4   = 그림 모델 GGUF Q4_K_M(unsloth, leejet ComfyUI-GGUF 의 UnetLoaderGGUF) + 제어 패치 asym_w4a8_int8(우리 변환, ModelPatchLoader 그대로).
#  q5   = 그림 모델 GGUF Q5_K_M(unsloth) + 같은 4비트 제어 패치 (감독 20:02 고친 비교 구성).
#  글 읽기(JJ 노드, 한 번만)·4걸음 학습 파일·화풍 학습 파일·깊이 제어 붙이는 자리는 깊이제어시험과 같음 — 바뀌는 것은 그림 모델 불러오기와 패치 파일 두 가지뿐.
#  장마다 그리기 초·3060 최대 MB 는 기록\SDK작업\경량판시험\<주문>_깊이기록.jsonl, 장마다 서버 기록 중 불러오기·덜어 냄 줄은 <주문>_서버기록.jsonl.
import io, json, os, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import 깊이제어시험 as D
Q = D.Q
GGUFS = {"q4": "qwen-image-2.1-Q4_K_M.gguf", "q5": "qwen-image-2.1-Q5_K_M.gguf"}
GGUFS.update({k + "p": v for k, v in list(GGUFS.items())})   # q4p·q5p = 같은 파일, 학습 파일 패치를 3060 에서(UnetLoaderGGUFAdvanced patch_on_device, 12-03 21:40 2묶음)
GGUF = GGUFS["q4"]
PATCH4 = "Qwen-Image-2.1-Fun-Controlnet-Union_w4a8.safetensors"
REC = os.path.join(Q.ART, "기록", "SDK작업", "경량판시험")
KEEP = ("Requested to load", "loaded completely", "loaded partially", "Staged", "offload", "lowvram", "Out of memory", "OOM",
        "Prompt executed", "gguf", "GGUF", "quantization", "MixedPrecision", "Unloaded", "unload", "Error", "error",
        "s/it]", "it/s]")   # 걸음 진행 줄(「4/4 [00:17<」) — 실행초 − 걸음초 = 올리기 초 (12-03 20:20)


def server_lines(since):
    try:
        s = json.load(urllib.request.urlopen("http://127.0.0.1:8188/internal/logs", timeout=10))
        s = s if isinstance(s, str) else json.dumps(s, ensure_ascii=False)
    except Exception as e:
        return [f"기록 못 읽음 {e}"]
    out, ts = [], ""
    for ln in s.splitlines():
        if ln[:4].isdigit() and ln[4:5] == "-": ts = ln[:26]
        else: ln = ts + " | " + ln   # 걸음 진행 줄은 때 표시 없이 다음 줄로 이어짐 → 앞 줄의 때를 붙임
        if ts >= since and any(k in ln for k in KEEP) and "lora key not loaded" not in ln:
            out.append(ln[:260].replace("\x1b[32m", "").replace("\x1b[0m", ""))
    return out


GGUF_NODE = os.path.join(Q.comfy.COMFY, "custom_nodes", "ComfyUI-GGUF", "loader.py")


def server_pid_start():
    """그림 서버(main.py --port 8188) 프로세스 번호와 켠 시각(초)."""
    import subprocess
    ps = ("Get-CimInstance Win32_Process | ? { $_.CommandLine -match 'ComfyUI\\\\main.py' -and $_.CommandLine -match '8188' } | "
          "% { '' + $_.ProcessId + ' ' + ([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds() }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60, creationflags=0x08000000).stdout
    rows = [l.split() for l in out.splitlines() if l.strip()]
    return [(int(a), int(b)) for a, b in rows]


def ensure_gguf_server():
    """leejet ComfyUI-GGUF(큐원 2.1 알아보기)를 덮은 뒤에 켜진 서버인지 보고, 아니면 서버 대기열이 비었을 때만 원래 인자(comfy.start)로 다시 켬."""
    import subprocess
    ps = server_pid_start(); inst = os.path.getmtime(GGUF_NODE)
    if ps and all(t > inst for _, t in ps):
        print("  서버가 leejet 노드 설치 뒤에 켜져 있음 — 재시작 안 함", flush=True); return
    for _ in range(120):   # 최대 10분: 다른 그림이 서버에서 돌고 있으면 기다림
        q = Q.comfy._req("/queue")
        if not q.get("queue_running") and not q.get("queue_pending"): break
        time.sleep(5)
    else:
        raise SystemExit("서버 대기열이 10분 동안 안 비어 재시작 못 함 — 그대로 둠")
    for pid, _ in ps:
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=0x08000000)
    t = time.time()
    while Q.comfy.alive() and time.time() - t < 60: time.sleep(1)
    ok = Q.comfy.start(wait=300)
    print(f"  서버 재시작(leejet GGUF 켜기) {'됨' if ok else '실패'} {time.time() - t:.0f}초", flush=True)
    with io.open(os.path.join(REC, "서버재시작.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "끈": [p for p, _ in ps], "됨": ok, "초": round(time.time() - t, 1)}, ensure_ascii=False) + "\n")
    if not ok: raise SystemExit("서버 재시작 실패")


def main(rn, pan, look=False):
    global GGUF
    assert pan in ("int8", "int8w4") + tuple(GGUFS), "판 = int8 | int8w4 | q4 | q5 | q4p | q5p"
    if pan == "int8w4": D.PATCH = PATCH4   # 12-03 22:30 감독: 그림은 int8 그대로, 제어만 4비트(7.55→2.1기가) — 3060 12기가에 통째로 들어가는지
    os.makedirs(REC, exist_ok=True)
    D.REC_DIR = REC
    if pan in GGUFS:
        GGUF = GGUFS[pan]
        D.PATCH = PATCH4
        draw0 = Q.wf_draw21

        def draw(key, seed, *a, **k):
            wf = draw0(key, seed, *a, **k)
            wf["1"] = ({"class_type": "UnetLoaderGGUFAdvanced", "inputs": {"unet_name": GGUF, "dequant_dtype": "default", "patch_dtype": "default", "patch_on_device": True}}
                       if pan.endswith("p") else {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": GGUF}})
            return wf
        Q.wf_draw21 = draw
        if not look: ensure_gguf_server()
    run0 = Q.comfy.run

    def run(wf, *a, **k):
        is_draw = isinstance(wf, dict) and wf.get("7", {}).get("class_type") == "KSampler" and "21" in wf
        since = time.strftime("%Y-%m-%dT%H:%M:%S")
        try: return run0(wf, *a, **k)
        finally:
            if is_draw:
                rec = {"판": pan, "모델": wf["1"]["class_type"] + ":" + str(list(wf["1"]["inputs"].values())[0]),
                       "패치": (wf.get("50") or {}).get("inputs", {}).get("name"), "씨앗": wf["7"]["inputs"].get("seed"),
                       "서버": server_lines(since), "때": time.strftime("%Y-%m-%d %H:%M:%S")}
                with io.open(os.path.join(REC, rn + "_서버기록.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    Q.comfy.run = run
    # 12-03 21:15: 뒷처리(배경판 위 오려 합성)는 이 시험에 필요 없음(판정은 _흰바탕.png) — int8 요청이 그 안 인물 분리(onnxruntime)에서 13분 멈춰 감독이 끔.
    Q.ep_bg_finish = lambda *a, **k: print("  ── 경량판시험: 뒷처리(오려 합성) 건너뜀 — 판정은 흰바탕 원본", flush=True)
    print(f"── 경량판시험 {rn} 판 {pan}: 그림 모델 {'GGUF ' + GGUF if pan in GGUFS else Q.DIFF} · 제어 {D.PATCH}", flush=True)
    D.main(rn, look=look)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], look=len(sys.argv) > 3 and sys.argv[3] == "보기")
