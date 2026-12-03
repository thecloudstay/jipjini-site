# -*- coding: utf-8 -*-
r"""그림 서버 모델 미리 읽기(2026-12-03 곁자원채우기) — 큰 모델 파일을 윈도 대기 캐시(standby)에 올려 두어
그림 서버가 모델을 다시 올릴 때 D:(하드 디스크, 약 150MB/s) 대신 메모리(약 2GB/s)에서 읽게 한다. 그림 서버·3060 은 건드리지 않음.

  pythonw 모델미리읽기.py            ← 5분마다 돎(멈춤: 기록\SDK작업\곁자원채우기\미리읽기멈춤)
  python  모델미리읽기.py 한번 | 재기  ← 한 바퀴 / 캐시에 있는 몫만 재기
근거: 파일을 차례로 읽으면 캐시 관리자가 페이지를 대기 목록에 둔다(learn.microsoft.com 캐시·메모리 관리, Old New Thing 2016-02-25,
      github.com/FRex/rampin). 대기 목록은 「남은 메모리」로 세지만 새 파일을 읽으면 오래된 대기 페이지부터 밀려남.
지킴 규칙(3060 방해 금지):
  · 「뜨거운」 모델(그림 서버 기록 끝 400KB 에 이름이 나오거나, 요청\ 의 기다리는 요청·주문에 이름이 있는 것)만 읽는다.
    안 쓰는 모델은 빈 페이지(Free & Zero)가 파일 크기 + 2GB 넘게 있을 때만 — 쓰는 모델의 캐시를 밀어내지 않게.
  · 본체 사용량(전체 − 남은)이 34GB 를 넘으면 쉰다. 처리 장치 유휴 우선순위, 16MB 씩 읽음.
기록: 기록\SDK작업\곁자원채우기\미리읽기.jsonl(바퀴마다: 파일별 캐시 몫·읽은 GB·걸린 초·빈 페이지·쉼)
"""
import ctypes, glob, json, os, random, subprocess, sys, time

MODELS = {
    "qwen_image_2.1_int8": r"D:\comfy_models\diffusion_models\qwen_image_2.1_int8_convrot.safetensors",
    "qwen3vl_8b_int8": r"D:\comfy_models\text_encoders\qwen3vl_8b_int8_convrot.safetensors",
    "Controlnet-Union": r"D:\comfy_models\model_patches\Qwen-Image-2.1-Fun-Controlnet-Union_w4a8.safetensors",   # 12-04: 제어 4비트 확정(2.1GB)
}
# 12-04 00:10 D:\comfy_models 는 E:\comfy_models 로 이어진 연결 — E:(반도체 디스크)에서 읽어 메모리 대기 캐시에 올림
KEYS = {"qwen_image_2.1_int8": ["qwen_image_2.1_int8", "QwenImage21"], "qwen3vl_8b_int8": ["qwen3vl_8b_int8"],
        "Controlnet-Union": ["Controlnet-Union", "Fun-Controlnet", "Union.safetensors"]}
LOG = r"C:\comfy\ComfyUI_windows_portable\자동실행_기록.txt"
REQ = r"D:\art_train\요청"; ORD = r"D:\art_train\주문"
OUT = r"D:\art_train\기록\SDK작업\곁자원채우기"; JL = os.path.join(OUT, "미리읽기.jsonl"); STOP = os.path.join(OUT, "미리읽기멈춤")
USED_MAX_GB = 34.0; FREE_MARGIN_GB = 2.0; CHUNK = 16 << 20
NOWIN = 0x08000000


class MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]


def used_gb():
    m = MS(); m.dwLength = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return (m.ullTotalPhys - m.ullAvailPhys) / 2**30


