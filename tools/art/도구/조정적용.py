# -*- coding: utf-8 -*-
r"""조정 적용 — 검수표(검수_<화>_컷별.json)에서 등급 「조정」인 컷의 확대 자르기 값(가로·세로 범위)을 그림에 자동으로 적용한다.
(2026-12-01 기술 감독. 근거: art/점검/검수_s01L_컷별.json — 조정 24컷)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "조정적용", "인자": ["첫장", "s01L"]}    ← 첫 컷 하나만 만들고 자체 검사(작업방식 표준 2절 「첫 장 먼저」)
  {"작업": "실행", "파일": "조정적용", "인자": ["돌기", "s01L"]}    ← 첫 컷 검사를 통과하면 나머지 전부
  {"작업": "실행", "파일": "조정적용", "인자": ["자체검사"]}         ← 임시 폴더의 가짜 그림으로 스스로 시험(대표 컴퓨터 폴더는 건드리지 않음)

읽는 것
  검수표 : D:\art_train\점검\검수_<화>_컷별.json (없으면 코드 폴더 기준 ..\..\art\점검\ 의 같은 이름)
  원본   : D:\art_train\결과\<판_출처_뜻[판]>\완성\<id>.png (없으면 <id>_*.png 가운데 보조 그림이 아닌 것 하나)
내놓는 것(원본은 읽기만 — 앞뒤 지문을 견줘 바뀌지 않았음을 확인)
  D:\art_train\결과\<화>_조정본\<id>.png        원본과 같은 크기(4:3 유지)
  D:\art_train\결과\<화>_조정본\<id>.json       자른 상자(화소·비율), 검수 범위와의 차이, 확대 방식, 확인 필요 까닭
  D:\art_train\결과\<화>_조정본\조정적용_요약.json · 조정본_모음.jpg(원본 위 자를 상자 | 조정본, 컷마다 한 줄)
  기록 D:\art_train\기록\조정적용.txt · 잠금 D:\art_train\기록\조정적용.lock(살아 있는 프로세스가 아니거나 2시간 지나면 죽은 잠금)

자르는 법
  1. 설명 글에서 괄호 안 글을 지운 뒤(괄호 안은 「노트북 화면 영역」 같은 덧칠 자리라 자르기 값이 아님) 첫 「가로 a~b」「세로 c~d」를 읽는다.
     한 축이라도 없으면 자르지 않고 「확인 필요」(예: 세로만 적힌 훑기 컷).
  2. 원본 비율(4:3)로 맞춘다. 검수 상자를 「안쪽으로 줄이기」와 「바깥으로 늘리기」 둘 다 재 보고,
     줄여서 잃는 폭이 상자 변의 3% 이하면 줄이기(뺀다고 적은 것이 다시 들어오지 않게), 아니면 늘리기.
     늘린 양이 화면 변의 4%를 넘으면 「확인 필요 — 검수 범위 밖이 들어옴」.
  3. 자른 폭이 원본의 60% 미만이면 작은 확대 모델(도구\작은확대.py 의 Real-ESRGAN 애니 6B, BSD 3조항)로 4배 키운 뒤 원본 크기로 줄인다.
     모델·모듈이 없으면 고운 늘림(란초스)으로 만들되 「확인 필요 — 화질」. 60% 이상이면 고운 늘림만.
  4. 「훑기」가 적힌 컷은 그림은 만들되 「훑기 범위 — 카메라 이동은 편집에서」로 표시.
자체 검사(컷마다): 결과 크기 = 원본 크기 · 비율 4:3(±0.5%) · 상자가 화면 안 · 검수 상자 덮음 ≥ 97%(줄이기면 ≥ 94%)
                  · 원본 지문 그대로 · 결과가 한 색으로 비지 않음(밝기 표준편차 ≥ 3). 하나라도 어긋나면 「걸림」, 첫 장이 걸리면 전체를 돌리지 않음.
"""
import glob, hashlib, json, os, re, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
SKIP = ("_원본", "_인물자리", "_pose", "_depth", "_깊이", "_윤곽", "_따름", "_배치", "_뼈대", "_마스크", "_층", "_확대", "_모음", "모음표", "비교표", "붙임")
SMALL = 0.60            # 자른 폭이 이보다 작으면 확대 모델
SHRINK_OK = 0.03        # 안쪽으로 줄여 잃는 폭(상자 변 대비) 허용
GROW_WARN = 0.04        # 바깥으로 늘린 양(화면 변 대비) 경고
LOCK_STALE = 2 * 3600


