# -*- coding: utf-8 -*-
r"""입모양 시간표 — 대사 소리 파일 → 시간별 입모양 번호(A~H, X) JSON + 칸표(24칸, 3칸 잡기).
(2026-12-01 기술 감독. 대표 「입모양·눈깜빡임 자동화를 가장 좋은 것으로 바로 적용」)

쓰는 도구: 루바브 립싱크 1.14.0 (엠아이티 허가, 허가대장 번호 「루바브」 줄). 결과 입모양 자료는 우리 것(허가 원문 요약 절).
설치 자리: <코드>\도구\루바브\  (대표 컴퓨터 D:\croll\코드\도구\루바브\)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "입모양시간표", "인자": ["설치"]}            ← 깃허브 공개 배포본을 받아 해시 확인 후 풀기
  {"작업": "실행", "파일": "입모양시간표", "인자": ["자체검사"]}        ← 설치 확인 + 합성 소리로 전 과정 시험(대표 폴더는 안 건드림)
  {"작업": "실행", "파일": "입모양시간표", "인자": ["첫장", "s01L"]}    ← 대사 소리 한 개만 돌려 형식·수치 검사
  {"작업": "실행", "파일": "입모양시간표", "인자": ["돌기", "s01L"]}    ← 첫장 통과 표시가 있으면 그 화 대사 전부
명령 줄에서 한 파일:  python 입모양시간표.py 하나 <소리파일> <내놓을.json> [대본 글]

읽는 것  D:\art_train\소리\대사\<화>\*.wav (없으면 D:\art_train\소리\<화>\*.wav). 같은 이름 .txt 가 있으면 대본으로 씀
내놓는 것 D:\art_train\결과\<화>_입모양\<대사>.json
  {"소리":…, "길이":초, "인식기":"phonetic", "모양":[{"시작","끝","모양"}…],        ← 루바브 원래 9종
   "모양6":[…], "칸표24":[칸마다 A~F], "칸표_90년대":[칸마다 닫힘·반·열림], "대본보정": bool}
  기록 D:\art_train\기록\입모양시간표.txt · 잠금 D:\art_train\기록\입모양시간표.lock

한국어 처리(2026-12-01 시험, art/점검/입모양_시험.md)
  루바브의 소리 인식기 둘 중 「pocketSphinx」는 영어 낱말 사전이라 한국어에 못 쓴다. 「phonetic」(소리 조각만 보는 인식기)을 쓴다.
  우리 대사 5줄 시험: 글에서 뽑은 입 갈래 순서와 59% 일치(대본 보정 뒤 76%), 닫힘(ㅁㅂㅍ) 기대 15 → 17(거의 맞음),
  「ㅏ」 넓게 벌림을 거의 못 냄(기대 13 → 2), 모음 순서는 무작위(53%)와 큰 차이 없음, 둥근 입(ㅗㅜ)을 지나치게 냄(기대 5 → 19).
  그래서 대본이 있으면 「대본보정」을 건다: 시간 자리는 루바브 것을 두고, 순서를 글에서 뽑은 갈래와 맞춰 모음 모양만 바꾼다.
"""
import difflib, hashlib, json, os, shutil, subprocess, sys, tempfile, time, traceback, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
VER = "1.14.0"
REL = "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v{v}/Rhubarb-Lip-Sync-{v}-{os}.zip"
SHA = {"Windows": "62fa416a8d5e382a3828ee4bef358ce520d0b4cabdeaea75a7ac266d098d1fe3",   # 2026-12-01 받아서 잰 값
       "Linux": "a9a9074862cff47b2d59b8bf399a678a3b0b74f9452ad6ad94cb292913dd8667"}
TOOL = os.path.join(HERE, "루바브")
LOCK_STALE = 3 * 3600
FPS, HOLD = 24, 3          # 90년대 관습: 입 모양 3칸 잡기(초당 8장) — art/점검/조사_90년대호흡.md 107줄
SIX = {"A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F", "G": "B", "H": "C", "X": "A"}   # 그릴 입 6종으로 줄임
NINETIES = {"A": "닫힘", "X": "닫힘", "B": "반", "G": "반", "H": "반", "F": "반", "C": "열림", "D": "열림", "E": "열림"}


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


class Log:
    def __init__(self): self.path = None
    def __call__(self, *a):
        s = f"[{_now()}] " + " ".join(str(x) for x in a)
        if self.path:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f: f.write(s + "\n")
            except Exception: pass
        try: print(s, flush=True)
        except Exception: pass