def free_zero_gb():
    """빈 페이지(Free & Zero) — 대기 캐시를 밀어내지 않고 쓸 수 있는 몫. 성능 카운터 하나만 읽음."""
    try:
        t = subprocess.run(["powershell", "-NoProfile", "-Command", r"(Get-Counter '\Memory\Free & Zero Page List Bytes').CounterSamples[0].CookedValue"],
                           capture_output=True, timeout=30, creationflags=NOWIN).stdout.decode("ascii", "ignore")
        return float(t.strip().splitlines()[-1]) / 2**30
    except Exception: return 0.0


def cached_share(p, n=24, size=2 << 20):
    """파일 여기저기 2MB 를 읽어 300MB/s 넘으면 캐시에 있다고 봄(하드 디스크 탐색+읽기 ≈ 25ms → 약 80MB/s. 800 문턱은 처리 장치가 바쁠 때 유휴 우선순위 읽기가 밀려 헛놓침이 났음)."""
    s = os.path.getsize(p); hit = 0
    with open(p, "rb", buffering=0) as h:
        for i in range(n):
            h.seek(int((s - size) * (i + 0.5) / n)); t = time.perf_counter(); h.read(size)
            if size / 2**20 / max(1e-6, time.perf_counter() - t) > 300: hit += 1
    return round(hit / n, 3)


def hot_names():
    hot = set(); txt = ""
    try:
        s = os.path.getsize(LOG)
        with open(LOG, "rb") as f: f.seek(max(0, s - 400_000)); txt = f.read().decode("utf-8", "ignore")
    except OSError: pass
    for f in glob.glob(os.path.join(REQ, "*.json")):
        try:
            t = open(f, encoding="utf-8", errors="ignore").read(); txt += t
            j = json.loads(t); rn = j.get("회차") if isinstance(j, dict) else None
            if rn and os.path.exists(os.path.join(ORD, rn + ".json")): txt += open(os.path.join(ORD, rn + ".json"), encoding="utf-8", errors="ignore").read()
        except Exception: pass
    for k, ws in KEYS.items():
        if any(w in txt for w in ws): hot.add(k)
    return hot


def warm(p):
    t0 = time.time(); n = 0; rest = 0.0
    with open(p, "rb", buffering=0) as h:
        while True:
            while used_gb() > USED_MAX_GB:
                if os.path.exists(STOP): return n, time.time() - t0, rest
                time.sleep(10); rest += 10
            b = h.read(CHUNK)
            if not b: break
            n += len(b)
    return n, time.time() - t0, rest


def one_round(measure_only=False):
    hot = hot_names(); rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "뜨거움": sorted(hot), "사용GB": round(used_gb(), 2), "파일": {}}
    for k, p in MODELS.items():
        if not os.path.exists(p): rec["파일"][k] = {"없음": True}; continue
        sz = os.path.getsize(p) / 2**30; sh = cached_share(p); r = {"GB": round(sz, 2), "캐시몫": sh}
        if not measure_only and sh < 0.8:
            fz = free_zero_gb(); r["빈페이지GB"] = round(fz, 2)
            if k in hot or fz > sz * (1 - sh) + FREE_MARGIN_GB:
                n, sec, rest = warm(p); r.update(읽은GB=round(n / 2**30, 2), 초=round(sec, 1), 쉰초=rest, 뒤캐시몫=cached_share(p))
            else: r["건너뜀"] = "안 쓰는 모델 — 빈 페이지가 모자라 쓰는 모델 캐시를 밀어낼 수 있음"
        rec["파일"][k] = r
    with open(JL, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def main():
    try:
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00000040)   # 유휴
    except Exception: pass
    os.makedirs(OUT, exist_ok=True)
    a = sys.argv[1] if len(sys.argv) > 1 else ""
    if a in ("한번", "재기"): print(json.dumps(one_round(a == "재기"), ensure_ascii=False)); return
    while not os.path.exists(STOP):
        one_round()
        for _ in range(30):
            if os.path.exists(STOP): break
            time.sleep(10)


if __name__ == "__main__":
    main()
