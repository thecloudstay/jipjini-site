# -*- coding: utf-8 -*-
r"""빠른 그리기 시험 — 완성 단계(832×1216·28걸음, 장당 평균 46.6초)를 걸음 줄이기 학습 파일로 줄여도 되는지 고정 주문으로 잰다.
(2026-12-01 대표 「가장 적합한 것 바로 적용」, 기술 감독)

미술팀 요청 처리기 「실행」으로 창 없이 돈다. 상비요청\ 에 넣으면 본 줄이 빌 때만 옮겨져 돈다(standby_feed.py).
  {"작업": "실행", "파일": "빠른그리기시험", "인자": ["1차"]}   ← 기준(28걸음) · H8C(하이퍼 8걸음 안내 유지) · L8(라이트닝 8걸음)
  {"작업": "실행", "파일": "빠른그리기시험", "인자": ["덧칠"]}  ← 덧칠 5장(세기 0.35·0.5, 선잡기 1장): 기준 · H8C · L8
  {"작업": "실행", "파일": "빠른그리기시험", "인자": ["2차"]}   ← 4걸음(H4·L4) — 안내 세기가 낮아 빼는 말이 약해지는지
  python 빠른그리기시험.py 받기 | 상태 | 끄기 | 자체검사

하는 일
  ① 받기: 권리 확인(허가대장, 2026-12-01 총감독 통과)을 마친 SDXL 파일만 그림 프로그램 loras 폴더로. FLUX·SD3 파일은 이름부터 막음.
     받은 날짜·크기·해시는 D:\art_train\학습\공개모델_허가.txt, 이용 조건 사본은 D:\art_train\학습\허가사본\<저장소>_LICENSE_<날짜>.md
  ② 주문: D:\art_train\주문\빠른그리기시험.json 5건(새댁 정면·새신랑·세트 둘(색 밑그림 0.35·0.5)·두 인물). 세트는 가장 새 세트 칠주문에서 고름.
  ③ 그리기: painter.workflow 로 본 작업과 똑같이 조립(자세 뼈대·참고 어댑터·얼굴 고침·깊이·윤곽·색 밑그림) → 후보는 painter.apply_fast 만 더함.
     같은 씨앗·같은 지시어. 첫 장(새댁 정면)을 모든 변형으로 먼저 그려 빈 그림이 아닌지 본 뒤 나머지를 그림(작업방식 표준 2절).
     「빼는말시험」 주문은 빼는 말을 비운 판을 한 장 더 그려 두 그림 차이(빼는 말 효과)를 잰다.
  ④ 재기(대표 컴퓨터 파이썬): 장당 실행초 · 세트 선따름(같은카메라검사와 같은 셈) · 기준 그림 선 겹침 · 색 이탈(색 밑그림·기준 대비 ΔE)
     · 채도 · 얼굴 수(face_yolov8m, 없으면 애니 얼굴 틀) · 손가락·등신(DWPose 뼈대 → scorer.pose_scores) · 깨짐 꼬리표(tagger)
  ⑤ 판정: 속도 0.6배 이하 · 선따름 기준 −0.05 이상 · 색 이탈 기준 +3 이하 · 채도 차 0.06 이하 · 얼굴 수 같음 · 손가락 기준 −0.15 이상
     · 새 깨짐 꼬리표 없음 · 빼는 말 효과 있음. 모두 통과한 후보만 채택(1차: H8C 우선, 미달이면 L8). 4걸음은 채택하지 않고 보고만.
  ⑥ 채택: D:\art_train\규격서\빠른판_채택.json 의 「단계」에 완성(또는 덧칠) = 후보 이름, 「되돌림기준」 = 기준판 실측값에서 정한 문턱.
     쓰기 전에 지시어.json·옛 채택 파일을 D:\art_train\보관\ 에 남김. 「끄기」는 채택 파일을 보관으로 옮겨 곧바로 느린판.
  ⑦ 결과: D:\art_train\결과\빠른그리기\ 그림\<변형>\ · <차수>_점검표.csv·.md · <차수>_비교.png · <차수>_빼는말.png · <차수>_판정.json
     1차가 끝나면 덧칠·2차를 상비요청\ 에 스스로 넣음.

비는 시간만: 그릴 때마다 본 줄(요청\)에 상비 아닌 요청이 있으면 멈추고 상비요청\ 맨 앞에 자기를 다시 넣음(그린 장은 건너뛰고 이어 그림).
  그림 프로그램 대기열에 남의 작업이 있으면 비기를 기다림(20분 넘으면 같은 방식으로 물러남).
기록: D:\art_train\기록\빠른그리기시험.txt · 잠금: D:\art_train\기록\빠른그리기시험.lock(띄운 프로세스가 죽었거나 6시간 지나면 죽은 잠금).
painter.py 의 본 규격(28걸음)은 채택 파일이 없으면 그대로다. 인증 키·비밀값은 다루지 않는다.
"""
import csv, glob, hashlib, json, os, re, shutil, sys, time, urllib.request

CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
ART = os.environ.get("JJ_ART", r"D:\art_train")

# ── 후보 파일(권리 확인: 총감독 2026-12-01 — Hyper-SD LICENSE.md 「For other SD-related models」 = CreativeML Open RAIL++-M, SDXL-Lightning openrail++) ──
FILES = {
    "H8C": ("ByteDance/Hyper-SD", "Hyper-SDXL-8steps-CFG-lora.safetensors"),
    "H4": ("ByteDance/Hyper-SD", "Hyper-SDXL-4steps-lora.safetensors"),
    "L8": ("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_lora.safetensors"),
    "L8N": ("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_lora.safetensors"),   # 같은 파일(L8) + 정규화 주의 안내
    "L8C": ("ByteDance/SDXL-Lightning", "sdxl_lightning_8step_lora.safetensors"),   # 같은 파일(L8) + 안내 1.5
    "L4": ("ByteDance/SDXL-Lightning", "sdxl_lightning_4step_lora.safetensors"),
}
LIC = {"ByteDance/Hyper-SD": "CreativeML Open RAIL++-M(LICENSE.md 「For other SD-related models」 조항 — SDXL 은 FLUX·SD3 가 아니라 이 조항으로 해석, 원문 확인함)",
       "ByteDance/SDXL-Lightning": "openrail++(모델 카드 표기)"}
OK_NAME = re.compile(r"^(Hyper-SDXL-[0-9]+steps?(-CFG)?-lora|sdxl_lightning_[0-9]step_lora)\.safetensors$")   # SDXL 만. FLUX·SD3·SD15 는 이름에서 막힘
ROUNDS = {"1차": ["기준", "H8C", "L8"], "2차": ["기준", "H4", "L4"], "덧칠": ["기준", "H8C", "L8", "L8N", "L8C"]}
PREFER = {"1차": ["H8C", "L8"], "덧칠": ["H8C", "L8N", "L8C", "L8"], "2차": []}   # 2차(4걸음)는 보고만
LOCK_STALE = 6 * 3600
WAIT_COMFY = 20 * 60
MAX_REQUEUE = 30
TH = {"속도배": 0.6, "선따름": 0.05, "색이탈": 3.0, "채도차": 0.06, "손가락": 0.15, "빼는말": 1.0}
IGNORE_TAGS = {"white background", "simple background"}