log = Log()


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            c = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
            return bool(ok) and c.value == 259
        except Exception: return False
    try: os.kill(pid, 0); return True
    except Exception: return False


def lock(p):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, json.dumps({"pid": os.getpid(), "때": _now()}).encode()); os.close(fd); return True
        except FileExistsError:
            try: j = json.load(open(p, encoding="utf-8"))
            except Exception: j = {}
            try: age = time.time() - os.path.getmtime(p)
            except OSError: age = 0
            if _alive(j.get("pid")) and age < LOCK_STALE: return False
            try: os.remove(p)
            except OSError: return False
    return False


def unlock(p):
    try:
        if json.load(open(p, encoding="utf-8")).get("pid") == os.getpid(): os.remove(p)
    except Exception: pass


def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def exe(tool=None):
    tool = tool or TOOL
    name = "rhubarb.exe" if os.name == "nt" else "rhubarb"
    for root, _, files in os.walk(tool):
        if name in files: return os.path.join(root, name)
    return None


def install(tool=None):
    """깃허브 배포본 받기 → 해시 확인 → 풀기. 이미 있으면 건너뜀."""
    tool = tool or TOOL
    if exe(tool): log("루바브 이미 있음:", exe(tool)); return exe(tool)
    osn = "Windows" if os.name == "nt" else "Linux"
    url = REL.format(v=VER, os=osn)
    os.makedirs(tool, exist_ok=True)
    zp = os.path.join(tool, f"받기_{VER}.zip")
    log("받기:", url)
    urllib.request.urlretrieve(url, zp)
    got = _sha256(zp)
    if got != SHA[osn]:
        os.remove(zp); raise RuntimeError(f"해시 다름 — 받은 파일을 버림({got[:12]}…)")
    with zipfile.ZipFile(zp) as z: z.extractall(tool)
    os.remove(zp)
    e = exe(tool)
    if not e: raise RuntimeError("풀었는데 실행 파일이 없음")
    if os.name != "nt": os.chmod(e, 0o755)
    with open(os.path.join(tool, "출처.txt"), "w", encoding="utf-8") as f:
        f.write(f"루바브 립싱크 {VER}\n출처 {url}\n해시(sha256) {got}\n허가 엠아이티(풀린 폴더의 LICENSE.md 원문)\n받은 때 {_now()}\n")
    log("설치 끝:", e); return e