# ── 공통 ──────────────────────────────────────────────────────────
def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


class Log:
    def __init__(self, path):
        self.path = path; os.makedirs(os.path.dirname(path), exist_ok=True)

    def __call__(self, *a):
        s = f"[{_now()}] " + " ".join(str(x) for x in a)
        try:
            with open(self.path, "a", encoding="utf-8") as f: f.write(s + "\n")
        except Exception: pass
        try: print(s, flush=True)
        except Exception: pass


def _alive(pid):
    if not pid: return False
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    try: os.kill(int(pid), 0); return True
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


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


# ── 자르기 값 읽기 ───────────────────────────────────────────────
_NUM = r"([01](?:\.\d+)?)"
_RX = {ax: re.compile(ax + r"\s*" + _NUM + r"\s*~\s*" + _NUM) for ax in ("가로", "세로")}


def parse_crop(text):
    """설명 글 → {"가로": (a,b), "세로": (c,d), "훑기": bool} 또는 한 축이 빠지면 그 축 없음."""
    t = re.sub(r"\([^()]*\)", " ", text or "")
    out = {"훑기": "훑" in (text or "")}
    for ax, rx in _RX.items():
        m = rx.search(t)
        if m:
            a, b = float(m.group(1)), float(m.group(2))
            if 0 <= a < b <= 1: out[ax] = (a, b)
    return out


# ── 4:3 맞추기 ───────────────────────────────────────────────────
def _place(c, size, lim):
    """가운데 c, 길이 size 를 [0, lim] 안에 밀어 넣음."""
    a = c - size / 2
    a = min(max(0.0, a), lim - size)
    return a, a + size


def fit_box(box, W, H):
    """검수 상자(화소 x0,y0,x1,y1) → 원본 비율 상자와 판단 기록."""
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; R = W / H
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # 안쪽(긴 쪽을 줄임)
    if w / h > R: iw, ih = h * R, h
    else: iw, ih = w, w / R
    lose = max(1 - iw / w, 1 - ih / h)
    # 바깥(짧은 쪽을 늘림, 화면을 넘으면 화면까지)
    if w / h > R: ow, oh = w, w / R
    else: ow, oh = h * R, h
    if oh > H: oh, ow = H, H * R
    if ow > W: ow, oh = W, W / R
    if lose <= SHRINK_OK:
        bx = _place(cx, iw, W); by = _place(cy, ih, H); way = "안쪽"
    else:
        bx = _place(cx, ow, W); by = _place(cy, oh, H); way = "바깥"
    nb = (bx[0], by[0], bx[1], by[1])
    grow = {"왼": max(0, x0 - nb[0]) / W, "오른": max(0, nb[2] - x1) / W, "위": max(0, y0 - nb[1]) / H, "아래": max(0, nb[3] - y1) / H}
    ix = max(0, min(x1, nb[2]) - max(x0, nb[0])); iy = max(0, min(y1, nb[3]) - max(y0, nb[1]))
    cover = ix * iy / max(1e-9, w * h)
    return nb, {"방식": way, "줄여잃음": round(lose, 4), "늘림": {k: round(v, 4) for k, v in grow.items() if v > 0.0005},
                "검수상자_덮음": round(cover, 4)}


# ── 확대 ──────────────────────────────────────────────────────────
_UP = {"모델": None, "장치": None, "실패": None}


def _upscaler(log):
    if _UP["모델"] is not None or _UP["실패"]: return _UP["모델"]
    try:
        import 작은확대 as S
        if not os.path.exists(S.MODEL): raise FileNotFoundError("모델 없음: " + S.MODEL)
        import spandrel
        dev = S.device(); m = spandrel.ModelLoader().load_from_file(S.MODEL).model.eval().to(dev)
        _UP.update(모델=m, 장치=dev, 모듈=S); log("작은 확대 모델 불러옴 ·", dev)
    except Exception as e:
        _UP["실패"] = str(e)[:200]; log("작은 확대 모델 못 씀 →", _UP["실패"])
    return _UP["모델"]