def P(art=None):
    a = art or ART
    out = os.path.join(a, "결과", "빠른그리기"); rec = os.path.join(a, "기록")
    return {"art": a, "out": out, "img": os.path.join(out, "그림"), "log": os.path.join(rec, "빠른그리기시험.txt"),
            "lock": os.path.join(rec, "빠른그리기시험.lock"), "req": os.path.join(a, "요청"), "sb": os.path.join(a, "상비요청"),
            "orders": os.path.join(a, "주문", "빠른그리기시험.json"), "adopt": os.path.join(a, "규격서", "빠른판_채택.json"),
            "rules": os.path.join(a, "규격서", "지시어.json"), "keep": os.path.join(a, "보관"), "state": os.path.join(out, "상태.json"),
            "ledger": os.path.join(a, "학습", "공개모델_허가.txt"), "licdir": os.path.join(a, "학습", "허가사본")}


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def log(Pp, msg):
    print(msg, flush=True)
    try:
        os.makedirs(os.path.dirname(Pp["log"]), exist_ok=True)
        with open(Pp["log"], "a", encoding="utf-8") as f: f.write(_now() + " " + msg + "\n")
    except Exception: pass


def _jload(p, d=None):
    try: return json.load(open(p, encoding="utf-8-sig"))
    except Exception: return d


def _jdump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"; json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)


# ── 잠금 ──────────────────────────────────────────────────────────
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
        except Exception: return True
    try: os.kill(pid, 0); return True
    except Exception: return False