# ── 한국어 대본 → 입 갈래(닫·좁·중·넓·둥) ─────────────────────────
_ON = list("ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ")
_V = list("ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ")
_CO = [""] + list("ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
_VC = {"ㅏ": "넓", "ㅑ": "넓", "ㅐ": "중", "ㅒ": "중", "ㅓ": "중", "ㅕ": "중", "ㅔ": "중", "ㅖ": "중", "ㅗ": "둥", "ㅛ": "둥", "ㅜ": "둥", "ㅠ": "둥",
       "ㅡ": "좁", "ㅣ": "좁", "ㅢ": "좁", "ㅘ": "둥넓", "ㅙ": "둥중", "ㅚ": "둥중", "ㅝ": "둥중", "ㅞ": "둥중", "ㅟ": "둥좁"}
_RC = {"A": "닫", "B": "좁", "G": "좁", "H": "좁", "C": "중", "D": "넓", "E": "둥", "F": "둥", "X": "쉼"}
_CLS2SHAPE = {"닫": "A", "좁": "B", "중": "C", "넓": "D", "둥": "E"}
_BILAB = ("ㅁ", "ㅂ", "ㅄ", "ㄻ", "ㄼ", "ㄿ", "ㅍ")


def text_classes(t):
    seq = []
    for ch in t or "":
        c = ord(ch) - 0xAC00
        if not 0 <= c < 11172:
            if ch in ",.!?…": seq.append("쉼")
            continue
        o, v, k = _ON[c // 588], _V[(c % 588) // 28], _CO[c % 28]
        if o in "ㅁㅂㅃㅍ": seq.append("닫")
        seq.extend(_VC[v])
        if k in _BILAB: seq.append("닫")
    out = []
    for s in seq:
        if not out or out[-1] != s: out.append(s)
    while out and out[-1] == "쉼": out.pop()
    while out and out[0] == "쉼": out.pop(0)
    return out


def script_fix(cues, text):
    """시간 자리는 그대로, 순서를 대본 갈래와 맞춘 뒤 바뀐 줄의 모양만 대본 쪽으로. (말 없는 X 는 안 건드림)"""
    want = text_classes(text)
    idx = [i for i, c in enumerate(cues) if c["value"] != "X"]
    got = [_RC[cues[i]["value"]] for i in idx]
    if not want or not got: return cues, 0
    sm = difflib.SequenceMatcher(None, want, got, autojunk=False)
    out = [dict(c) for c in cues]; n = 0
    for tag, a0, a1, b0, b1 in sm.get_opcodes():
        if tag != "replace": continue
        for k in range(b1 - b0):   # 대본 쪽이 짧으면 마지막 것을 이어 씀
            w = want[a0 + min(k * (a1 - a0) // max(1, b1 - b0), a1 - a0 - 1)]
            if w in _CLS2SHAPE:
                i = idx[b0 + k]
                if _RC[out[i]["value"]] != w: out[i]["value"] = _CLS2SHAPE[w]; n += 1
    return out, n


def frames(cues, dur, fps=FPS, hold=HOLD, table=SIX):
    """초 단위 모양 → 칸마다 모양. hold 칸씩 잡되, 닫힘(A)은 짧아도 한 번은 꼭 보이게."""
    n = max(1, int(round(dur * fps)))
    raw = []
    for f in range(n):
        t = f / fps; v = "X"
        for c in cues:
            if c["start"] <= t < c["end"]: v = c["value"]; break
        raw.append(table.get(v, v))
    out = []
    for f in range(0, n, hold):
        seg = raw[f:f + hold]
        pick = "A" if ("A" in seg and table is SIX and seg.count("A") < len(seg) and raw[max(0, f - 1)] != "A") else max(set(seg), key=seg.count)
        out.extend([pick] * len(seg))
    return out[:n]


def to_wav(src, tmpdir):
    if src.lower().endswith(".wav"): return src
    ff = None
    try:
        import layer_motion; ff = layer_motion.ffmpeg_exe()
    except Exception: pass
    ff = ff or shutil.which("ffmpeg")
    if not ff: raise RuntimeError("ffmpeg 없음 — wav 로 넣어 주세요")
    dst = os.path.join(tmpdir, "in.wav")
    subprocess.run([ff, "-y", "-v", "error", "-i", src, "-ac", "1", "-ar", "16000", dst], check=True, creationflags=NOWIN, timeout=120)
    return dst


def run_one(src, dst, text=None, tool=None):
    e = exe(tool)
    if not e: raise RuntimeError("루바브가 설치되지 않음 — 「설치」 먼저")
    with tempfile.TemporaryDirectory() as td:
        wav = to_wav(src, td); raw = os.path.join(td, "out.json")
        t0 = time.time()
        r = subprocess.run([e, "-q", "-r", "phonetic", "-f", "json", "--extendedShapes", "GHX", "-o", raw, wav],
                           capture_output=True, text=True, errors="ignore", creationflags=NOWIN, timeout=600)
        if r.returncode != 0 or not os.path.exists(raw): raise RuntimeError("루바브 실패: " + (r.stderr or "")[-300:])
        d = json.load(open(raw, encoding="utf-8")); sec = round(time.time() - t0, 2)
    cues = d["mouthCues"]; dur = float(d["metadata"]["duration"])
    fixed, nfix = script_fix(cues, text) if text else (cues, 0)
    res = {"소리": os.path.abspath(src), "길이": dur, "인식기": "phonetic", "걸린초": sec, "대본": text or "",
           "대본보정": bool(text), "보정한_모양수": nfix,
           "모양_원래": [{"시작": c["start"], "끝": c["end"], "모양": c["value"]} for c in cues],
           "모양": [{"시작": c["start"], "끝": c["end"], "모양": c["value"]} for c in fixed],
           "모양6": [{"시작": c["start"], "끝": c["end"], "모양": SIX[c["value"]]} for c in fixed],
           "입": [{"시작초": c["start"], "끝초": c["end"], "모양": c["value"]} for c in fixed],   # 눈입합성.py 가 읽는 꼴
           "칸수": FPS, "잡기": HOLD, "칸표24": frames(fixed, dur), "칸표_90년대": frames(fixed, dur, table=NINETIES)}
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    json.dump(res, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


def check(res):
    """넘기기 전 검사: 형식·수치."""
    bad = []
    if not res.get("모양"): bad.append("모양 없음")
    if abs(len(res["칸표24"]) - res["길이"] * FPS) > 1.5: bad.append("칸 수가 길이와 안 맞음")
    if set(res["칸표24"]) - set("ABCDEF"): bad.append("6종 밖 모양")
    talk = [c for c in res["모양"] if c["모양"] != "X"]
    if res["길이"] > 1.0 and len(talk) < 2: bad.append("말하는데 입이 거의 안 움직임")
    if any(c["끝"] <= c["시작"] for c in res["모양"]): bad.append("시간 거꾸로")
    return bad


def _lines(ep):
    for d in (os.path.join(ART, "소리", "대사", ep), os.path.join(ART, "소리", ep)):
        if os.path.isdir(d):
            fs = sorted(f for f in os.listdir(d) if f.lower().endswith((".wav", ".mp3", ".ogg")))
            if fs: return d, fs
    return None, []


def _text_for(d, f):
    p = os.path.join(d, os.path.splitext(f)[0] + ".txt")
    try: return open(p, encoding="utf-8").read().strip()
    except Exception: return None


def batch(ep, first_only):
    d, fs = _lines(ep)
    if not fs: log("대사 소리가 없음:", ep); return 1
    out = os.path.join(ART, "결과", f"{ep}_입모양"); os.makedirs(out, exist_ok=True)
    flag = os.path.join(out, "첫장_통과.json")
    if not first_only and not os.path.exists(flag):
        log("첫장 통과 표시가 없어 첫장부터"); r = batch(ep, True)
        if r: return r
    todo = fs[:1] if first_only else fs
    bad_all = {}
    for i, f in enumerate(todo):
        res = run_one(os.path.join(d, f), os.path.join(out, os.path.splitext(f)[0] + ".json"), _text_for(d, f))
        bad = check(res)
        log(f"{f}: {res['길이']:.2f}초, 모양 {len(res['모양'])}개, 보정 {res['보정한_모양수']}, {res['걸린초']}초 걸림", "걸림:" + ",".join(bad) if bad else "통과")
        if bad: bad_all[f] = bad
        if len(bad_all) >= 3 and list(bad_all)[-3:] == [os.path.basename(x) for x in todo[i - 2:i + 1]]:
            log("같은 결함 3건 연속 — 멈춤"); return 2
    if first_only:
        if bad_all: log("첫장 걸림 — 전체를 돌리지 않음"); return 2
        json.dump({"때": _now(), "파일": todo[0]}, open(flag, "w", encoding="utf-8"), ensure_ascii=False)
    log(f"끝: {len(todo)}건, 걸림 {len(bad_all)}건 → {out}")
    return 0


def selftest():
    """설치 확인 + 합성 소리(사인파 모음 흉내)로 형식 검사. 대표 폴더는 안 건드림."""
    import math, struct, wave
    ok = True
    def must(c, m):
        nonlocal ok; log(("통과 " if c else "실패 ") + m); ok &= bool(c)
    must(text_classes("바로 그때!") == ["닫", "넓", "둥", "좁", "중"], "대본 갈래 뽑기")
    fx, n = script_fix([{"start": 0, "end": .1, "value": "A"}, {"start": .1, "end": .3, "value": "E"}], "바")
    must(fx[1]["value"] == "D" and n == 1, "대본보정이 모음만 바꿈")
    must(frames([{"start": 0, "end": 1, "value": "D"}], 1.0)[:3] == ["D"] * 3, "칸표")
    with tempfile.TemporaryDirectory() as td:
        e = exe() or install(os.path.join(td, "루바브"))
        p = os.path.join(td, "t.wav"); sr = 16000
        with wave.open(p, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            fr = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * (220 if (i // 4000) % 2 else 0) * i / sr))) for i in range(sr * 2))
            w.writeframes(fr)
        res = run_one(p, os.path.join(td, "t.json"), "아아", tool=os.path.dirname(e) if e else None)
        must(len(res["칸표24"]) == 48, "2초 → 48칸")
        must(not (set(res["칸표24"]) - set("ABCDEF")), "6종 안")
    log("자체검사", "통과" if ok else "실패"); return 0 if ok else 1


def main(argv):
    log.path = os.path.join(ART, "기록", "입모양시간표.txt")
    cmd = argv[0] if argv else "자체검사"
    if cmd == "하나" and len(argv) >= 3:
        r = run_one(argv[1], argv[2], argv[3] if len(argv) > 3 else None); print(json.dumps(check(r), ensure_ascii=False)); return 0
    lk = os.path.join(ART, "기록", "입모양시간표.lock")
    if not lock(lk): log("이미 도는 중 — 끝냄"); return 0
    try:
        if cmd == "설치": install(); return 0
        if cmd == "자체검사": return selftest()
        if cmd in ("첫장", "돌기") and len(argv) >= 2: return batch(argv[1], cmd == "첫장")
        log("모르는 명령:", argv); return 1
    except Exception:
        log("오류:", traceback.format_exc()[-800:]); return 1
    finally:
        unlock(lk)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
