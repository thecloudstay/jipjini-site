"""큐원4 GGUF 내려받기 — 이어받기 + SHA256 확인. 창 없이(pythonw) 돌린다.
두 번째 조각(단어표 부분)은 3·2·4비트판이 같은 파일이라 내려받지 않고 하드 링크로 둔다(해시 419b93… 확인, 12-13).
기록: F:\\llm\\logs\\받기.log"""
import hashlib, os, time, urllib.request

LOG = r"F:\llm\logs\받기.log"
HF = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/main/"
M = r"F:\llm\models\Qwen4-35B-A3B"
JOBS = [  # (주소 꼬리, 저장 자리, 크기, sha256) — 시험용 2비트 먼저
    ("UD-Q2_K_XL/Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf", 16161538144,
     "f24fad17c2c44302e95b501338790ab60b71da283e91460c4222a420cf01d406"),
    ("UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf", 20516282464,
     "9ac1d6d207656af457571f7acd06896f0af1a71c40cd14ea1c99d2c1d2bd1832"),
]


def log(s):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%m-%d %H:%M:%S ") + s + "\n")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(16 << 20)
            if not b:
                return h.hexdigest()
            h.update(b)


def fetch(tail, size, want):
    dst = os.path.join(M, *tail.split("/"))
    ok = dst + ".확인됨"
    if os.path.exists(ok) and os.path.getsize(dst) == size:
        log(f"있음 {tail}"); return True
    for attempt in range(40):
        have = os.path.getsize(dst) if os.path.exists(dst) else 0
        if have > size:
            os.replace(dst, dst + ".넘침"); have = 0
        if have < size:
            try:
                req = urllib.request.Request(HF + tail, headers={"User-Agent": "local-test", "Range": f"bytes={have}-"})
                with urllib.request.urlopen(req, timeout=120) as r, open(dst, "ab") as f:
                    last = time.time(); n = have
                    while True:
                        b = r.read(8 << 20)
                        if not b:
                            break
                        f.write(b); n += len(b)
                        if time.time() - last > 120:
                            log(f"... {os.path.basename(dst)} {n/1e9:.2f}/{size/1e9:.2f}GB"); last = time.time()
            except Exception as e:
                log(f"다시 {attempt} {os.path.basename(dst)}: {e}"); time.sleep(15); continue
        if os.path.getsize(dst) == size:
            got = sha(dst)
            if got == want:
                open(ok, "w").write(want); log(f"끝 {tail} sha 맞음"); return True
            log(f"sha 틀림 {tail} {got} — 처음부터"); os.replace(dst, dst + ".틀림")
    return False


log("시작")
for t, s, h in JOBS:
    if not fetch(t, s, h):
        log(f"실패 {t}")
log("모두 끝")