def lock(Pp):
    os.makedirs(os.path.dirname(Pp["lock"]), exist_ok=True)
    for _ in range(2):
        try:
            fd = os.open(Pp["lock"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, json.dumps({"pid": os.getpid(), "때": _now()}).encode()); os.close(fd); return True
        except FileExistsError:
            j = _jload(Pp["lock"], {}) or {}
            try: age = time.time() - os.path.getmtime(Pp["lock"])
            except OSError: age = 0
            if _alive(j.get("pid")) and age < LOCK_STALE: return False
            try: os.remove(Pp["lock"])
            except OSError: return False
    return False


def unlock(Pp):
    try:
        if (_jload(Pp["lock"], {}) or {}).get("pid") == os.getpid(): os.remove(Pp["lock"])
    except Exception: pass


# ── 비는 시간 ─────────────────────────────────────────────────────
def main_busy(Pp):
    r"""본 줄(요청\)에 상비가 아닌 요청이 있나 → 그 이름들."""
    try: names = [f for f in os.listdir(Pp["req"]) if f.endswith(".json") and f not in ("진행중.json", "감시중.json")]
    except FileNotFoundError: return []
    return [f for f in names if not f.startswith("상비_")]


def comfy_busy():
    import comfy
    try:
        q = comfy._req("/queue", timeout=10)
        return len(q.get("queue_running") or []) + len(q.get("queue_pending") or [])
    except Exception: return 0


class Yield(Exception):
    """본 작업 우선 — 물러남."""


def requeue(Pp, rnd, why):
    st = _jload(Pp["state"], {}) or {}
    n = int((st.get("되돌림") or {}).get(rnd, 0)) + 1
    st.setdefault("되돌림", {})[rnd] = n; _jdump(Pp["state"], st)
    if n > MAX_REQUEUE: log(Pp, f"{rnd}: 물러남 {n}번 — 더 다시 넣지 않음({why})"); return False
    os.makedirs(Pp["sb"], exist_ok=True)
    _jdump(os.path.join(Pp["sb"], f"0_빠른그리기시험_{rnd}.json"), {"작업": "실행", "파일": "빠른그리기시험", "인자": [rnd]})
    log(Pp, f"{rnd}: 본 작업 우선 — 물러나고 상비 줄 맨 앞에 다시 넣음({why}, {n}번째)"); return True


def wait_free(Pp, rnd):
    busy = main_busy(Pp)
    if busy: raise Yield("본 줄 요청 " + ", ".join(busy[:3]))
    t = time.time()
    while comfy_busy():
        if time.time() - t > WAIT_COMFY: raise Yield("그림 프로그램 대기열이 20분 넘게 참")
        time.sleep(15)
        if main_busy(Pp): raise Yield("본 줄 요청")


# ── 받기 ──────────────────────────────────────────────────────────
def fetch(Pp, keys, loras_dir=None, opener=None):
    """→ {후보: 파일 이름}. 이미 있으면 건너뜀. 권리 확인된 SDXL 이름만."""
    import comfy
    d = loras_dir or os.path.join(comfy.COMFY, "models", "loras"); os.makedirs(d, exist_ok=True)
    op = opener or (lambda url: urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jj-art/1.0"}), timeout=300))
    got = {}
    for k in keys:
        if k == "기준": continue
        repo, fn = FILES[k]
        if not OK_NAME.match(fn): raise RuntimeError("권리 확인 밖의 파일 이름: " + fn)
        dst = os.path.join(d, fn)
        if os.path.exists(dst) and os.path.getsize(dst) > 10_000_000: got[k] = fn; continue
        url = f"https://huggingface.co/{repo}/resolve/main/{fn}"; tmp = dst + ".part"
        log(Pp, f"받는 중 {k} {fn}")
        h = hashlib.sha256()
        with op(url) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b); h.update(b)
        with open(tmp, "rb") as f:
            n = int.from_bytes(f.read(8), "little"); head = f.read(1)
        if not (0 < n < 50_000_000 and head == b"{"):
            os.remove(tmp); raise RuntimeError("받은 파일이 학습 파일 형식이 아님: " + fn)
        os.replace(tmp, dst); got[k] = fn
        os.makedirs(os.path.dirname(Pp["ledger"]), exist_ok=True)
        with open(Pp["ledger"], "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M')}\t빠른판:{k}\t{fn}\t{LIC[repo]}\t{url}\t{os.path.getsize(dst)}\tsha256={h.hexdigest()}\n")
        save_license(Pp, repo, op)
    return got


def save_license(Pp, repo, op):
    os.makedirs(Pp["licdir"], exist_ok=True)
    dst = os.path.join(Pp["licdir"], f"{repo.replace('/', '_')}_LICENSE_{time.strftime('%Y%m%d')}.md")
    if os.path.exists(dst): return dst
    for fn in ("LICENSE.md", "LICENSE", "README.md"):   # 라이트닝은 따로 LICENSE 파일이 없으면 모델 카드(라이선스 표기 머리)를 남김
        try:
            with op(f"https://huggingface.co/{repo}/resolve/main/{fn}") as r: body = r.read()
            open(dst, "wb").write(f"<!-- 원문 {repo}/{fn} · 받은 때 {_now()} -->\n".encode() + body)
            log(Pp, f"이용 조건 사본 {dst}"); return dst
        except Exception: continue
    log(Pp, f"이용 조건 사본을 못 받음 {repo} — 총감독 확인 필요"); return None


# ── 주문 ──────────────────────────────────────────────────────────
def set_order(Pp, strength):
    r"""가장 새 세트 칠주문(주문\*_세트*.json)에서 색 밑그림 세기가 맞고 밑그림 파일이 있는 첫 주문."""
    import painter
    fs = sorted(glob.glob(os.path.join(Pp["art"], "주문", "*_세트*.json")), key=os.path.getmtime, reverse=True)
    for f in fs:
        d = _jload(f, {}) or {}
        for o in (d.get("주문") if isinstance(d, dict) else d) or []:
            c = o.get("색밑그림") or {}
            if isinstance(c, dict) and abs(float(c.get("세기") or 0) - strength) < 1e-6 and os.path.exists(painter.art_path(c.get("그림"))):
                return dict(o, _출처=os.path.basename(f))
    return None


def orders(Pp):
    d = _jload(Pp["orders"], {}) or {}
    out = []
    for o in d.get("주문") or []:
        if o.get("세트자리"):
            s = set_order(Pp, float(o["세트자리"].get("세기", 0.35)))
            o = dict(s, id=o["id"], 빼는말시험=o.get("빼는말시험", False)) if s else dict(o["대체"], _출처="대체(s01L 배경 시험판)")
        out.append(o)
    return out, d.get("덧칠") or []


def variant(R, k):
    return None if k == "기준" else (R.get("빠른판") or {}).get("후보", {}).get(k)


# ── 그리기 ────────────────────────────────────────────────────────
def prep(o, R):
    """painter.paint 와 같은 앞손질 → (주문, 학습 파일)."""
    import painter, comfy
    o = painter.auto_pose(dict(o))
    if o.get("종류") == "배경" or (not o.get("인물") and o.get("깊이")): o = painter.bg_prep(o)
    v = o.get("학습파일"); fk = [it if isinstance(it, str) else it[0] for it in v] if isinstance(v, list) else []
    o = dict(o, _표정학습=[k[3:] for k in fk if k.startswith("공개:") and k[3:] in painter.FACE_KEYS])
    use = painter.lora_list(o, painter.lora_name(), R)
    fn = {painter.OPEN[k][1] for k in painter.FACE_KEYS}
    o = dict(o, _얼굴학습=[x for x in use if x[0] in fn] if comfy.has_node("FaceDetailer") else [])
    if o["_얼굴학습"]: use = [x for x in use if x[0] not in fn]
    return o, use


def build(o, use, R, k, neg_off=False):
    import painter
    wf, pos, neg = painter.workflow(o, "완성", R, use)
    v = variant(R, k)
    if v: painter.apply_fast(wf, v)
    if neg_off:
        for n in ("3", "44"):
            if n in wf: wf[n]["inputs"]["text"] = ""
    wf["7"]["inputs"]["filename_prefix"] = f"jjfast/{k}_{o['id']}"
    return wf, pos, ("" if neg_off else neg)


def run_wf(wf):
    import comfy
    t = time.time(); res = comfy.run(wf)
    imgs = [x for n in res.values() for x in (n.get("images") or [])]
    if not imgs: raise RuntimeError("결과 그림 없음")
    return comfy.out_path(imgs[0]), round(time.time() - t, 1), dict(comfy.LAST)


def draw(Pp, rnd, o, use, R, k, neg_off=False):
    dst = os.path.join(Pp["img"], k, o["id"] + ("_빼는말없음" if neg_off else "") + ".png")
    if os.path.exists(dst) and os.path.exists(dst[:-4] + ".json"): return dst, _jload(dst[:-4] + ".json", {})
    wait_free(Pp, rnd)
    wf, pos, neg = build(o, use, R, k, neg_off)
    src, wall, tm = run_wf(wf)
    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.move(src, dst)
    rec = {"변형": k, "주문": o["id"], "빼는말없음": neg_off, "걸린초": wall, "실행초": tm.get("실행초"), "줄기다림초": tm.get("줄기다림초"),
           "걸음": wf["5"]["inputs"]["steps"], "안내": wf["5"]["inputs"]["cfg"], "표본기": wf["5"]["inputs"]["sampler_name"], "일정": wf["5"]["inputs"]["scheduler"],
           "씨앗": wf["5"]["inputs"]["seed"], "잡음제거": wf["5"]["inputs"]["denoise"], "지시어": pos, "빼는말": neg, "학습파일": use,
           "빠른판파일": (wf.get("90") or {}).get("inputs", {}).get("lora_name"), "얼굴고침": "42" in wf, "자세뼈대": o.get("자세") if "13" in wf else None,
           "참고어댑터": sum(1 for n in wf.values() if n["class_type"] == "IPAdapterAdvanced"), "세트출처": o.get("_출처"), "때": _now()}
    _jdump(dst[:-4] + ".json", rec)
    log(Pp, f"  {k} {o['id']}{' 빼는말없음' if neg_off else ''} 실행 {rec['실행초']}초(전체 {wall}초) 걸음 {rec['걸음']}")
    return dst, rec


# ── 재기 ──────────────────────────────────────────────────────────
_YOLO = {}
def faces(path):
    try:
        if "m" not in _YOLO:
            pt = os.environ.get("JJ_FACE_PT", r"C:\comfy\ComfyUI_windows_portable\ComfyUI\models\ultralytics\bbox\face_yolov8m.pt")
            from ultralytics import YOLO
            _YOLO["m"] = YOLO(pt) if os.path.exists(pt) else None
        if _YOLO["m"] is not None:
            return int(len(_YOLO["m"].predict(path, device="cpu", conf=0.35, verbose=False)[0].boxes)), "yolo"
    except Exception: _YOLO["m"] = None
    import painter
    return painter.faces_of(path), "애니얼굴틀"


def pose(path):
    import comfy, scorer, sorter
    pj = path[:-4] + "_pose.json"
    if not os.path.exists(pj) and comfy.has_node("DWPreprocessor"):
        try: sorter._run_one(comfy, sorter._pose_wf, path, path[:-4] + "_pose.png", pj)
        except Exception as e: return None, None, "뼈대 실패 " + str(e)[:80]
    return scorer.pose_scores(pj)


def tags_of(path):
    try:
        import tagger
        tg, rate = tagger.tags(path)
        return set(tg), rate
    except Exception as e:
        return None, "꼬리표 실패 " + str(e)[:60]


def absdiff(a, b):
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a).convert("RGB")).astype(float); B = np.asarray(Image.open(b).convert("RGB").resize(Image.open(a).size)).astype(float)
    return round(float(np.abs(A - B).mean()), 2)