def enlarge(crop, W, H, small, log):
    """자른 그림 → 원본 크기. 돌려줌 (그림, 방식, 확인필요 까닭 또는 None)."""
    from PIL import Image
    if not small: return crop.resize((W, H), Image.LANCZOS), "고운 늘림", None
    m = _upscaler(log)
    if m is None:
        return crop.resize((W, H), Image.LANCZOS), "고운 늘림(확대 모델 없음)", "화질 — 자른 폭이 60% 미만인데 확대 모델을 못 씀: " + str(_UP["실패"])
    import numpy as np
    big = Image.fromarray(_UP["모듈"].up4(m, np.asarray(crop.convert("RGB")), _UP["장치"]))
    return big.resize((W, H), Image.LANCZOS), "작은 확대 모델 4배 → 원본 크기", None


# ── 원본 찾기 ─────────────────────────────────────────────────────
def find_src(art, folder, cid):
    # 2026-12-01 고침: 검수표의 판 출처 뜻이 「s01L본편_화그림_평가용(첫 판)」처럼 끝에 괄호 풀이를 달고 있어 폴더를 못 찾았다(판 0 컷 전부 「원본 없음」).
    folder = re.sub(r"\s*\([^()]*\)\s*$", "", folder or "")
    d = os.path.join(art, "결과", folder, "완성")
    p = os.path.join(d, cid + ".png")
    if os.path.exists(p): return p, None
    cand = [q for q in sorted(glob.glob(os.path.join(d, cid + "_*.png"))) if not any(s in os.path.basename(q) for s in SKIP)]
    if len(cand) == 1: return cand[0], None
    if not cand: return None, "원본 없음: " + os.path.join(d, cid + ".png")
    return None, "후보 여러 장: " + ", ".join(os.path.basename(c) for c in cand[:5])