def measure(o, path, base, neg_free=None, heavy=True):
    import painter, scorer
    m = {}
    e = o.get("윤곽"); e = e.get("그림") if isinstance(e, dict) else e
    if e and os.path.exists(painter.art_path(e)): m["세트선따름"] = round(painter.line_follow(painter.cond_edges(painter.art_path(e)), path), 3)
    c = o.get("색밑그림"); c = c.get("그림") if isinstance(c, dict) else c
    if c and os.path.exists(painter.art_path(c)): m["밑그림색이탈"] = round(painter.grid_de(path, painter.art_path(c)), 2)
    if base and base != path:
        m["기준선겹침"] = round(painter.line_follow(painter.edges_of(base), path), 3)
        m["기준색이탈"] = round(painter.grid_de(path, base), 2)
    m["채도"] = round(painter.sat_of(path), 3)
    if o.get("인물"): m["얼굴수"], m["얼굴재기"] = faces(path)
    if heavy and o.get("인물"):
        hs, fs, why = pose(path); m["등신"], m["손가락"], m["뼈대"] = hs, fs, why
    if heavy:
        tg, rate = tags_of(path)
        if tg is not None:
            m["깨짐꼬리표"] = sorted(scorer.BAD_TAGS & tg)
            negw = {w.strip().lower() for w in (o.get("빼는말_통째") or _rules().get("빼는말", "")).split(",") if w.strip()}
            m["빼는말꼬리표"] = sorted((negw & tg) - IGNORE_TAGS); m["등급"] = rate
    if neg_free and os.path.exists(neg_free): m["빼는말효과"] = absdiff(path, neg_free)
    return m


_R = {}
def _rules():
    if "r" not in _R:
        import painter
        _R["r"] = painter.rules()
    return _R["r"]