# ── 한 컷 ─────────────────────────────────────────────────────────
def do_cut(cid, cut, src_map, art, out_dir, log):
    from PIL import Image
    import numpy as np
    r = {"id": cid, "판": cut.get("판"), "조정글": cut.get("조정", ""), "확인필요": [], "걸림": []}
    c = parse_crop(cut.get("조정", ""))
    if c["훑기"]: r["확인필요"].append("훑기 범위 — 카메라 이동은 편집에서")
    if "가로" not in c or "세로" not in c:
        r["확인필요"].append("자르기 값 모자람(" + ("가로" if "가로" not in c else "세로") + " 없음) — 만들지 않음"); r["결과"] = None; return r
    folder = src_map.get(str(cut.get("판")))
    if not folder: r["걸림"].append("판 출처 모름: " + str(cut.get("판"))); r["결과"] = None; return r
    src, why = find_src(art, folder, cid)
    if not src: r["걸림"].append(why); r["결과"] = None; return r
    h0 = _sha(src)
    im = Image.open(src); im.load(); im = im.convert("RGB"); W, H = im.size
    (a, b), (cc, d) = c["가로"], c["세로"]
    box = (a * W, cc * H, b * W, d * H)
    nb, info = fit_box(box, W, H)
    ib = tuple(int(round(v)) for v in nb)
    cw = (ib[2] - ib[0]) / W
    small = cw < SMALL
    out, how, warn = enlarge(im.crop(ib), W, H, small, log)
    if warn: r["확인필요"].append(warn)
    if info["방식"] == "바깥" and any(v > GROW_WARN for v in info["늘림"].values()):
        r["확인필요"].append("검수 범위 밖이 들어옴(" + ", ".join(f"{k} {v:.0%}" for k, v in info["늘림"].items()) + ") — 뺀다고 적은 것이 보이는지 확인")
    os.makedirs(out_dir, exist_ok=True)
    op = os.path.join(out_dir, cid + ".png"); out.save(op)
    # 자체 검사
    ow, oh = Image.open(op).size
    if (ow, oh) != (W, H): r["걸림"].append(f"크기 다름 {ow}×{oh}")
    if abs((ib[2] - ib[0]) / max(1, ib[3] - ib[1]) - W / H) > 0.005 * W / H: r["걸림"].append("비율 4:3 아님")
    if ib[0] < 0 or ib[1] < 0 or ib[2] > W or ib[3] > H: r["걸림"].append("상자가 화면 밖")
    need = 0.94 if info["방식"] == "안쪽" else 0.97
    if info["검수상자_덮음"] < need: r["걸림"].append(f"검수 상자 덮음 {info['검수상자_덮음']:.0%} < {need:.0%}")
    if _sha(src) != h0: r["걸림"].append("원본이 바뀜")
    if float(np.asarray(out.convert("L"), dtype=np.float32).std()) < 3: r["걸림"].append("결과가 한 색")
    r.update(원본=src, 결과=op, 원본크기=[W, H], 검수상자=[round(v, 1) for v in box], 자른상자=list(ib),
             자른폭비율=round(cw, 3), 배율=round(1 / cw, 2), 확대=how, **info)
    json.dump(r, open(op[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return r


def contact(rows, out_dir):
    """원본(자를 상자 빨간 줄) | 조정본 — 컷마다 한 줄, 한 장."""
    from PIL import Image, ImageDraw
    ok = [r for r in rows if r.get("결과")]
    if not ok: return None
    tw, th, lab = 384, 288, 22
    sheet = Image.new("RGB", (tw * 2 + 12, (th + lab) * len(ok)), (255, 255, 255)); dr = ImageDraw.Draw(sheet)
    for i, r in enumerate(ok):
        y = i * (th + lab)
        a = Image.open(r["원본"]).convert("RGB"); W, H = a.size; s = tw / W
        a = a.resize((tw, th)); da = ImageDraw.Draw(a)
        x0, y0, x1, y1 = r["자른상자"]; da.rectangle([x0 * s, y0 * s, x1 * s, y1 * s], outline=(200, 30, 30), width=2)
        bx = r["검수상자"]; da.rectangle([bx[0] * s, bx[1] * s, bx[2] * s, bx[3] * s], outline=(30, 90, 200), width=1)
        sheet.paste(a, (0, y + lab)); sheet.paste(Image.open(r["결과"]).convert("RGB").resize((tw, th)), (tw + 12, y + lab))
        tag = "확인 필요" if r["확인필요"] else ("걸림" if r["걸림"] else "")
        dr.text((4, y + 4), f"{r['id']}  {r['방식']}  배율 {r['배율']}  {r['확대']}  {tag}", fill=(28, 31, 27))
    p = os.path.join(out_dir, "조정본_모음.jpg"); sheet.save(p, quality=88); return p


# ── 실행 ──────────────────────────────────────────────────────────
def review_path(art, ep):
    for p in (os.path.join(art, "점검", f"검수_{ep}_컷별.json"),
              os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "art", "점검", f"검수_{ep}_컷별.json")):
        if os.path.exists(p): return p
    return None


def run(mode, ep, art=ART, out_dir=None, log=None):
    log = log or Log(os.path.join(art, "기록", "조정적용.txt"))
    lk = os.path.join(art, "기록", "조정적용.lock")
    if not lock(lk): log("이미 도는 중 — 끝냄:", lk); return 0
    try:
        rp = review_path(art, ep)
        if not rp: log("검수표 없음:", os.path.join(art, "점검", f"검수_{ep}_컷별.json")); return 2
        J = json.load(open(rp, encoding="utf-8-sig"))
        cuts = [(k, v) for k, v in (J.get("컷") or {}).items() if v.get("등급") == "조정"]
        out_dir = out_dir or os.path.join(art, "결과", f"{ep}_조정본")
        log(f"시작 {mode} · {ep} · 조정 {len(cuts)}컷 · 검수표 {rp} · 출력 {out_dir}")
        rows = []
        for i, (cid, cut) in enumerate(cuts):
            try: r = do_cut(cid, cut, J.get("판_출처_뜻") or {}, art, out_dir, log)
            except Exception as e:
                r = {"id": cid, "걸림": ["오류: " + str(e)[:160]], "확인필요": [], "결과": None}; log(traceback.format_exc()[-600:])
            rows.append(r)
            log(f"  {cid}: " + (f"{r.get('방식')} 배율 {r.get('배율')} {r.get('확대')}" if r.get("결과") else "만들지 않음")
                + (" · 걸림 " + "; ".join(r["걸림"]) if r["걸림"] else "") + (" · 확인 " + "; ".join(r["확인필요"]) if r["확인필요"] else ""))
            first = next((x for x in rows if x.get("결과") or x["걸림"]), None)
            if first is r and r["걸림"] and r.get("결과") is not None:
                log("첫 장 자체 검사 걸림 — 나머지를 돌리지 않음"); break
            if mode == "첫장" and r.get("결과"): break
        sm = {"때": _now(), "화": ep, "방식": mode, "검수표": rp, "출력": out_dir,
              "만듦": sum(1 for r in rows if r.get("결과")), "걸림": [r["id"] for r in rows if r["걸림"]],
              "확인필요": {r["id"]: r["확인필요"] for r in rows if r["확인필요"]},
              "확대모델": sum(1 for r in rows if "모델 4배" in str(r.get("확대"))), "컷": rows}
        sm["모음표"] = contact(rows, out_dir)
        os.makedirs(out_dir, exist_ok=True)
        json.dump(sm, open(os.path.join(out_dir, "조정적용_요약.json" if mode != "첫장" else "조정적용_첫장.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        log(f"끝 · 만듦 {sm['만듦']} · 걸림 {len(sm['걸림'])} · 확인 필요 {len(sm['확인필요'])} · 확대 모델 {sm['확대모델']}")
        return 1 if sm["걸림"] else 0
    finally:
        unlock(lk)


def selftest():
    """가짜 그림·가짜 검수표로 전 과정을 시험."""
    import tempfile
    import numpy as np
    from PIL import Image
    ok = True

    def chk(c, s):
        nonlocal ok
        print(("  통과 " if c else "  실패 ") + s, flush=True); ok = ok and bool(c)
    # 1) 읽기
    p = parse_crop("화면 영역(가로 0.16~0.82, 세로 0.08~0.67) 전체를 덮음. 가로 0.05~0.90, 세로 0~0.85.")
    chk(p.get("가로") == (0.05, 0.90) and p.get("세로") == (0.0, 0.85), "괄호 안 자리는 건너뛰고 자르기 값 읽음")
    p = parse_crop("세로 0~0.60 범위에서만 오른쪽으로 훑음(가로 폭 0.80).")
    chk("가로" not in p and p["훑기"], "한 축만 있으면 축 없음 · 훑기 표시")
    # 2) 맞추기
    for bx in [(0.15, 0.03, 0.85, 0.73), (0, 0.20, 0.74, 0.94), (0.30, 0.05, 1.0, 0.75), (0.0, 0.10, 0.56, 0.66), (0.22, 0.10, 0.90, 0.61), (0, 0, 0.97, 0.97)]:
        b = (bx[0] * 1152, bx[1] * 864, bx[2] * 1152, bx[3] * 864); nb, inf = fit_box(b, 1152, 864)
        rr = (nb[2] - nb[0]) / (nb[3] - nb[1])
        chk(abs(rr - 4 / 3) < 0.003 and nb[0] >= -1e-6 and nb[2] <= 1152 + 1e-6 and nb[3] <= 864 + 1e-6, f"4:3·화면 안 {bx} → {inf['방식']} 덮음 {inf['검수상자_덮음']}")
    # 3) 전 과정(확대 모델은 일부러 없앰)
    with tempfile.TemporaryDirectory() as t:
        art = os.path.join(t, "art"); d = os.path.join(art, "결과", "가짜_평가용", "완성"); os.makedirs(d)
        rng = np.random.default_rng(1)
        for cid in ("k01a", "k08a", "k13a"):
            Image.fromarray(rng.integers(0, 255, (864, 1152, 3), dtype=np.uint8)).save(os.path.join(d, cid + ".png"))
        Image.new("RGB", (1152, 864)).save(os.path.join(d, "k01a_깊이.png"))
        J = {"판_출처_뜻": {"3": "가짜_평가용", "0": "가짜_평가용(첫 판)"}, "컷": {
            "k01a": {"판": "3", "등급": "조정", "조정": "가로 0.15~0.85, 세로 0.03~0.73 으로 확대."},
            "k08a": {"판": "0", "등급": "조정", "조정": "가로 0~0.56, 세로 0.10~0.66 으로 잘라(1.8배)."},
            "k13a": {"판": "3", "등급": "조정", "조정": "세로 0~0.60 범위에서만 오른쪽으로 훑음(가로 폭 0.80)."},
            "k99": {"판": "3", "등급": "통과", "조정": ""},
            "k98": {"판": "3", "등급": "조정", "조정": "가로 0.1~0.9, 세로 0.1~0.9"}}}
        os.makedirs(os.path.join(art, "점검")); json.dump(J, open(os.path.join(art, "점검", "검수_가짜_컷별.json"), "w", encoding="utf-8"), ensure_ascii=False)
        h = _sha(os.path.join(d, "k01a.png"))
        os.environ["JJ_ART"] = art
        _UP.update(모델=None, 실패="시험 — 모델 없앰")
        code = run("돌기", "가짜", art=art)
        out = os.path.join(art, "결과", "가짜_조정본")
        s = json.load(open(os.path.join(out, "조정적용_요약.json"), encoding="utf-8"))
        R = {r["id"]: r for r in s["컷"]}
        chk(Image.open(os.path.join(out, "k01a.png")).size == (1152, 864), "결과 크기 = 원본 크기")
        chk(_sha(os.path.join(d, "k01a.png")) == h, "원본 그대로")
        chk(R["k01a"]["자른폭비율"] >= 0.6 and not any("화질" in x for x in R["k01a"]["확인필요"]), "넓게 자른 컷은 고운 늘림·확인 없음")
        chk(R["k08a"].get("결과") and R["k08a"]["원본"].endswith(os.path.join("가짜_평가용", "완성", "k08a.png")), "판 출처 뜻 끝의 괄호 풀이 「(첫 판)」을 떼고 폴더를 찾음")
        chk(R["k08a"]["자른폭비율"] < 0.6 and any("화질" in x for x in R["k08a"]["확인필요"]), "좁게 자른 컷은 확대 모델 없으면 「확인 필요 — 화질」")
        chk(R["k13a"]["결과"] is None and R["k13a"]["확인필요"], "세로만 적힌 훑기 컷은 만들지 않고 확인 필요")
        chk("k99" not in R, "통과 컷은 건드리지 않음")
        chk("k98" in s["걸림"] and "원본 없음" in R["k98"]["걸림"][0], "원본 없는 컷은 걸림으로 적음")
        chk(os.path.exists(os.path.join(out, "조정본_모음.jpg")), "모음표 만듦")
        chk(code == 1, "걸림이 있으면 끝 번호 1")
        chk(not os.path.exists(os.path.join(art, "기록", "조정적용.lock")), "잠금 풀림")
        # 잠금이 있으면 두 번 돌지 않음
        lk = os.path.join(art, "기록", "조정적용.lock"); open(lk, "w").write(json.dumps({"pid": os.getpid()}))
        chk(run("돌기", "가짜", art=art) == 0 and os.path.exists(lk), "살아 있는 잠금이 있으면 바로 끝냄")
        os.remove(lk)
        # 첫장 방식
        import shutil; shutil.rmtree(out)
        run("첫장", "가짜", art=art)
        chk(sorted(f for f in os.listdir(out) if f.endswith(".png")) == ["k01a.png"], "첫장 방식은 한 컷만")
    print("자체 검사", "통과" if ok else "실패", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    mode = a[0] if a else "첫장"
    if mode == "자체검사": sys.exit(selftest())
    if mode not in ("첫장", "돌기"): print("쓰는 법: 조정적용.py 첫장|돌기|자체검사 [화=s01L]"); sys.exit(2)
    sys.exit(run(mode, a[1] if len(a) > 1 else "s01L"))