# ── 판정 ──────────────────────────────────────────────────────────
def mean(xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return round(sum(xs) / len(xs), 2) if xs else None


def judge(rows, k, base="기준"):
    """rows: [{"주문", "변형", "실행초", ...잰 값}] → (통과, 까닭 목록, 요약)."""
    B = {r["주문"]: r for r in rows if r["변형"] == base}
    C = {r["주문"]: r for r in rows if r["변형"] == k}
    why = []
    # 2026-12-02 감독: 첫 장은 학습 파일 올리는 시간이 섞이므로(실제 작업에선 한 번만) 속도 계산에서 뺀다. 장수가 3장 이하면 그대로.
    def _warm(D):
        v = [r for r in D.values()]
        return [r.get("실행초") for r in v[1:]] if len(v) > 3 else [r.get("실행초") for r in v]
    tb, tc = mean(_warm(B)), mean(_warm(C))
    if not (tb and tc): return False, ["실행초를 못 잼"], {}
    if tc > tb * TH["속도배"]: why.append(f"속도: 장당 {tc}초 — 기준 {tb}초의 {tc / tb:.2f}배(0.6배 넘음)")
    for oid, c in C.items():
        b = B.get(oid) or {}
        if c.get("세트선따름") is not None and b.get("세트선따름") is not None and c["세트선따름"] < b["세트선따름"] - TH["선따름"]:
            why.append(f"{oid} 세트 선따름 {c['세트선따름']} < 기준 {b['세트선따름']} −{TH['선따름']}")
        if c.get("밑그림색이탈") is not None and b.get("밑그림색이탈") is not None and c["밑그림색이탈"] > b["밑그림색이탈"] + TH["색이탈"]:
            why.append(f"{oid} 색 밑그림 대비 색 이탈 {c['밑그림색이탈']} > 기준 {b['밑그림색이탈']} +{TH['색이탈']}")
        if c.get("입력채도") is not None and c.get("채도") is not None:   # 덧칠: 입력 그림 채도와 비교(기준 28걸음 덧칠이 선잡기에서 채도를 올리는 오차를 기준으로 삼지 않음)
            if abs(c["채도"] - c["입력채도"]) > TH["채도차"]:
                why.append(f"{oid} 채도 {c['채도']} (입력 {c['입력채도']}, 차 {abs(c['채도'] - c['입력채도']):.2f})")
        elif c.get("채도") is not None and b.get("채도") is not None and abs(c["채도"] - b["채도"]) > TH["채도차"]:
            why.append(f"{oid} 채도 {c['채도']} (기준 {b['채도']}, 차 {abs(c['채도'] - b['채도']):.2f})")
        if c.get("얼굴수") is not None and b.get("얼굴수") is not None and c["얼굴수"] != b["얼굴수"]:
            why.append(f"{oid} 얼굴 {c['얼굴수']}개(기준 {b['얼굴수']}개)")
        if c.get("손가락") is not None and b.get("손가락") is not None and c["손가락"] < b["손가락"] - TH["손가락"]:
            why.append(f"{oid} 손가락 점수 {c['손가락']:.2f} < 기준 {b['손가락']:.2f} −{TH['손가락']}")
        new_bad = sorted(set(c.get("깨짐꼬리표") or []) - set(b.get("깨짐꼬리표") or []))
        if new_bad: why.append(f"{oid} 새 깨짐 꼬리표 {new_bad}")
        new_neg = sorted(set(c.get("빼는말꼬리표") or []) - set(b.get("빼는말꼬리표") or []))
        if new_neg: why.append(f"{oid} 빼는 말에 적은 것이 나옴 {new_neg}")
        if "빼는말효과" in c and c["빼는말효과"] < TH["빼는말"]:
            why.append(f"{oid} 빼는 말 효과 {c['빼는말효과']}(기준 {b.get('빼는말효과')}) — 빼는 말이 안 먹음")
    summ = {"장당실행초_기준": tb, "장당실행초": tc, "빠르기배": round(tb / tc, 2), "걸린초_기준": mean([r.get("걸린초") for r in B.values()]),
            "걸린초": mean([r.get("걸린초") for r in C.values()])}
    return not why, why, summ


def thresholds(rows, de_floor=18.0):
    """채택 때 장마다 되돌림 검사 문턱 — 기준판·통과한 후보 실측에서 여유를 둠.
    본 작업 그림은 시험 5장보다 훨씬 다양하므로 「깨진 장」만 잡게 넉넉히(규격서 기본값보다 빡빡하게는 안 함)."""
    sf = [r["세트선따름"] for r in rows if r.get("세트선따름") is not None]
    de = [r["밑그림색이탈"] for r in rows if r.get("밑그림색이탈") is not None]
    sat = [r["채도"] for r in rows if r.get("채도") is not None]
    t = {}
    if sf: t["선따름_최소"] = round(max(0.3, min(0.55, min(sf) - 0.08)), 3)
    if de: t["색이탈_최대"] = round(max(de_floor, max(de) + 6), 1)
    if sat: t["채도_최대"] = round(min(0.7, max(0.5, max(sat) + 0.1)), 3)
    return t


def adopt(Pp, stage, k, rows, why_file):
    os.makedirs(Pp["keep"], exist_ok=True); stamp = time.strftime("%Y%m%d_%H%M")
    for src, nm in ((Pp["rules"], f"지시어_{stamp}_빠른판채택전.json"), (Pp["adopt"], f"빠른판_채택_{stamp}_이전.json")):
        if os.path.exists(src): shutil.copyfile(src, os.path.join(Pp["keep"], nm))
    A = _jload(Pp["adopt"], {}) or {}
    A.setdefault("단계", {})[stage] = k
    key = "되돌림기준" if stage == "완성" else "덧칠되돌림기준"
    t = thresholds(rows, 12.0 if stage == "덧칠" else 18.0)
    if stage == "덧칠":   # 덧칠 문턱은 이름을 따로(입력 그림 대비). 채도 문턱은 그리기 쪽 값을 덮지 않음
        t = {"덧칠_" + kk: vv for kk, vv in t.items() if kk != "채도_최대"}
    A.setdefault("되돌림기준", {}).update(t)
    A.setdefault("기록", []).append({"때": _now(), "단계": stage, "후보": k, "근거": why_file, key: t})
    _jdump(Pp["adopt"], A)
    log(Pp, f"채택: {stage} = {k} → {Pp['adopt']} (되돌림 문턱 {t})")


def stop_fast(Pp):
    if not os.path.exists(Pp["adopt"]): print("채택 파일 없음 — 이미 느린판"); return 0
    os.makedirs(Pp["keep"], exist_ok=True)
    dst = os.path.join(Pp["keep"], f"빠른판_채택_{time.strftime('%Y%m%d_%H%M')}_끔.json"); shutil.move(Pp["adopt"], dst)
    log(Pp, f"빠른판 끔 — 채택 파일을 {dst} 로 옮김(다음 장부터 28걸음)"); return 0


# ── 보고 ──────────────────────────────────────────────────────────
def _font(n):
    from PIL import ImageFont
    for f in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()


def sheet(cells, cols, rows_, out, labels, cw=300):
    """cells[(행, 열)] = 그림 경로. 위 줄은 열 이름, 왼쪽은 행 이름."""
    from PIL import Image, ImageDraw
    hs = {}
    for (r, c), p in cells.items():
        if p and os.path.exists(p):
            im = Image.open(p); hs[r] = max(hs.get(r, 0), int(cw * im.height / im.width))
    top, left = 56, 170
    H = top + sum(hs.get(r, cw) + 8 for r in rows_); W = left + len(cols) * (cw + 8)
    S = Image.new("RGB", (W, H), (255, 255, 255)); D = ImageDraw.Draw(S); f = _font(17)
    for j, c in enumerate(cols): D.text((left + j * (cw + 8) + 4, 6), labels.get(c, c), fill=(28, 31, 27), font=f)
    y = top
    for r in rows_:
        D.text((6, y + 6), r, fill=(28, 31, 27), font=_font(14))
        for j, c in enumerate(cols):
            p = cells.get((r, c))
            if p and os.path.exists(p):
                im = Image.open(p).convert("RGB"); im = im.resize((cw, int(cw * im.height / im.width))); S.paste(im, (left + j * (cw + 8), y))
        y += hs.get(r, cw) + 8
    os.makedirs(os.path.dirname(out), exist_ok=True); S.save(out); return out


COLS = ["주문", "변형", "걸음", "안내", "실행초", "걸린초", "세트선따름", "밑그림색이탈", "기준선겹침", "기준색이탈", "채도", "얼굴수", "손가락", "등신",
        "깨짐꼬리표", "빼는말꼬리표", "빼는말효과"]


def report(Pp, rnd, rows, verdicts, extra=""):
    os.makedirs(Pp["out"], exist_ok=True)
    with open(os.path.join(Pp["out"], f"{rnd}_점검표.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(COLS); [w.writerow([("" if r.get(c) is None else r.get(c)) for c in COLS]) for r in rows]
    L = [f"# 빠른 그리기 시험 {rnd} ({_now()})", "", extra, "",
         "| 변형 | 걸음 | 장당 실행초 | 빠르기 | 판정 | 까닭 |", "|---|---|---|---|---|---|"]
    for k, (ok, why, s) in verdicts.items():
        st = next((r.get("걸음") for r in rows if r["변형"] == k), "")
        L.append(f"| {k} | {st} | {s.get('장당실행초', '')} (기준 {s.get('장당실행초_기준', '')}) | {s.get('빠르기배', '')}배 | {'통과' if ok else '미달'} | {' / '.join(why[:6]) or '-'} |")
    L += ["", "| 주문 | 변형 | 실행초 | 세트 선따름 | 밑그림 색 이탈 | 기준 선 겹침 | 채도 | 얼굴 | 손가락 | 빼는 말 효과 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| " + " | ".join(str(r.get(c, "") if r.get(c) is not None else "") for c in
                                   ("주문", "변형", "실행초", "세트선따름", "밑그림색이탈", "기준선겹침", "채도", "얼굴수", "손가락", "빼는말효과")) + " |")
    open(os.path.join(Pp["out"], f"{rnd}_점검표.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


# ── 차수 실행 ─────────────────────────────────────────────────────
def run_draw(Pp, rnd):
    import comfy
    R = _rules(); keys = ROUNDS[rnd]
    if not (R.get("빠른판") or {}).get("후보"): log(Pp, "규격서 지시어.json 에 「빠른판」이 없음(판 12 이상 필요) — 멈춤"); return 2
    if not comfy.start(): log(Pp, "그림 프로그램이 켜지지 않음"); return 2
    fetch(Pp, keys)
    os_, _ = orders(Pp)
    if len(os_) != 5: log(Pp, f"주문 {len(os_)}건 — 5건이어야 함({Pp['orders']})"); return 2
    for o in os_:
        if o.get("_출처"): log(Pp, f"  {o['id']}: {o['_출처']}")
    prepped = [(o,) + prep(o, R) for o in os_]
    # 첫 장 먼저: 새댁 정면을 모든 변형으로 → 빈 그림·오류면 멈춤
    first = prepped[0]
    for k in keys:
        p, _r = draw(Pp, rnd, first[1], first[2], R, k)
        from PIL import Image
        import numpy as np
        if float(np.asarray(Image.open(p).convert("L")).std()) < 4: log(Pp, f"첫 장 {k} 이 빈 그림 — 멈춤(설정 확인)"); return 2
    log(Pp, "첫 장 통과 — 나머지를 변형별로 그림")
    for k in keys:
        for _o, o, use in prepped:
            draw(Pp, rnd, o, use, R, k)
            if o.get("빼는말시험"): draw(Pp, rnd, o, use, R, k, neg_off=True)
    comfy.free()
    rows = []
    for k in keys:
        for _o, o, use in prepped:
            p = os.path.join(Pp["img"], k, o["id"] + ".png"); rec = _jload(p[:-4] + ".json", {}) or {}
            m = measure(o, p, os.path.join(Pp["img"], "기준", o["id"] + ".png"), p[:-4] + "_빼는말없음.png" if o.get("빼는말시험") else None)
            rows.append(dict({kk: rec.get(kk) for kk in ("실행초", "걸린초", "걸음", "안내")}, 주문=o["id"], 변형=k, **m))
    verdicts = {k: judge(rows, k) for k in keys if k != "기준"}
    labels = {"기준": f"기준 28걸음 {mean([r['실행초'] for r in rows if r['변형'] == '기준'])}초"}
    for k in verdicts: labels[k] = f"{k} {next(r['걸음'] for r in rows if r['변형'] == k)}걸음 {verdicts[k][2].get('장당실행초')}초 {'통과' if verdicts[k][0] else '미달'}"
    sheet({(o["id"], k): os.path.join(Pp["img"], k, o["id"] + ".png") for _o, o, _u in prepped for k in keys}, keys, [o["id"] for _o, o, _u in prepped],
          os.path.join(Pp["out"], f"{rnd}_비교.png"), labels)
    negc = [x for k in keys for x in (k, k + " 빼는말없음")]
    sheet({(o["id"], x): os.path.join(Pp["img"], x.split()[0], o["id"] + ("_빼는말없음" if "없음" in x else "") + ".png")
           for _o, o, _u in prepped if o.get("빼는말시험") for x in negc}, negc, [o["id"] for _o, o, _u in prepped if o.get("빼는말시험")],
          os.path.join(Pp["out"], f"{rnd}_빼는말.png"), {}, cw=220)
    report(Pp, rnd, rows, verdicts, "같은 씨앗·같은 지시어. 재는 값은 마무리(색 보정·하늘) 전의 날 그림. 빼는 말 효과 = 빼는 말을 비운 판과의 평균 화소 차(0~255).")
    pick = next((k for k in PREFER[rnd] if verdicts.get(k, (False,))[0]), None)
    res = {"차수": rnd, "때": _now(), "판정": {k: {"통과": v[0], "까닭": v[1], **v[2]} for k, v in verdicts.items()}, "채택": pick,
           "비교그림": os.path.join(Pp["out"], f"{rnd}_비교.png"), "점검표": os.path.join(Pp["out"], f"{rnd}_점검표.md")}
    jf = os.path.join(Pp["out"], f"{rnd}_판정.json"); _jdump(jf, res)
    if pick: adopt(Pp, "완성", pick, [r for r in rows if r["변형"] in ("기준", pick)], jf)
    else: log(Pp, f"{rnd}: 채택 없음 — " + "; ".join(f"{k}: {' / '.join(v[1][:3])}" for k, v in verdicts.items()))
    if rnd == "1차":
        for nx in ("덧칠", "2차"):
            if not os.path.exists(os.path.join(Pp["out"], f"{nx}_판정.json")):
                _jdump(os.path.join(Pp["sb"], f"1_빠른그리기시험_{nx}.json"), {"작업": "실행", "파일": "빠른그리기시험", "인자": [nx]})
        log(Pp, "덧칠·2차 시험을 상비 줄에 넣음")
    log(Pp, f"{rnd} 끝 — 판정 {jf}")
    return 0


def old_retouch_secs(Pp):
    xs = []
    for p in glob.glob(os.path.join(Pp["art"], "결과", "*_평가용", "완성", "*.json")):
        j = _jload(p, {}) or {}
        if not isinstance(j, dict): continue   # 2026-12-02 고침: 완성 폴더의 json 이 목록 모양인 것(소품 장부 등)이 있어 .get 에서 죽던 것(덧칠 판정다시 실패 13:45)
        if j.get("방식") == "덧칠" and isinstance(j.get("걸린초"), (int, float)): xs.append(j["걸린초"])
    return (mean(xs), len(xs)) if xs else (None, 0)


def run_retouch(Pp, rnd="덧칠"):
    import comfy, qwen_edit
    R = _rules(); keys = ROUNDS[rnd]
    if not comfy.start(): log(Pp, "그림 프로그램이 켜지지 않음"); return 2
    fetch(Pp, keys)
    _o, jobs = orders(Pp)
    S = (R.get("단계") or {}).get("완성") or {"steps": 28, "cfg": 5.0}
    lora = qwen_edit.rt_loras({}, R); pos0, neg0 = qwen_edit.rt_prompts({}, R)
    cells, rows = {}, []
    for k in keys:
        for j in jobs:
            src = os.path.join(Pp["img"], "기준", j["입력"] + ".png")
            if not os.path.exists(src): log(Pp, f"덧칠 입력 없음 {src} — 1차를 먼저"); return 2
            pos, neg = pos0, neg0
            if j.get("장면"): pos, neg = qwen_edit.rt_scene(pos, neg, 0)
            elif int(j.get("인물수", 1)) > 1:
                cut = lambda t, drop: ", ".join(x.strip() for x in t.split(",") if x.strip() and x.strip().lower() not in drop)
                pos, neg = cut(pos, qwen_edit.RT_TWO_POS_DROP), cut(neg, qwen_edit.RT_TWO_NEG_DROP)
            for neg_off in ((False, True) if j.get("빼는말시험") else (False,)):
                dst = os.path.join(Pp["out"], "덧칠", k, j["이름"] + ("_빼는말없음" if neg_off else "") + ".png")
                if not (os.path.exists(dst) and os.path.exists(dst[:-4] + ".json")):
                    wait_free(Pp, rnd)
                    wf, p2 = qwen_edit.wf_retouch(comfy.to_input(src), pos, "" if neg_off else neg, lora, float(j["세기"]), qwen_edit.RT_SEED, S, R, j.get("선잡기"), fast=variant(R, k))
                    out, wall, tm = run_wf(wf)
                    os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.move(out, dst)
                    _jdump(dst[:-4] + ".json", {"방식": "덧칠", "변형": k, "입력": src, "세기": j["세기"], "선잡기": j.get("선잡기"), "걸린초": wall, "실행초": tm.get("실행초"),
                                                "걸음": wf["5"]["inputs"]["steps"], "안내": wf["5"]["inputs"]["cfg"], "표본기": wf["5"]["inputs"]["sampler_name"],
                                                "빼는말없음": neg_off, "지시어": p2, "때": _now()})
                    log(Pp, f"  덧칠 {k} {j['이름']}{' 빼는말없음' if neg_off else ''} 실행 {tm.get('실행초')}초")
            dst = os.path.join(Pp["out"], "덧칠", k, j["이름"] + ".png"); rec = _jload(dst[:-4] + ".json", {}) or {}
            import painter
            m = {"입력선따름": round(painter.line_follow(painter.edges_of(src), dst), 3), "입력색이탈": round(painter.grid_de(dst, src), 2),
                 "채도": round(painter.sat_of(dst), 3), "입력채도": round(painter.sat_of(src), 3)}
            if j.get("인물수", 1) and not j.get("장면"): m["얼굴수"], _ = faces(dst)
            nf = dst[:-4] + "_빼는말없음.png"
            if os.path.exists(nf): m["빼는말효과"] = absdiff(dst, nf)
            rows.append(dict(주문=j["이름"], 변형=k, 실행초=rec.get("실행초"), 걸린초=rec.get("걸린초"), 걸음=rec.get("걸음"), 안내=rec.get("안내"), **m))
            cells[(j["이름"], k)] = dst
    comfy.free()
    verdicts = {}
    for k in keys:
        if k == "기준": continue
        ok, w0, s = judge([dict(r, 세트선따름=r.get("입력선따름"), 밑그림색이탈=r.get("입력색이탈")) for r in rows], k)
        verdicts[k] = (ok, w0, s)
    old, n_old = old_retouch_secs(Pp)
    labels = {"기준": "기준 28걸음"} | {k: f"{k} {v[2].get('장당실행초')}초 {'통과' if v[0] else '미달'}" for k, v in verdicts.items()}
    sheet(cells, keys, [j["이름"] for j in jobs], os.path.join(Pp["out"], "덧칠_비교.png"), labels)
    report(Pp, rnd, rows, verdicts, f"덧칠 5장(세기 0.35·0.5, 선잡기 1장). 입력 = 1차 기준판 그림. 옛 덧칠 기록의 장당 걸린초: {old}초({n_old}장, 없으면 이번 기준 실행이 기준).")
    pick = next((k for k in PREFER[rnd] if verdicts.get(k, (False,))[0]), None)
    jf = os.path.join(Pp["out"], "덧칠_판정.json")
    _jdump(jf, {"차수": rnd, "때": _now(), "옛덧칠장당초": old, "옛덧칠장수": n_old, "판정": {k: {"통과": v[0], "까닭": v[1], **v[2]} for k, v in verdicts.items()},
                "채택": pick, "비교그림": os.path.join(Pp["out"], "덧칠_비교.png")})
    if pick: adopt(Pp, "덧칠", pick, [dict(r, 세트선따름=r.get("입력선따름"), 밑그림색이탈=r.get("입력색이탈")) for r in rows if r["변형"] in ("기준", pick)], jf)
    else: log(Pp, "덧칠: 채택 없음 — " + "; ".join(f"{k}: {' / '.join(v[1][:3])}" for k, v in verdicts.items()))
    log(Pp, f"덧칠 끝 — 판정 {jf}")
    return 0


def status(Pp):
    print(json.dumps({"채택": _jload(Pp["adopt"]), "판정": {r: (_jload(os.path.join(Pp["out"], f"{r}_판정.json"), {}) or {}).get("판정") for r in ROUNDS},
                      "잠금": os.path.exists(Pp["lock"])}, ensure_ascii=False, indent=1)); return 0


def main(a):
    Pp = P()
    cmd = a[0] if a else "1차"
    if cmd == "자체검사": return 0 if self_test() else 1
    if cmd == "상태": return status(Pp)
    if cmd == "끄기": return stop_fast(Pp)
    if not lock(Pp): log(Pp, f"{cmd}: 다른 실행이 도는 중(잠금) — 이번은 건너뜀"); return 3
    try:
        log(Pp, f"=== {cmd} 시작")
        if cmd == "받기": fetch(Pp, list(FILES)); return 0
        if cmd in ("1차", "2차"): return run_draw(Pp, cmd)
        if cmd == "덧칠": return run_retouch(Pp)
        print(__doc__); return 2
    except Yield as e:
        requeue(Pp, cmd, str(e)); return 3
    except Exception as e:
        import traceback
        log(Pp, f"{cmd} 실패 {type(e).__name__}: {str(e)[:300]}\n{traceback.format_exc()[-1500:]}"); return 1
    finally:
        unlock(Pp)


# ── 자체 검사(그림 프로그램·대표 컴퓨터 없이) ─────────────────────
def self_test():
    import tempfile, io
    import numpy as np
    from PIL import Image
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    d = tempfile.mkdtemp(prefix="빠른_"); Pp = P(d)
    # 이름 문: SDXL 만
    must(all(OK_NAME.match(fn) for _r, fn in FILES.values()) and not OK_NAME.match("Hyper-FLUX.1-dev-8steps-lora.safetensors")
         and not OK_NAME.match("Hyper-SD3-8steps-CFG-lora.safetensors") and not OK_NAME.match("Hyper-SD15-8steps-CFG-lora.safetensors"), "받기 이름 문: SDXL 만, FLUX·SD3·SD15 막음")
    # 받기: 가짜 응답(학습 파일 머리) → loras 폴더·대장·이용 조건 사본
    head = json.dumps({"__metadata__": {}}).encode(); body = len(head).to_bytes(8, "little") + head + b"\0" * 64
    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    calls = []
    def op(url):
        calls.append(url)
        if url.endswith("LICENSE.md"): return Resp(b"CreativeML Open RAIL++-M ...")
        return Resp(body)
    ld = os.path.join(d, "loras")
    import comfy
    got = fetch(Pp, ["기준", "H8C"], loras_dir=ld, opener=op)
    led = open(Pp["ledger"], encoding="utf-8").read()
    must(got == {"H8C": "Hyper-SDXL-8steps-CFG-lora.safetensors"} and os.path.exists(os.path.join(ld, got["H8C"])) and "sha256=" in led and "RAIL++-M" in led
         and glob.glob(os.path.join(Pp["licdir"], "ByteDance_Hyper-SD_LICENSE_*.md")), "받기: 파일·대장(날짜·크기·해시·허가)·이용 조건 사본")
    bad = lambda url: Resp(b"<html>not found</html>" + b"\0" * 20)
    try: fetch(Pp, ["L8"], loras_dir=ld, opener=bad); must(False, "학습 파일이 아니면 막음")
    except RuntimeError: must(not os.path.exists(os.path.join(ld, FILES["L8"][1])), "학습 파일 형식이 아니면 버림")
    # 잠금
    must(lock(Pp) and not lock(Pp), "잠금: 두 번째는 못 잡음")
    unlock(Pp); must(not os.path.exists(Pp["lock"]), "풀기")
    open(Pp["lock"], "w").write(json.dumps({"pid": 999999999})); must(lock(Pp), "죽은 잠금은 치우고 잡음"); unlock(Pp)
    # 비는 시간
    os.makedirs(Pp["req"]); open(os.path.join(Pp["req"], "상비_x.json"), "w").write("{}"); open(os.path.join(Pp["req"], "진행중.json"), "w").write("{}")
    must(main_busy(Pp) == [], "상비 요청·진행중 표시만 있으면 빈 줄")
    open(os.path.join(Pp["req"], "s02L.json"), "w").write("{}")
    h0 = comfy._req; comfy._req = lambda *a, **k: {"queue_running": [], "queue_pending": []}
    try:
        try: wait_free(Pp, "1차"); must(False, "본 요청이 있으면 물러남")
        except Yield as e: must("s02L.json" in str(e), f"본 요청이 있으면 물러남({e})")
        must(requeue(Pp, "1차", "시험") and os.path.exists(os.path.join(Pp["sb"], "0_빠른그리기시험_1차.json")), "물러나면 상비 줄 맨 앞에 다시")
    finally: comfy._req = h0
    # 작업도 조립: 본 작업과 같게 + 후보만 덧붙임 · 빼는 말 비우기
    import painter
    hn, ti, a0 = comfy.has_node, comfy.to_input, painter.ART
    comfy.has_node = lambda c: c in ("SetUnionControlNetType", "FaceDetailer", "UltralyticsDetectorProvider")
    comfy.to_input = lambda p: "jj/" + os.path.basename(p)
    try:
        R = json.load(open(os.path.join(CODE, "..", "..", "art", "규격서_지시어.json"), encoding="utf-8"))
        o = {"id": "빠른-x", "인물": ["sae"], "자세": "없음", "씨앗": 70000, "단계": "완성"}
        wb, pb, nb = build(o, [], R, "기준"); wh, ph, nh = build(o, [], R, "H8C"); wn, _p, nn = build(o, [], R, "H8C", neg_off=True)
        must(pb == ph and nb == nh and wb["5"]["inputs"]["seed"] == wh["5"]["inputs"]["seed"] == 70000, "같은 지시어·빼는 말·씨앗")
        must(wb["5"]["inputs"]["steps"] == 28 and "90" not in wb and wh["5"]["inputs"]["steps"] == 8 and wh["5"]["inputs"]["cfg"] == 5.0
             and wh["90"]["inputs"]["lora_name"] == "Hyper-SDXL-8steps-CFG-lora.safetensors" and wh["42"]["inputs"]["model"] == ["90", 0], "기준 28걸음 · H8C 8걸음·안내 5·학습 파일이 얼굴 고침까지")
        wl, _a, _b = build(o, [], R, "L8")
        must(wl["5"]["inputs"]["cfg"] == 1.0 and wl["5"]["inputs"]["sampler_name"] == "euler", "L8 은 안내 1.0(그림 프로그램은 빼는 말 계산을 건너뜀)")
        wnag, _a2, _b2 = build(o, [], R, "L8N"); wc, _a3, _b3 = build(o, [], R, "L8C")
        must(wnag["91"]["class_type"] == "NAGuidance" and wnag["91"]["inputs"]["model"] == ["90", 0] and wnag["5"]["inputs"]["model"] == ["91", 0]
             and wnag["42"]["inputs"]["model"] == ["91", 0] and wnag["5"]["inputs"]["cfg"] == 1.0 and "91" not in wl, "L8N: 학습 파일 뒤에 NAG, 그리기·얼굴 고침이 NAG 뒤를 받음")
        must(wc["5"]["inputs"]["cfg"] == 1.5 and "91" not in wc and wc["90"]["inputs"]["lora_name"] == wl["90"]["inputs"]["lora_name"], "L8C: 안내 1.5, 같은 학습 파일")
        must(wn["3"]["inputs"]["text"] == "" and wn["44"]["inputs"]["text"] == "" and nn == "", "빼는말시험: 그리기·얼굴 고침 빼는 말 모두 비움")
        D = _jload(os.path.join(CODE, "..", "..", "art", "주문", "빠른그리기시험.json"), {})
        must(len(D["주문"]) == 5 and len(D["덧칠"]) == 5 and sum(1 for j in D["덧칠"] if j.get("선잡기")) == 1 and {j["세기"] for j in D["덧칠"]} == {0.35, 0.5}
             and sum(1 for x in D["주문"] if len(x.get("인물") or []) == 2) == 1 and sum(1 for x in D["주문"] if x.get("세트자리")) == 2, "고정 주문 5건(두 인물 1·세트 2) · 덧칠 5장(0.35·0.5·선잡기 1)")
    finally: comfy.has_node, comfy.to_input, painter.ART = hn, ti, a0
    # 판정
    base = [{"주문": "a", "변형": "기준", "실행초": 40.0, "세트선따름": 0.8, "밑그림색이탈": 10, "채도": 0.25, "얼굴수": 1, "손가락": 0.8, "깨짐꼬리표": [], "빼는말효과": 20},
            {"주문": "b", "변형": "기준", "실행초": 44.0, "채도": 0.3, "얼굴수": 2}]
    good = [{"주문": "a", "변형": "H8C", "실행초": 14.0, "세트선따름": 0.78, "밑그림색이탈": 11, "채도": 0.27, "얼굴수": 1, "손가락": 0.75, "깨짐꼬리표": [], "빼는말효과": 15},
            {"주문": "b", "변형": "H8C", "실행초": 13.0, "채도": 0.31, "얼굴수": 2}]
    bad_ = [{"주문": "a", "변형": "L8", "실행초": 12.0, "세트선따름": 0.6, "밑그림색이탈": 20, "채도": 0.45, "얼굴수": 2, "손가락": 0.4, "깨짐꼬리표": ["extra fingers"], "빼는말효과": 0.0},
            {"주문": "b", "변형": "L8", "실행초": 12.0, "채도": 0.3, "얼굴수": 2}]
    rows = base + good + bad_
    g1, w1, s1 = judge(rows, "H8C"); g2, w2, _s = judge(rows, "L8")
    must(g1 and s1["빠르기배"] == round(42 / 13.5, 2), f"좋은 후보 통과(빠르기 {s1['빠르기배']}배)")
    must(not g2 and len(w2) == 7 and any("빼는 말 효과" in x for x in w2), f"나쁜 후보는 항목마다 까닭: {w2}")
    slow = [dict(r, 실행초=35.0) for r in good]; g3, w3, _ = judge(base + slow, "H8C")
    must(not g3 and "속도" in w3[0], "빠르지 않으면 미달")
    # 채택·끄기
    os.makedirs(os.path.dirname(Pp["rules"])); open(Pp["rules"], "w").write("{}")
    adopt(Pp, "완성", "H8C", base + good, "판정.json"); A = _jload(Pp["adopt"])
    must(A["단계"] == {"완성": "H8C"} and A["되돌림기준"]["선따름_최소"] == 0.55 and A["되돌림기준"]["색이탈_최대"] == 18 and A["되돌림기준"]["채도_최대"] == 0.5
         and glob.glob(os.path.join(Pp["keep"], "지시어_*_빠른판채택전.json")), f"채택: 단계·되돌림 문턱(넉넉히: 규격서 기본보다 빡빡하지 않게)·옛 지시어 보관 {A['되돌림기준']}")
    must(painter.fast_conf(R, "완성", {}, adopt=A)["이름"] == "H8C" and painter.fast_conf(R, "덧칠", {}, adopt=A) is None, "채택 파일 → painter 완성만 켜짐(덧칠은 따로 통과해야)")
    adopt(Pp, "덧칠", "H8C", base + good, "덧칠_판정.json"); A = _jload(Pp["adopt"])
    must(A["단계"] == {"완성": "H8C", "덧칠": "H8C"} and "덧칠_선따름_최소" in A["되돌림기준"], "덧칠 채택은 따로 · 덧칠 문턱 이름")
    stop_fast(Pp); must(not os.path.exists(Pp["adopt"]) and glob.glob(os.path.join(Pp["keep"], "빠른판_채택_*_끔.json")), "끄기: 채택 파일을 보관으로 → 느린판")
    # 비교 그림
    for k, c in (("기준", (230, 120, 80)), ("H8C", (80, 160, 220))):
        os.makedirs(os.path.join(Pp["img"], k), exist_ok=True); Image.fromarray(np.full((120, 80, 3), c, np.uint8)).save(os.path.join(Pp["img"], k, "a.png"))
    sp = sheet({("a", k): os.path.join(Pp["img"], k, "a.png") for k in ("기준", "H8C")}, ["기준", "H8C"], ["a"], os.path.join(Pp["out"], "t.png"), {"기준": "기준 28걸음"}, cw=100)
    must(Image.open(sp).size == (170 + 2 * 108, 56 + 150 + 8), "비교 그림 크기(열·행)")
    m = measure({"인물": []}, os.path.join(Pp["img"], "H8C", "a.png"), os.path.join(Pp["img"], "기준", "a.png"), heavy=False)
    must(m["기준색이탈"] > 20 and 0 <= m["채도"] <= 1, f"재기: 기준 대비 색 이탈·채도 {m}")
    print("자체 검사", "통과" if ok else "실패")
    return ok


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
