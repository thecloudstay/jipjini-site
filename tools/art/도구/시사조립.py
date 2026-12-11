# -*- coding: utf-8 -*-
r"""1화 시사용 영상 조립 — 새 그림을 그리지 않고, 있는 그림만 골라 시간표대로 이어 붙인다.
(2026-12-01 촬영·편집. 근거: art/편집/s01L_편집목록.json, art/점검/검수_s01L_컷별.json, art/효과음/s01L.md)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "시사조립", "인자": ["자체검사"]}        ← 가짜 그림 임시 폴더로 짧게 시험 조립(대표 폴더는 건드리지 않음)
  {"작업": "실행", "파일": "시사조립", "인자": ["점검", "s01L"]}     ← 그림 고르기만 하고 컷 목록 JSON 만 냄(영상 없음)
  {"작업": "실행", "파일": "시사조립", "인자": ["첫장", "s01L"]}     ← 앞 12초만 조립해 시험(작업방식 표준 「첫 장 먼저」)
  {"작업": "실행", "파일": "시사조립", "인자": ["돌기", "s01L"]}     ← 자체검사 → 첫 장 → 통과하면 288초 전체
  {"작업": "실행", "파일": "시사조립", "인자": ["돌기", "s01L", "--칸단위", "1"]}  ← 칸단위를 전체 컷에 강제(1·2·3). 없으면 컷마다 자동
  {"작업": "실행", "파일": "시사조립", "인자": ["조각", "03"], "줄": "계산"}       ← 한 조각(장면 03 = 03-1~03-8)만 무음 시험 영상(2026-12-01 추가)
  {"작업": "실행", "파일": "시사조립", "인자": ["조각", "03-1", "03-5"]}           ← 컷 범위(컷표 차례, 양 끝 포함) · ["조각", "03", "04"] 는 장면 03~04
     컷그리기요청 판정이 끝나면 그 묶음에서 합격한 층이 있는 장면마다 이 요청을 스스로 넣는다(사람이 넣지 않음).

조각 조립(2026-12-01 추가)
  고르는 컷: 마지막 오프닝 컷 뒤(본편)만 — 갈고리(01-x)·오프닝(02-x)은 조각에 넣지 않음(공정우선순위.cut_order 와 같은 경계).
  그림: 컷그리기 합격장부(기록\컷그리기\합격장부.json)의 새 층이 있으면 그것을 먼저 씀(구분 「새층」) — 아래 「새 층 고르기」.
        없으면 시사 전체와 같은 고르기(통과 > 조정 > 그 밖 > 정지대체).
  캐시: 컷마다 결과\s01L_조각\_컷캐시\<컷>_<지문>.mp4 — 지문 = 컷표 칸·쓴 그림(경로·크기·수정 시각)·칸단위·자막·압축 방식·판 번호.
        그림이 안 바뀐 컷은 다시 만들지 않고 붙이기만 함. 같은 컷의 옛 지문 파일은 지움.
  첫 컷 먼저: 첫 컷 조각을 만들어 크기·초당칸·길이를 재고, 걸리면 나머지를 만들지 않음.
  내놓는 것: 결과\s01L_조각\s01L_조각<이름>.mp4(1440x1080 · 24칸 · 효과음 파일이 있으면 얹고 없으면 무음) · s01L_조각<이름>_컷목록.json
             기록\알림대기\조각조립_<이름>.json(아침 8시 이후 보낼 짧은 글) · 실행 기록은 기록\시사조립.txt
  잠금: 기록\시사조립_조각.lock(띄운 프로세스가 죽었거나 2시간 넘으면 죽은 잠금). 잠겨 있으면 같은 요청을 다시 넣고 물러남.
새 층 고르기(컷그리기 결과를 쓰는 길)
  배경 층 + 배우 층 둘 다 있음 → 둘을 겹친 그림(결과\s01L_조각\_층합성\<그림>.png, 원본이 바뀌면 다시 겹침)
  배우 층만 → 같은 컷의 뼈대 배경 지도 셀(입체\컷그리기\…\<컷id>_배경_셀.png, 인형 자리를 메운 것) 위에 겹침 — 옛 그림은 인물이 이미 있어 겹치면 둘이 됨
  배경 층만 → 배경 층만(구분 「새층(배경만)」, 인물 없음 — 왼쪽 위 표시로 드러냄)
  새 층 컷은 이미 컷 카메라로 찍힌 판이라 컷표의 「네모」(옛 그림 자르기)를 쓰지 않음.

칸단위(옛 90년대 TV 애니식 「같은 그림 몇 칸 유지」) — 영상은 늘 24칸·같은 길이·같은 소리, 만드는 칸 수만 줄인다
  근거: 옛 TV 애니는 초당 새 그림이 평균 8장(3칸 단위), 눈에 띄게 움직이는 곳만 2칸, 충격·번쩍임은 1칸(총감독 결정 2026-12-01).
  컷마다 자동으로 정하는 기준(위에서부터 먼저 걸리는 것):
    1칸 : 편집목록 효과가 흔들림·번쩍·집중선·도장·LightWash90·QBlink90 인 컷 / 카메라 「단계」 이동 /
          카메라 이동 속도 0.08(그림 폭 대비·초) 이상 / 들어옴·나감(암전·바랜색·닦기) 칸 구간(그 구간만 1칸, 나머지는 컷 단위)
          편집목록이 없으면 갈래 「개그터짐」 컷(흔들림·번쩍이 몰린 갈래 — 편집목록 기준 개그터짐 7컷 중 6컷이 큰 효과)을 1칸으로 본다
    2칸 : 카메라가 움직이는 컷(밀기·훑기, 보통 속도) / 작은 효과(눈물·땀·유리 반짝·화면 글) 컷 / 갈래 「감정」·「반응」(표정 변화)
    3칸 : 그 밖의 정지·일반 컷
  읽는 필드: 컷표 갈래·카메라(종류·path·s0·s1·kind)·들어옴·나감, 편집목록 컷별 효과[].부품 (D:\art_train\시사\s01L_편집목록.json 또는 저장소 art\편집\)
  내놓는 이름: 자동 s01L_시사용_3단.mp4 · 강제 N → s01L_시사용_강제N단.mp4 (기존 s01L_시사용.mp4 는 덮어쓰지 않음)
  기록: 「칸단위 … · 단위별 컷 수 · 만든 칸 N / 영상 칸 6915 · 걸린 초」. 컷목록 JSON 에 컷마다 칸단위와 까닭.
  만든 칸 = 화면을 새로 합성한 칸 수(같은 그림·같은 자막이 이어지는 칸은 이미 앞에서 만든 것을 다시 씀).

읽는 것
  시간표 : D:\art_train\시사\s01L_시사_컷표.json (없으면 저장소 art\편집\ 의 같은 이름) — 컷 시각·길이·틀·카메라·자막·효과음 17건
  검수표 : D:\art_train\점검\검수_s01L_컷별.json (있으면 컷표 안의 사본보다 우선)
  그림   : D:\art_train\결과\<판 폴더>\완성\<컷번호>.png , 조정본은 D:\art_train\결과\s01L_조정본\<컷번호>.png
  소리   : D:\art_train\소리\효과음90\<이름>.wav (없으면 D:\art_train\시사\효과음\ 의 같은 이름)
그림 고르기: 컷마다 통과 > 조정 > 그 밖(미검수 최신판 > 미검수 구판 > 다시 그리기 > 교체 예정) 순으로 가장 나은 기존 그림.
  파일이 하나도 없는 컷은 같은 장면(없으면 앞뒤 가까운 컷)의 그림을 천천히 확대하는 정지 화면(구분 「정지대체」).
  그림 없는 글자 카드 컷(다음 화 카드)은 구분 「글자카드」.
내놓는 것
  D:\art_train\결과\s01L_시사용\s01L_시사용[꼬리].mp4   (꼬리 = _3단 / _강제N단 / 칸단위 1 은 없음. 1440x1080, 24칸, 성우 대사 + 배경음(편집목록 음악) + 한글 자막 + 효과음 17건)
  D:\art_train\결과\s01L_시사용\s01L_시사용_컷목록.json (컷, 쓴 그림 경로, 구분, 비고 + 요약 개수)
  D:\art_train\기록\시사조립.txt
"""
import json, os, re, subprocess, sys, tempfile, time, wave, shutil, traceback
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
W, H, FPS = 1440, 1080, 24
RANK = {"통과": 0, "조정": 1, "미검수최신": 2, "미검수구판": 3, "다시 그리기": 4, "교체 예정": 5}
FIRST_SEC = 12.0
FAST_SPEED = 0.08          # 카메라 이동 속도 기준(그림 폭 대비 · 초)
BIG_FX = {"흔들림", "번쩍", "집중선", "도장", "LightWash90", "QBlink90"}
SMALL_FX = {"Tears90", "Sweat90", "GlassGlint90", "화면글", "Freeze90"}
FORCE = None               # --칸단위 로 강제한 값(없으면 컷마다 자동)


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


class Log:
    def __init__(self): self.path = None
    def __call__(self, *a):
        s = f"[{_now()}] " + " ".join(str(x) for x in a)
        if self.path and (os.name == "nt" or not re.match(r"^[A-Za-z]:", self.path)):   # 12-11: 윈도 경로를 리눅스에서 쓰면 이상한 파일이 생겨 저장소에 섞임(사이트 공개 9일 멈춤) → 윈도 밖에서는 안 씀
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "a", encoding="utf-8") as f: f.write(s + "\n")
            except Exception: pass
        try: print(s, flush=True)
        except Exception: pass


log = Log()


def set_art(p):
    global ART
    ART = p; log.path = os.path.join(ART, "기록", "시사조립.txt")


set_art(ART)


def P(*a): return os.path.join(ART, *a)


# ── 재료 찾기 ────────────────────────────────────────────────────
def load_table():
    for p in (P("시사", "s01L_시사_컷표.json"), os.path.join(HERE, "..", "..", "art", "편집", "s01L_시사_컷표.json"),
              os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_시사_컷표.json"), os.path.join(HERE, "s01L_시사_컷표.json")):
        if os.path.exists(p):
            t = json.load(open(p, encoding="utf-8")); t["_경로"] = p
            for kp in (P("점검", "검수_s01L_컷별.json"),):
                if os.path.exists(kp):
                    try:
                        ks = json.load(open(kp, encoding="utf-8")); mp = ks.get("판_출처_뜻", {})
                        for gid, v in ks["컷"].items():
                            t["검수"][gid] = {"판": mp.get(v["판"], v["판"]), "등급": v["등급"]}
                        t["_검수표"] = kp
                    except Exception as e: log("검수표 읽기 실패(컷표 안 사본 사용)", e)
            return t
    raise SystemExit("컷표 없음: D:\\art_train\\시사\\s01L_시사_컷표.json 을 먼저 옮길 것")


def load_edit():
    """편집목록(컷별 효과 부품). 없으면 None."""
    for p in (P("시사", "s01L_편집목록.json"), os.path.join(HERE, "..", "..", "art", "편집", "s01L_편집목록.json"),
              os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_편집목록.json"), os.path.join(HERE, "s01L_편집목록.json")):
        if os.path.exists(p):
            try:
                e = json.load(open(p, encoding="utf-8"))
                return {c["컷"]: [x.get("부품") for x in (c.get("효과") or [])] for c in e["컷"]}
            except Exception as ex: log("편집목록 읽기 실패(갈래로 대신)", ex)
    return None


def cam_speed(cam):
    k = cam.get("종류", "고정")
    if k == "밀기": return abs(cam.get("s1", 1.0) - cam.get("s0", 1.0)) / 1.0
    if k == "훑기":
        # 고침 2026-12-02: 속도는 「그림 폭 대비 실제 이동량」. 훑기 창은 그림의 1/배율 크기라 경로 1.0 이어도 실제로는 (1 − 1/배율)만 움직임(view 와 같은 기본 배율 1.06).
        # 예전엔 경로 길이를 그대로 써서 03-1(경로 1.0 · 9.38초 · 배율 1.06, 실제 0.057)이 「빠른 카메라 1칸」으로 잘못 나왔음 → 이제 2칸.
        p0, p1 = cam["path"]; s = float(cam.get("s", 1.06) or 1.06)
        return (abs(p1[0] - p0[0]) + abs(p1[1] - p0[1])) * max(0.0, 1.0 - 1.0 / max(s, 1e-6))
    return 0.0


def decide_unit(c, fx, force=None):
    """컷의 칸단위(1·2·3)와 까닭. fx = 편집목록 효과 부품 이름 목록(없으면 None)."""
    if force: return force, f"강제 {force}"
    cam = c.get("카메라") or {"종류": "고정"}; k = cam.get("종류", "고정")
    sp = cam_speed(cam) / max(0.5, c["길이초"])
    big = sorted(set(fx or []) & BIG_FX)
    if big: return 1, "큰 효과 " + "·".join(big)
    if fx is None and c.get("갈래") == "개그터짐": return 1, "갈래 개그터짐(편집목록 없음)"
    if k != "고정" and (cam.get("kind") == "단계" or sp >= FAST_SPEED): return 1, f"빠른 카메라 {cam.get('kind') or k} 속도 {sp:.3f}"
    if k != "고정": return 2, f"카메라 {k} 속도 {sp:.3f}"
    sm = sorted(set(fx or []) & SMALL_FX)
    if sm: return 2, "작은 효과 " + "·".join(sm)
    if c.get("갈래") in ("감정", "반응"): return 2, f"갈래 {c['갈래']}(표정)"
    return 3, "정지·일반"


def scan(gid, t):
    """이 그림 번호의 파일 후보 [(순위, 구분, 경로)] — 좋은 순."""
    res = os.path.join(ART, "결과"); cand = []
    if not os.path.isdir(res): return cand
    jd = t["검수"].get(gid, {}); jfold = jd.get("판"); jg = jd.get("등급")
    for fold in sorted(os.listdir(res)):
        full = os.path.join(res, fold)
        if not os.path.isdir(full) or not fold.startswith("s01L") or "시사용" in fold or "비교" in fold or "조각" in fold: continue
        hit = None
        for sub in ("완성", ""):
            q = os.path.join(full, sub, gid + ".png")
            if os.path.isfile(q): hit = q; break
        if not hit: continue
        if "조정본" in fold:
            if jg == "조정": cand.append((RANK["조정"] - 0.5, "조정", hit))     # 조정본은 이미 잘라 키운 판 — 같은 등급 안에서 먼저
            continue
        if fold == jfold and jg in RANK: cand.append((RANK[jg], jg, hit))
        elif fold in t.get("새판폴더", []) or "본편4" in fold: cand.append((RANK["미검수최신"], "그밖(미검수 최신판)", hit))
        else: cand.append((RANK["미검수구판"], "그밖(미검수 구판)", hit))
    cand.sort(key=lambda x: x[0])
    return cand


def _jload(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _newer(dst, srcs):
    """dst 가 없거나 srcs 중 하나라도 더 새로우면 True."""
    if not os.path.isfile(dst): return True
    m = os.path.getmtime(dst)
    return any(os.path.getmtime(s) > m for s in srcs if s and os.path.isfile(s))


def _save_atomic(im, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True); tmp = dst + ".쓰는중.png"
    im.save(tmp); os.replace(tmp, dst)


def layer_bg_map(entry):
    r"""배우 층 장부 항목 → 같은 컷의 뼈대 배경 지도 셀(입체\컷그리기\…\<컷id>_배경_셀.png) 또는 None."""
    st = _jload(P("기록", "컷그리기", str(entry.get("묶음", "")), "상태.json"), {}) or {}
    inf = (st.get("지도") or {}).get(entry.get("컷")) or {}
    if not inf.get("폴더") or not inf.get("배경"): return None
    q = os.path.join(inf["폴더"], inf["배경"] + "_셀.png")
    if not os.path.isabs(q): q = os.path.join(ART, q)
    return q if os.path.isfile(q) else None


def new_layers(gid):
    r"""컷그리기 합격장부의 새 층 → (그림 경로, 구분, 비고) 또는 None. 겹친 그림은 결과\s01L_조각\_층합성\ 에 둠(원본이 바뀔 때만 다시)."""
    if not gid: return None
    book = _jload(P("기록", "컷그리기", "합격장부.json"), {}) or {}
    b, a = book.get(f"{gid}|배경"), book.get(f"{gid}|배우")
    b = b if b and os.path.isfile(b.get("그림", "")) else None
    a = a if a and os.path.isfile(a.get("그림", "")) else None
    if not (a or b): return None
    if b and not a: return b["그림"], "새층(배경만)", f"컷그리기 {b.get('묶음')} 배경 층(인물 층 없음)"
    base = b["그림"] if b else layer_bg_map(a)
    if not base: return None   # 배우 층만 있고 밑에 깔 배경이 없음 → 옛 그림 고르기로
    dst = P("결과", "s01L_조각", "_층합성", gid + ".png")
    if _newer(dst, [base, a["그림"]]):
        bg = Image.open(base).convert("RGBA"); fg = Image.open(a["그림"]).convert("RGBA")
        if fg.size != bg.size: fg = fg.resize(bg.size, Image.BILINEAR)
        _save_atomic(Image.alpha_composite(bg, fg).convert("RGB"), dst)
    if b: return dst, "새층", f"컷그리기 배경 층({b.get('묶음')}) + 배우 층({a.get('묶음')})"
    return dst, "새층(배우+지도배경)", f"컷그리기 배우 층({a.get('묶음')}) + 뼈대 배경 지도 셀(인형 자리 메움)"


USE_NEW_LAYERS = True


def plan(t):
    cuts = t["컷"]; out = []
    for c in cuts:
        e = {"컷": c["컷"], "시작초": c["시작초"], "길이초": c["길이초"], "그림번호": c["그림"], "원본등급": c["등급"], "경로": None, "구분": None, "비고": ""}
        nl = None
        if c["그림"] and USE_NEW_LAYERS:
            try: nl = new_layers(c["그림"])
            except Exception as ex: log(f"새 층 읽기 실패 {c['그림']} — 옛 그림 고르기로", type(ex).__name__, ex)
        if nl:
            e["경로"], e["구분"], e["비고"] = nl; e["새층"] = True
        elif not c["그림"]:
            e["구분"] = "글자카드"; e["비고"] = "그림 없는 글자 카드"
        else:
            cand = scan(c["그림"], t)
            if cand:
                rk, lab, path = cand[0]; e["경로"] = path
                e["구분"] = {"통과": "통과", "조정": "조정", "다시 그리기": "그밖(다시 그리기)", "교체 예정": "그밖(교체 예정)"}.get(lab, lab)
                if "조정본" in path: e["조정본"] = True
        out.append(e)
    # 그림 없는 컷 → 같은 장면, 없으면 시간상 가까운 컷의 그림
    for i, e in enumerate(out):
        if e["구분"] is not None: continue
        scene = e["컷"].split("-")[0]
        best = None
        for j, f in enumerate(out):
            if f["경로"] and j != i:
                d = abs(j - i) + (0 if f["컷"].split("-")[0] == scene else 100)
                if best is None or d < best[0]: best = (d, j)
        if best:
            f = out[best[1]]; e["경로"] = f["경로"]; e["구분"] = "정지대체"; e["대체그림"] = f["그림번호"]; e["대체컷"] = f["컷"]
            e["비고"] = f"그림 파일 없음 → {f['컷']}({f['그림번호']}) 그림을 천천히 확대"
        else:
            e["구분"] = "글자카드"; e["비고"] = "쓸 그림이 하나도 없음 — 글자 카드"
    return out


def summary(pl):
    from collections import Counter
    return dict(Counter(e["구분"] for e in pl))


# ── 글꼴·글자 ────────────────────────────────────────────────────
_FC = {}


def font(sz):
    if sz in _FC: return _FC[sz]
    cands = [P("글꼴", "NanumMyeongjo-ExtraBold.ttf"), os.path.join(HERE, "..", "글꼴", "NanumMyeongjo-ExtraBold.ttf"),
             os.path.join(HERE, "..", "..", "art", "글꼴", "NanumMyeongjo-ExtraBold.ttf"), r"C:\Windows\Fonts\malgunbd.ttf",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]
    for p in cands:
        try: _FC[sz] = ImageFont.truetype(p, sz); return _FC[sz]
        except Exception: continue
    raise SystemExit("글꼴 없음")


def text_rgba(lines, sz, fills, stroke, w=W, pad=14, gap=1.28):
    if w is None: w = int(max(ImageDraw.Draw(Image.new("RGBA", (4, 4))).textlength(x, font=font(sz)) for x in lines)) + 2 * (pad + stroke)
    lh = int(sz * gap); h = lh * len(lines) + pad * 2
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, (ln, fl) in enumerate(zip(lines, fills)):
        f = font(sz); tw = d.textlength(ln, font=f)
        d.text(((w - tw) / 2, pad + i * lh), ln, font=f, fill=fl, stroke_width=stroke, stroke_fill=(10, 10, 10, 255))
    return np.asarray(im)


KIND_COL = {"해설": (245, 235, 200, 255), "대사": (255, 255, 255, 255), "속말": (190, 226, 255, 255)}


def blend(frame, ov, x, y):
    h, w = ov.shape[:2]; y1 = min(H, y + h); x1 = min(W, x + w)
    ov = ov[:y1 - y, :x1 - x]; a = ov[:, :, 3:4].astype(np.uint16)
    reg = frame[y:y1, x:x1]
    reg[:] = ((reg.astype(np.uint16) * (255 - a) + ov[:, :, :3].astype(np.uint16) * a) // 255).astype(np.uint8)


# ── 카메라 ───────────────────────────────────────────────────────
def ease(u): return u * u * (3 - 2 * u)


def view(c, u, kind_override=None):
    """보이는 창 (x0, y0, 폭비율) — 그림 폭·높이에 대한 비율(4:3 그림이라 가로세로 같음). u = 0~1 컷 안 진행."""
    bx0, bx1, by0, by1 = c.get("_box") or (0.0, 1.0, 0.0, 1.0)
    m = min(bx1 - bx0, by1 - by0)
    cam = kind_override or c.get("카메라") or {"종류": "고정"}
    k = cam.get("종류", "고정")
    if k == "밀기":
        s = cam.get("s0", 1.0) + (cam.get("s1", 1.04) - cam.get("s0", 1.0)) * ease(u)
        vw = m / s; to = cam.get("to", [0.5, 0.5])
        cx = (bx0 + vw / 2) + (bx1 - bx0 - vw) * to[0]; cy = (by0 + vw / 2) + (by1 - by0 - vw) * to[1]
    elif k == "훑기":
        s = cam.get("s", 1.06); vw = m / s; p0, p1 = cam["path"]; e = ease(u)
        px = p0[0] + (p1[0] - p0[0]) * e; py = p0[1] + (p1[1] - p0[1]) * e
        cx = (bx0 + vw / 2) + (bx1 - bx0 - vw) * px; cy = (by0 + vw / 2) + (by1 - by0 - vw) * py
    else:
        vw = m; cx = (bx0 + bx1) / 2; cy = (by0 + by1) / 2
    return cx - vw / 2, cy - vw / 2, vw


def is_moving(c):
    return (c.get("_cam") or {}).get("종류", "고정") in ("밀기", "훑기")


def render_view(im, x0, y0, vw):
    iw, ih = im.size; pw = vw * iw; ph = pw * H / W
    return np.asarray(im.transform((W, H), Image.EXTENT, (x0 * iw, y0 * ih, x0 * iw + pw, y0 * ih + ph), resample=(Image.BICUBIC if os.environ.get('JJ_고화질')=='1' else Image.BILINEAR)))


def card_frame(text, frame_no=0, mark=True):
    im = Image.new("RGB", (W, H), (28, 34, 38)); fr = np.array(im)
    blend(fr, text_rgba([text], 110, [(245, 235, 200, 255)], 6), 0, 400)
    if (frame_no // 12) % 2 == 0: blend(fr, text_rgba(["?"], 260, [(255, 220, 120, 255)], 8, w=300), 1010, 150)
    return fr


# ── 효과음 ───────────────────────────────────────────────────────
def read_wav(path):
    w = wave.open(path, "rb"); n = w.getnframes(); raw = w.readframes(n); ch = w.getnchannels(); sw = w.getsampwidth(); sr = w.getframerate(); w.close()
    if sw != 2: raise ValueError("16비트 아님: " + path)
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def find_wav(name):
    for p in (P("소리", "효과음90", name + ".wav"), P("시사", "효과음", name + ".wav")):
        if os.path.isfile(p): return p
    return None


# ── 대사 음성·배경음(2026-12-02 대표 「배경음악·대화 성우 다 들어가야지 — 전에 만들어 놓았고 대화도 제미나이」) ──
# 대사: 저장소 mk\tts_out\s01L_NN(_b).wav(제미나이 음성 합성, 원문은 tools\mk\video\tools\tts\jobs\s01L_NN.json)를
#       컷표 「자막」 글과 맞춰(글자 비교 0.6 이상, 차례대로) 자막 시작초에 얹는다. 같은 번호에 _b(다시 뽑은 판)가 있으면 _b.
# 배경음: 편집목록 「음악」 15건(곡·원곡구간·시작초·길이·음량dB·페이드)을 그대로 깐다. 원곡 = mk\music_out\*.mp3(리리아).
#       op_b·ed_a·jingle·bgm_s12/s14 는 규격서(art\시리즈공통\규격서.md)에 적힌 원곡 구간으로 대신 자른다.
#       대사가 나오는 동안 배경음을 0.35배(약 -9dB)로 낮춘다(덕킹).
# 소리를 못 찾으면 그 줄만 빼고 기록에 남긴다(조립은 멈추지 않음). 끄기: 환경 변수 JJ_NO_VOICE=1 / JJ_NO_MUSIC=1
REPO = os.environ.get("JJ_REPO", r"D:\croll\site\jipjini-site")
AUDIO_NOTE = {}
MUSIC_SRC = {   # 편집목록 파일 이름 → (원곡 mp3, 원곡 안 시작초) — 원곡구간초가 있으면 그것을 씀
    "op_b.wav": ("op_lyria_b", 1.81), "ed_a.wav": ("ed_lyria_a", 0.09),
    "jingle_b.wav": ("op_lyria_b", 1.814), "jingle_a.wav": ("op_lyria_a", 0.0),
    "bgm_s12_tension.wav": ("bgm_lyria_tension", 14.06), "bgm_s14_tension.wav": ("bgm_lyria_tension", 24.83)}


VOICE_AF = ("silenceremove=start_periods=1:start_threshold=-42dB,areverse,silenceremove=start_periods=1:start_threshold=-42dB,areverse,"
            "atempo=1.12,deesser=i=0.6,lowpass=f=6500")   # mk 영상 voices.py 와 같은 손질(앞뒤 무음 제거·1.12배)


def decode(path, sr=44100, ss=None, dur=None, af=None):
    """아무 소리 파일 → 모노 float32 (ffmpeg). 실패하면 None."""
    ex = ffmpeg()
    if not ex or not os.path.isfile(path): return None
    cmd = [ex, "-v", "error"] + (["-ss", f"{ss:.3f}"] if ss else []) + ["-i", path] + (["-t", f"{dur:.3f}"] if dur else []) + \
          (["-af", af] if af else []) + ["-f", "s16le", "-ac", "1", "-ar", str(sr), "-"]
    r = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
    if r.returncode or not r.stdout: return None
    return np.frombuffer(r.stdout, dtype="<i2").astype(np.float32) / 32768.0


def _norm_text(s): return re.sub(r"[\s…\.,!?~∼—\-·「」'\"]", "", s or "")


def voice_plan(t):
    """자막 → (시작초, 음성 파일). 차례를 지키며 가장 닮은 원문을 고름."""
    import difflib, glob as _g
    jobs = []
    for jp in sorted(_g.glob(os.path.join(REPO, "tools", "mk", "video", "tools", "tts", "jobs", "s01L_*.json"))):
        try: d = json.load(open(jp, encoding="utf-8"))
        except Exception: continue
        if d.get("out", "").endswith("_b"): continue
        jobs.append(d)
    def wav_of(out):
        for nm in (out + "_b", out):
            for ext in (".wav", ".mp3"):
                p = os.path.join(REPO, "mk", "tts_out", nm + ext)
                if os.path.isfile(p): return p
        return None
    plan, miss, j0 = [], [], 0
    for s in t.get("자막", []):
        tx = _norm_text("".join(s.get("행", [])))
        best, bi = 0.0, None
        for i in range(j0, min(len(jobs), j0 + 6)):
            r = difflib.SequenceMatcher(None, tx, _norm_text(jobs[i].get("text"))).ratio()
            if r > best: best, bi = r, i
        if bi is None or best < 0.6:
            miss.append("".join(s.get("행", []))[:20]); continue
        p = wav_of(jobs[bi]["out"])
        if p: plan.append((float(s["시작초"]), p, s.get("종류", "대사")))
        else: miss.append(jobs[bi]["out"])
        j0 = bi + 1
    return plan, miss


def music_plan():
    for p in (P("시사", "s01L_편집목록.json"), os.path.join(HERE, "..", "..", "art", "편집", "s01L_편집목록.json"),
              os.path.join(HERE, "..", "..", "..", "art", "편집", "s01L_편집목록.json")):
        if os.path.exists(p):
            try: return json.load(open(p, encoding="utf-8")).get("음악", [])
            except Exception as ex: log("편집목록 음악 읽기 실패", ex)
    return []


def music_clip(m, sr):
    f = m.get("파일", ""); base = re.sub(r"_\d+\.wav$", "", f).replace(".wav", "")
    ss = (m.get("원곡구간초") or [None])[0]
    if f in MUSIC_SRC: base, ss0 = MUSIC_SRC[f]; ss = ss if ss is not None else ss0
    src = os.path.join(REPO, "mk", "music_out", base + ".mp3")
    a = decode(src, sr, ss or 0.0, float(m["길이초"]))
    if a is None or not len(a): return None
    a = a * (10 ** (float(m.get("음량dB", -6)) / 20.0))
    fi, fo = (m.get("페이드초") or [0, 0])[:2]
    k = min(len(a), int(fi * sr));  a[:k] *= np.linspace(0, 1, k) if k else 1
    k = min(len(a), int(fo * sr))
    if k: a[-k:] *= np.linspace(1, 0, k)
    return a


def add_voice_music(mix, t, t0, t1, sr):
    n = len(mix); vmask = np.zeros(n, dtype=bool); note = {"대사": 0, "대사없음": [], "음악": 0, "음악없음": []}
    if os.environ.get("JJ_NO_VOICE") != "1":
        plan, miss = voice_plan(t); note["대사없음"] = miss
        for k, (st, p, kind) in enumerate(plan):
            if st >= t1 or st + 15 < t0: continue
            a = decode(p, sr, af=VOICE_AF)
            if a is None or not len(a): note["대사없음"].append(os.path.basename(p)); continue
            pk = float(np.max(np.abs(a))) or 1.0; a = a * (0.75 / pk)
            if k + 1 < len(plan):   # 다음 줄과 겹치면 다음 줄 0.05초 전에서 0.12초로 잦아들게 자름
                room = int((plan[k + 1][0] - st - 0.05) * sr)
                if 0 < room < len(a):
                    a = a[:room].copy(); f = min(room, int(0.12 * sr)); a[-f:] *= np.linspace(1, 0, f); note.setdefault("대사잘림", 0); note["대사잘림"] += 1
            i = int(round((st - t0) * sr)); lo = max(0, i); hi = min(n, i + len(a))
            if hi > lo: mix[lo:hi] += a[lo - i:hi - i]; vmask[lo:hi] = True; note["대사"] += 1
    if os.environ.get("JJ_NO_MUSIC") != "1":
        bg = np.zeros(n, dtype=np.float32)
        for m in music_plan():
            st = float(m["시작초"]); ln = float(m["길이초"])
            if st >= t1 or st + ln <= t0: continue
            a = music_clip(m, sr)
            if a is None: note["음악없음"].append(m.get("파일")); continue
            i = int(round((st - t0) * sr)); lo = max(0, i); hi = min(n, i + len(a))
            if hi > lo: bg[lo:hi] += a[lo - i:hi - i]; note["음악"] += 1
        if vmask.any():   # 덕킹: 대사 구간 0.35배, 앞뒤 0.15초 부드럽게
            g = np.where(vmask, 0.35, 1.0).astype(np.float32); k = int(0.15 * sr)
            if k > 1: g = np.convolve(g, np.ones(k, dtype=np.float32) / k, mode="same")
            bg *= g
        mix += bg
    AUDIO_NOTE.clear(); AUDIO_NOTE.update(note)
    log("대사·배경음", f"대사 {note['대사']}줄 · 대사없음 {len(note['대사없음'])} {note['대사없음'][:5]} · 음악 {note['음악']}곡 · 음악없음 {note['음악없음']}")
    return mix


def build_audio(t, t0, t1, sr=44100):
    n = int(round((t1 - t0) * sr)); mix = np.zeros(n, dtype=np.float32); used = []; miss = []
    for s in t["효과음"]:
        p = find_wav(s["이름"])
        if not p: miss.append(s["이름"]); continue
        a, fsr = read_wav(p)
        if fsr != sr: a = np.interp(np.arange(int(len(a) * sr / fsr)) / sr * fsr, np.arange(len(a)), a).astype(np.float32)
        if s.get("끝초"):            # 이어 붙이기(시계 초침) — 끝에서 0.5초 줄임
            need = int((s["끝초"] - s["초"]) * sr); a = np.tile(a, need // len(a) + 1)[:need].copy()
            fo = min(len(a), int(0.5 * sr)); a[-fo:] *= np.linspace(1, 0, fo)
        a = a * float(s.get("음량", 0.8)); i = int(round((s["초"] - t0) * sr))
        lo = max(0, i); hi = min(n, i + len(a))
        if hi > lo: mix[lo:hi] += a[lo - i:hi - i]; used.append(s["이름"])
    if n and os.environ.get("JJ_SELFTEST") != "1":
        try: mix = add_voice_music(mix, t, t0, t1, sr)
        except Exception as ex: log("대사·배경음 얹기 실패 — 효과음만", type(ex).__name__, ex)
    pk = float(np.max(np.abs(mix))) if n else 0
    if pk > 0.95: mix *= 0.95 / pk
    return mix, sr, used, miss


# ── 조립 ─────────────────────────────────────────────────────────
def ffmpeg():
    try:
        import layer_motion
        e = layer_motion.ffmpeg_exe()
        if e: return e
    except Exception: pass
    return shutil.which("ffmpeg")


def prep_cuts(t, pl):
    """컷표 + 고른 그림 → 렌더 준비 목록."""
    cuts = []; edit = load_edit()
    for c, e in zip(t["컷"], pl):
        c = dict(c); c["_e"] = e; c["_im"] = None
        c["_unit"], c["_why"] = decide_unit(c, None if edit is None else edit.get(c["컷"], []), FORCE)
        e["칸단위"] = c["_unit"]; e["칸단위까닭"] = c["_why"]
        cam = dict(c.get("카메라") or {"종류": "고정"}); box = c.get("네모")
        if e["구분"] == "정지대체":
            cam = {"종류": "밀기", "to": [0.5, 0.5], "s0": 1.0, "s1": 1.10}; box = None
        elif e.get("조정본") or e.get("새층"):
            box = None      # 조정본은 이미 잘라 키운 판 · 새 층은 컷 카메라로 찍힌 판(옛 그림 「네모」를 쓰지 않음)
        c["_cam"] = cam; c["카메라"] = cam
        if box: c["_box"] = tuple(box)
        else: c["_box"] = None
        cuts.append(c)
    return cuts


def open_img(c, cache):
    p = c["_e"]["경로"]
    if not p: return None
    if p not in cache:
        if len(cache) > 6: cache.pop(next(iter(cache)))
        cache[p] = Image.open(p).convert("RGB")
    return cache[p]


def label_overlays(c):
    e = c["_e"]; lab = f"{c['컷']} {e['구분']}"
    left = text_rgba([lab], 22, [(255, 255, 255, 230)], 3, w=None, pad=6)
    right = text_rgba(["시사용"], 22, [(255, 255, 255, 230)], 3, w=None, pad=6)
    return left, right


def fade_zone(c, fi, nf):
    a = c.get("들어옴"); b = c.get("나감")
    return bool((a and fi < a["칸"]) or (b and nf - fi <= b["칸"]))


def fade_amount(c, fi, nf):
    """(밝기배율, 흑백비율)"""
    mul = 1.0; gray = 0.0
    a = c.get("들어옴"); b = c.get("나감")
    if a:
        n = a["칸"]
        if fi < n:
            u = fi / n
            if a["종류"] == "암전": mul = u
            elif a["종류"] == "바랜색": gray = 1 - u; mul = 0.75 + 0.25 * u
            elif a["종류"] == "닦기": mul = 0.4 + 0.6 * u
    if b:
        n = b["칸"]; k = nf - fi
        if k <= n:
            u = k / n
            if b["종류"] == "암전": mul = min(mul, u)
    return mul, gray


def render(t, cuts, t0, t1, out, tag="", video_only=False):
    fresh = 0
    ex = ffmpeg()
    if not ex: raise SystemExit("ffmpeg 없음")
    f0 = int(round(t0 * FPS)); f1 = int(round(t1 * FPS)); total = f1 - f0
    starts = [int(round(c["시작초"] * FPS)) for c in cuts] + [int(round(t["총초"] * FPS))]
    subs = t["자막"]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wavp = out + ".tmp.wav"; used, miss = [], []
    if not video_only:
        mix, sr, used, miss = build_audio(t, t0, t1)
        ww = wave.open(wavp, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr)
        ww.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); ww.close()
    errp = out + ".ffmpeg기록.txt"; ef = open(errp, "w", encoding="utf-8", errors="replace")
    th = os.environ.get("JJ_THREADS", "4")
    venc = video_encoder(ex, th)
    cmd = [encoder_exe(ex), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if not video_only: cmd += ["-i", wavp]
    cmd += venc
    cmd += ["-an"] if video_only else ["-c:a", "aac", "-b:a", "160k"]
    cmd += ["-movflags", "+faststart", "-t", f"{total / FPS:.4f}", out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=ef, creationflags=NOWIN)
    cache = {}; sub_cache = {}; lab_cache = {}; last_key = None; last_bytes = None; ci = 0; t_start = time.time(); stats = {"밝기": []}
    try:
        for f in range(f0, f1):
            while ci + 1 < len(cuts) and f >= starts[ci + 1]: ci += 1
            c = cuts[ci]; fi = f - starts[ci]; nf = max(1, starts[ci + 1] - starts[ci])
            un = c.get("_unit", 1)
            if not FORCE and fade_zone(c, fi, nf): un = 1       # 암전·바랜색·닦기 칸 구간은 1칸
            fi = fi - fi % un                                    # 컷 처음부터 세어 같은 그림을 un 칸 유지
            u = fi / max(1, nf - 1)
            sec = f / FPS
            act = tuple(i for i, s in enumerate(subs) if s["시작초"] <= sec < s["끝초"])
            title = c.get("제목") if (c.get("제목") and c["제목"]["시작초"] <= sec < c["제목"]["끝초"]) else None
            mul, gray = fade_amount(c, fi, nf)
            moving = is_moving(c); card = not c["_e"]["경로"]
            blink = ((f - starts[ci]) // 12) % 2 if card else 0
            key = (ci, act, bool(title), mul, gray, fi if moving else -1, blink)
            if key == last_key: pr.stdin.write(last_bytes); continue
            fresh += 1
            if card:
                fr = card_frame(" ".join(c.get("글자") or ["다음 이 시간에!"])[:20], f - starts[ci])
            else:
                im = open_img(c, cache)
                if moving or c.get("_still") is None or c["_still"][0] != id(im):
                    x0, y0, vw = view(c, u)
                    base = render_view(im, x0, y0, vw)
                    if not moving: c["_still"] = (id(im), base)
                else: base = c["_still"][1]
                fr = base.copy()
            if title:
                blend(fr, text_rgba([title["글"]], 120, [(255, 236, 170, 255)], 7), 0, 380)
            for i in act:
                s = subs[i]
                if i not in sub_cache:
                    sub_cache[i] = text_rgba(s["행"], 52, [KIND_COL.get(s["종류"], KIND_COL["대사"])] * len(s["행"]), 5)
                ov = sub_cache[i]; blend(fr, ov, 0, H - ov.shape[0] - 40)
            if gray > 0:
                g = fr.mean(axis=2, keepdims=True); fr = (fr * (1 - gray) + g * gray).astype(np.uint8)
            if mul < 1.0: fr = (fr.astype(np.float32) * mul).astype(np.uint8)
            if ci not in lab_cache: lab_cache[ci] = label_overlays(c)
            L, R = lab_cache[ci]; blend(fr, L, 16, 12); blend(fr, R, W - R.shape[1] - 16, 12)
            last_bytes = fr.tobytes(); last_key = key
            pr.stdin.write(last_bytes)
            if len(stats["밝기"]) < 400 and (f - f0) % 24 == 0: stats["밝기"].append(float(fr.std()))
            if (f - f0) % 480 == 0 and f > f0: log(f"{tag}진행 {f - f0}/{total}칸 · {time.time() - t_start:.0f}초")
        pr.stdin.close(); rc = pr.wait()
    except Exception:
        try: pr.kill()
        except Exception: pass
        ef.close(); raise
    ef.close()
    try: os.remove(wavp)
    except Exception: pass
    if rc != 0: raise SystemExit(f"ffmpeg 실패 {rc}: {open(errp, encoding='utf-8', errors='replace').read()[-300:]}")
    try: os.remove(errp)
    except Exception: pass
    return {"칸": total, "소리": used, "소리없음": miss, "화면표준편차최소": min(stats["밝기"]) if stats["밝기"] else 0, "만든칸": fresh, "걸린초": round(time.time() - t_start, 1)}


_ENC = {}
OLD_FF = os.path.join(r"D:\art_train", "도구", "ffmpeg_구판", "imageio_ffmpeg", "binaries", "ffmpeg-win64-v4.2.2.exe")


def _probe_nvenc(exe, gpu):
    try:
        r = subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2", "-c:v", "h264_nvenc",
                            "-gpu", str(gpu), "-pix_fmt", "yuv420p", "-f", "null", "-"], capture_output=True, creationflags=NOWIN, timeout=60)
        return r.returncode == 0
    except Exception: return False


def video_encoder(ex, th):
    """조각 압축 = 1050(둘째 카드) 영상 압축 회로 · 최종본 = 처리 장치(대표 12-02 「후반 공정 1050 활용」 규칙).
    2026-12-02 19:05 고침: 함께 깔린 ffmpeg 9.0.2 는 드라이버 610 이상이 있어야 엔비디아 압축이 열림(이 컴퓨터 581.57) → 늘 조용히 처리 장치로 갔음.
    드라이버에 맞는 옛 ffmpeg 4.2.2(D:\art_train\도구\ffmpeg_구판)로 1050 압축 — 3분 영상 25.8초, 처리 장치 0%, 크기 절반(실측).
    JJ_ENC=cpu 면 처리 장치 강제, JJ_FINAL=1(최종본)이면 처리 장치."""
    if "v" not in _ENC:
        v, exe = None, None
        if os.environ.get("JJ_ENC", "gpu") != "cpu" and os.environ.get("JJ_FINAL") != "1":
            for cand, gpu in ((OLD_FF, 1), (ex, 1), (ex, 0)):
                if cand and os.path.isfile(cand) and _probe_nvenc(cand, gpu):
                    v = ["-c:v", "h264_nvenc", "-gpu", str(gpu), "-preset", "fast", "-rc", "vbr", "-cq", os.environ.get("JJ_CQ", "26"), "-b:v", "0", "-pix_fmt", "yuv420p"]
                    exe = cand; break
        _ENC["v"], _ENC["exe"] = v, exe
    if _ENC["v"]: return list(_ENC["v"])
    return ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", os.environ.get("JJ_CRF", "23"), "-preset", os.environ.get("JJ_PRESET", "ultrafast"), "-threads", th]


def encoder_exe(ex):
    """video_encoder 가 고른 압축에 맞는 ffmpeg(옛 판이면 그것)."""
    return _ENC.get("exe") or ex


def split_points(t, k):
    """컷 경계에서 칸 수가 비슷하게 k 조각으로 나눈 시각(초) 목록."""
    starts = [c["시작초"] for c in t["컷"]] + [t["총초"]]; tot = t["총초"]; pts = [0.0]
    for i in range(1, k):
        goal = tot * i / k; b = min(starts[1:-1], key=lambda x: abs(x - goal))
        if b > pts[-1] + 1: pts.append(b)
    pts.append(tot); return pts


def render_parallel(t, dst, k):
    """조각마다 따로 그려(여러 코어) 붙인 뒤 소리를 한 번에 얹는다."""
    ex = ffmpeg(); pts = split_points(t, k); segs = []; procs = []; t_start = time.time()
    th = str(max(1, (os.cpu_count() or 2) // max(1, len(pts) - 1)))
    for i in range(len(pts) - 1):
        sp = os.path.join(OUTDIR(), f"_조각{i}.mp4"); segs.append(sp)
        env = dict(os.environ, JJ_THREADS=th)
        ex_a = ["--칸단위", str(FORCE)] if FORCE else []
        procs.append(subprocess.Popen([sys.executable, os.path.abspath(__file__)] + ex_a + ["조각", "s01L", f"{pts[i]:.4f}", f"{pts[i+1]:.4f}", sp], env=env, creationflags=NOWIN))
    rcs = [p.wait() for p in procs]
    if any(rcs): raise SystemExit(f"조각 실패 {rcs}")
    lst = os.path.join(OUTDIR(), "_조각목록.txt")
    open(lst, "w", encoding="utf-8").write("".join("file '" + sp.replace("\\", "/") + "'\n" for sp in segs))
    cat = os.path.join(OUTDIR(), "_붙임.mp4")
    r = subprocess.run([ex, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", cat], capture_output=True, creationflags=NOWIN)
    if r.returncode: raise SystemExit("붙이기 실패 " + r.stderr.decode("utf-8", "replace")[-300:])
    mix, sr, used, miss = build_audio(t, 0.0, t["총초"]); wavp = dst + ".tmp.wav"
    ww = wave.open(wavp, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr)
    ww.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); ww.close()
    r = subprocess.run([ex, "-y", "-loglevel", "error", "-i", cat, "-i", wavp, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                        "-t", f"{t['총초']:.4f}", dst], capture_output=True, creationflags=NOWIN)
    made = 0
    for sp in segs:
        try: made += json.load(open(sp + ".json", encoding="utf-8"))["만든칸"]
        except Exception: pass
    for f in segs + [sp + ".json" for sp in segs] + [lst, cat, wavp]:
        try: os.remove(f)
        except Exception: pass
    if r.returncode: raise SystemExit("소리 얹기 실패 " + r.stderr.decode("utf-8", "replace")[-300:])
    return {"칸": int(round(t["총초"] * FPS)), "만든칸": made, "소리": used, "소리없음": miss, "화면표준편차최소": 99, "걸린초": round(time.time() - t_start, 1), "조각수": len(segs)}


def probe(path):
    ex = ffmpeg(); r = subprocess.run([ex, "-hide_banner", "-i", path], capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    s = r.stderr; m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
    v = re.search(r"Video: h264.*?(\d{3,4})x(\d{3,4})", s); fps = re.search(r"(\d+(?:\.\d+)?) fps", s)
    return {"길이": dur, "영상": bool(v), "크기": [int(v.group(1)), int(v.group(2))] if v else None, "초당칸": float(fps.group(1)) if fps else 0, "소리": "Audio: aac" in s}


def check_out(path, secs, tol=0.15, need_audio=True):
    if not os.path.isfile(path) or os.path.getsize(path) < (10000 if need_audio else 1000): return ["결과 파일 없음·너무 작음"]
    p = probe(path); bad = []
    if abs(p["길이"] - secs) > tol + 0.05: bad.append(f"길이 {p['길이']:.2f}초 ≠ {secs:.2f}초")
    if p["크기"] != [W, H]: bad.append(f"크기 {p['크기']}")
    if abs(p["초당칸"] - FPS) > 0.5: bad.append(f"초당칸 {p['초당칸']}")
    if need_audio and not p["소리"]: bad.append("소리 줄 없음")
    return bad


def check_table(t):
    bad = []; cs = t["컷"]; end = 0.0
    for c in cs:
        if abs(c["시작초"] - end) > 0.06: bad.append(f"{c['컷']} 앞에 틈/겹침 {c['시작초'] - end:.2f}초")
        end = c["시작초"] + c["길이초"]
    if abs(end - t["총초"]) > 0.1: bad.append(f"끝 {end:.2f} ≠ 총초 {t['총초']}")
    if len(t["효과음"]) < 10: bad.append("효과음 10건 미만(컷표 효과음 건수 이상)")
    return bad


def write_list(t, pl, path):
    rows = [{"컷": e["컷"], "시작초": e["시작초"], "길이초": e["길이초"], "그림번호": e["그림번호"], "쓴그림경로": e["경로"], "구분": e["구분"],
             "비고": e["비고"], "칸단위": e.get("칸단위"), "칸단위까닭": e.get("칸단위까닭")} for e in pl]
    units = {}
    for e in pl:
        if e.get("칸단위"): units[str(e["칸단위"])] = units.get(str(e["칸단위"]), 0) + 1
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({"화": "s01L", "작성": _now(), "컷수": len(rows), "구분별": summary(pl), "단위별컷수": units, "칸단위강제": FORCE, "컷표": t.get("_경로"), "검수표": t.get("_검수표"), "컷": rows},
              open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


OUTDIR = lambda: P("결과", "s01L_시사용")


def tail():
    """영상 이름 꼬리 — 기존 영상(꼬리 없음)을 덮어쓰지 않게."""
    return "" if FORCE == 1 else (f"_강제{FORCE}단" if FORCE else "_3단")


def unit_note(pl):
    n = {}
    for e in pl: n[e.get("칸단위")] = n.get(e.get("칸단위"), 0) + 1
    return "단위별 컷 수 " + ", ".join(f"{k}칸 {v}컷" for k, v in sorted(n.items(), key=lambda x: str(x[0])))


def unit_log(r, total):
    log(f"칸단위 {FORCE or '자동(3·2·1)'} · 만든 칸 {r['만든칸']} / 영상 칸 {total} · 걸린 {r['걸린초']}초")


REDRAW_GRADES = ("다시 그리기", "교체 예정")


def full_block(t):
    """시사판 금지(대표 12-02 09:27 「시사판 않만들기! 절대」): 전체 조립은 완성본일 때만.
    검수표에 다시 그리기·교체 예정 컷이 하나라도 남아 있으면 전체 조립을 거부한다(문제는 조각 단위에서 잡고 조각만 갈아끼움).
    → 거부 까닭 글(통과면 "")."""
    left = sorted({g for g, v in (t.get("검수") or {}).items() if (v or {}).get("등급") in REDRAW_GRADES})
    if left: return f"시사판 금지 — 다시 그릴 그림 {len(left)}개가 남아 완성본이 아님({', '.join(left[:6])}…). 조각 단위로 고치고 조각만 다시 조립할 것"
    return ""


def qwen_bad(pl, idx=None):
    """화면에 올릴 그림 중 큐원 4걸음으로 만들지 않은 것 → [(컷, 그림, 경로)] (대표 12-02 09:47 절대 규칙 「큐원 아닌 것은 화면에 절대 배치 금지」).
    판정은 규격서\큐원제작_허용목록.json(도구\큐원허용목록.py) 한 곳. 글자카드는 그림이 없어 뺌. 허용목록을 못 읽으면 전부 막음."""
    try:
        import 큐원허용목록 as QA; L = QA.읽기()
    except Exception as ex:
        return [("-", "-", f"허용목록을 못 읽음({ex})")]
    bad = []
    for i, e in enumerate(pl):
        if idx is not None and i not in idx: continue
        p = e.get("경로")
        if not p or e.get("구분") == "글자카드": continue
        if not (QA.허용(p, L, ART) or QA.밑작업인가(p, ART)): bad.append((e.get("컷"), e.get("그림번호"), p))
    return bad


def mark_redraw(t, bad, why="큐원 아님 — 화면 배치 금지(09:47)"):
    """큐원이 아닌 그림이 걸린 컷을 검수표에서 「다시 그리기」로 돌림 → 컷 그리기·공정표가 다시 줄 세움."""
    kp = P("점검", "검수_s01L_컷별.json"); kv = _jload(kp, {"컷": {}}) or {"컷": {}}; kv.setdefault("컷", {})
    pic = {c["컷"]: c.get("그림") for c in t.get("컷", [])}; n = 0
    for cut, _, _ in bad:
        g = pic.get(cut)
        if not g: continue
        cur = kv["컷"].setdefault(g, {})
        if cur.get("등급") != "다시 그리기" or "큐원" not in str(cur.get("까닭", "")):
            cur.update({"등급": "다시 그리기", "대상": "둘 다", "까닭": why, "최종검수때": _now()}); n += 1
    if n:
        os.makedirs(os.path.dirname(kp), exist_ok=True); tmp = kp + ".쓰는중"
        json.dump(kv, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, kp)
    return n


def run_real(mode):
    t = load_table(); bad = check_table(t)
    os.environ["JJ_FINAL"] = "1"; _ENC.clear()   # 최종본(첫장·돌기)은 처리 장치 압축 — 조각만 1050
    if bad: raise SystemExit("컷표 걸림: " + "; ".join(bad))
    if mode in ("첫장", "돌기") and os.environ.get("JJ_SELFTEST") != "1":
        why = full_block(t)
        if why: log("거부", why); raise SystemExit(why)
        qb = qwen_bad(plan(t))
        if qb:
            n = mark_redraw(t, qb); why = f"큐원 아닌 그림 {len(qb)}컷 — 화면 배치 금지(검수표 다시 그리기로 {n}컷 돌림): " + ", ".join(str(x[0]) for x in qb[:10])
            log("거부", why); raise SystemExit(why)
    pl = plan(t); lst = os.path.join(OUTDIR(), f"s01L_시사용{tail()}_컷목록.json"); write_list(t, pl, lst)
    log("그림 고르기", summary(pl), "→", lst)
    cuts = prep_cuts(t, pl); write_list(t, pl, lst); log("칸단위 정함", unit_note(pl))
    if mode == "점검": return 0
    if mode in ("첫장", "돌기"):
        fp = os.path.join(OUTDIR(), f"s01L_시사용{tail()}_첫장.mp4"); r = render(t, cuts, 0.0, FIRST_SEC, fp, "첫장 ")
        b = check_out(fp, FIRST_SEC); log("첫 장", r, "걸림:", b or "없음"); unit_log(r, int(round(FIRST_SEC * FPS)))
        if b or r["화면표준편차최소"] < 3: log("첫 장이 걸려 전체를 돌리지 않음"); return 1
        if mode == "첫장": return 0
    dst = os.path.join(OUTDIR(), f"s01L_시사용{tail()}.mp4")
    k = int(os.environ.get("JJ_WORKERS", str(max(1, min(4, os.cpu_count() or 2)))))
    r = render_parallel(t, dst, k) if k > 1 else render(t, cuts, 0.0, t["총초"], dst, "전체 ")
    b = check_out(dst, t["총초"]); log("전체", r, "걸림:", b or "없음"); unit_log(r, int(round(t["총초"] * FPS)))
    if not b:
        log("완료", dst)
        # 최종 검수(오퍼스 이상)로 넘김 — 통과해야 완성본(대표 12-02 17:22 「최종조립 후 검수과정 오퍼스 이상이 수행」)
        put_request("5_최종검수_s01L", {"작업": "실행", "파일": "최종검수", "인자": ["s01L"], "줄": "가벼운"})
    return 1 if b else 0


# ── 조각 조립(한 장면만 · 컷 캐시) ───────────────────────────────
PIECE_VER = "조각1"          # 조립 방식이 바뀌면 올림(캐시 전부 새로)
LOCK_STALE = 2 * 3600
PIECE_DIR = lambda: P("결과", "s01L_조각")


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
            return bool(ok) and code.value == 259
        except Exception: return False
    try: os.kill(pid, 0); return True
    except OSError: return False


class Busy(Exception): pass


class PieceLock:
    r"""기록\시사조립_조각.lock — 같은 때 조각 조립이 두 번 돌지 않게. 띄운 프로세스가 죽었거나 2시간 넘은 잠금은 치움."""
    def __init__(self): self.p = P("기록", "시사조립_조각.lock")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p):
            d = _jload(self.p, {}) or {}
            if _alive(d.get("pid")) and time.time() - float(d.get("때", 0)) < LOCK_STALE: raise Busy(f"다른 조각 조립이 도는 중(pid {d.get('pid')})")
            try: os.remove(self.p)
            except OSError: pass
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise Busy("다른 조각 조립이 막 잠금을 잡음")
        os.write(fd, json.dumps({"pid": os.getpid(), "때": time.time()}).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


def glob_json(d):
    try: return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".json")]
    except OSError: return []


def glob_like(d, pre, suf):
    try: return [os.path.join(d, f) for f in os.listdir(d) if f.startswith(pre) and f.endswith(suf) and "중." not in f]
    except OSError: return []


def put_request(name, body):
    r"""요청\ 에 한 장(임시 이름 → 바꿔 달기). 같은 파일·인자의 요청이 이미 기다리면 넣지 않음."""
    rq = P("요청"); os.makedirs(rq, exist_ok=True)
    for q in glob_json(rq):
        j = _jload(q, {}) or {}
        if j.get("파일") == body.get("파일") and j.get("인자") == body.get("인자"): log("같은 요청이 이미 기다림", os.path.basename(q)); return None
    p = os.path.join(rq, name + ".json"); tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
    os.replace(tmp, p); log("요청 넣음", name); return name


def piece_request(sel):
    """조각 조립 요청 본문 — 계산 줄(처리 장치 위주, 그림 줄의 그리기를 막지 않음)."""
    return {"작업": "실행", "파일": "시사조립", "인자": ["조각"] + [str(x) for x in sel], "줄": "계산", "메모리MB": 4000, "3060MB": 1}


def not_before():
    """텔레그램은 아침 8시 이후만 — 8시 전이면 그날 08:00(세트일괄.not_before 와 같은 규칙)."""
    lt = time.localtime()
    return time.strftime("%Y-%m-%d 08:00:00", lt) if lt.tm_hour < 8 else time.strftime("%Y-%m-%d %H:%M:%S", lt)


def main_cuts(t):
    """본편 컷 번호 목록(마지막 오프닝 컷 뒤부터 — 갈고리·오프닝 제외, 공정우선순위.cut_order 와 같은 경계)."""
    cs = t["컷"]; last_op = max([i for i, c in enumerate(cs) if c.get("갈래") == "오프닝"], default=-1)
    return [c["컷"] for c in cs[last_op + 1:]]


def piece_select(t, sel):
    """조각 인자 → (이름, [컷표 차례 번호]) 또는 (None, 까닭).
    「03」 = 장면 03 · 「03 04」 = 장면 03~04 · 「03-1 03-5」 = 컷 범위(양 끝 포함) · 「03-4」 = 컷 하나."""
    ids = [c["컷"] for c in t["컷"]]; main = main_cuts(t); sel = [s for s in sel if s and not s.startswith("--")]
    if not sel: return None, "조각 이름 없음(예: 조각 03)"
    if all(re.fullmatch(r"\d{2}", s) for s in sel[:2]):
        lo, hi = sel[0], (sel[1] if len(sel) > 1 else sel[0])
        pick = [k for k in main if lo <= k.split("-")[0] <= hi]; name = lo if lo == hi else f"{lo}_{hi}"
    else:
        a, b = sel[0], (sel[1] if len(sel) > 1 else sel[0])
        if a not in main or b not in main: return None, f"컷 {a}·{b} 이 본편 컷에 없음(갈고리·오프닝은 조각에 넣지 않음)"
        i0, i1 = sorted((main.index(a), main.index(b)))
        pick = main[i0:i1 + 1]; name = a if a == b else f"{a}_{b}"
    if not pick: return None, f"고른 컷 없음({' '.join(sel)}) — 갈고리·오프닝은 조각에 넣지 않음"
    return name, [ids.index(k) for k in pick]


def cut_key(t, c, e, a, b, enc):
    """컷 캐시 지문 — 이 컷 화면에 들어가는 것만(그림 경로·크기·수정 시각, 컷표 칸, 칸단위, 자막, 압축 방식)."""
    import hashlib
    p = e.get("경로"); st = os.stat(p) if p and os.path.isfile(p) else None
    subs = [s for s in t["자막"] if s["시작초"] < b and s["끝초"] > a]
    raw = {"판": PIECE_VER, "컷": {k: v for k, v in c.items() if not k.startswith("_")}, "그림": p, "크기": st.st_size if st else None,
           "때": int(st.st_mtime) if st else None, "구분": e.get("구분"), "칸단위": c.get("_unit"), "강제": FORCE, "자막": subs,
           "구간": [round(a * FPS), round(b * FPS)], "압축": enc, "화면": [W, H, FPS], "고화질": os.environ.get("JJ_고화질")}
    return hashlib.sha1(json.dumps(raw, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]


def run_piece(sel):
    t = load_table(); bad = check_table(t)
    if bad: raise SystemExit("컷표 걸림: " + "; ".join(bad))
    name, idx = piece_select(t, sel)
    if name is None: log("조각 못 고름:", idx); return 2
    ex = ffmpeg()
    if not ex: raise SystemExit("ffmpeg 없음")
    pl = plan(t)
    qb = qwen_bad(pl, set(idx)) if os.environ.get("JJ_SELFTEST") != "1" else []
    if qb:   # 절대 규칙: 큐원이 아닌 그림이 든 조각은 만들지 않음 → 그 컷을 다시 그리기로 돌림
        n = mark_redraw(t, qb)
        log(f"조각 {name}: 거부 — 큐원 아닌 그림 {len(qb)}컷(" + ", ".join(str(x[0]) for x in qb[:8]) + f") · 검수표 다시 그리기로 {n}컷 돌림")
        return 1
    cuts = prep_cuts(t, pl)
    out_dir = PIECE_DIR(); cache = os.path.join(out_dir, "_컷캐시"); os.makedirs(cache, exist_ok=True)
    enc = video_encoder(ex, os.environ.get("JJ_THREADS", "4"))
    ends = [c["시작초"] for c in t["컷"]][1:] + [t["총초"]]
    rows = []; segs = []; made = 0; reused = 0; t_start = time.time()
    for n, i in enumerate(idx):
        c, e = cuts[i], pl[i]; a, b = float(c["시작초"]), float(ends[i])
        key = cut_key(t, c, e, a, b, enc); seg = os.path.join(cache, f"{c['컷']}_{key}.mp4"); secs = (round(b * FPS) - round(a * FPS)) / FPS
        if os.path.isfile(seg) and not check_out(seg, secs, need_audio=False):
            reused += 1; how = "캐시"
        else:
            tmp = seg[:-4] + ".만드는중.mp4"
            r = render(t, cuts, a, b, tmp, f"조각{name} {c['컷']} ", video_only=True)
            bad = check_out(tmp, secs, need_audio=False)
            if bad:
                log(f"조각 {name}: 컷 {c['컷']} 걸림 {bad}" + (" — 첫 컷이 걸려 나머지를 만들지 않음" if n == 0 else ""))
                try: os.remove(tmp)
                except OSError: pass
                return 1
            os.replace(tmp, seg); made += 1; how = f"새로({r['만든칸']}칸 {r['걸린초']}초)"
            for old in glob_like(cache, c["컷"] + "_", ".mp4"):
                if old != seg:
                    try: os.remove(old)
                    except OSError: pass
        segs.append(seg)
        rows.append({"컷": c["컷"], "그림번호": e["그림번호"], "구분": e["구분"], "쓴그림경로": e["경로"], "비고": e["비고"], "칸단위": c.get("_unit"),
                     "시작초": a, "끝초": b, "만듦": how, "지문": key})
        if n == 0: log(f"조각 {name}: 첫 컷 {c['컷']} {how} — 크기·초당칸·길이 이상 없음, 나머지 진행")
    t0, t1 = float(t["컷"][idx[0]]["시작초"]), float(ends[idx[-1]]); total = (round(t1 * FPS) - round(t0 * FPS)) / FPS
    lst = os.path.join(out_dir, f"_조각{name}_목록.txt")
    with open(lst, "w", encoding="utf-8") as f: f.write("".join("file '" + s.replace("\\", "/").replace("'", "'\\''") + "'\n" for s in segs))
    dst = os.path.join(out_dir, f"s01L_조각{name}.mp4"); tmpv = dst[:-4] + ".붙이는중.mp4"
    r = subprocess.run([ex, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", "-movflags", "+faststart", tmpv],
                       capture_output=True, creationflags=NOWIN)
    try: os.remove(lst)
    except OSError: pass
    if r.returncode: raise SystemExit("조각 붙이기 실패 " + r.stderr.decode("utf-8", "replace")[-300:])
    used, miss = [], []
    try:
        mix, sr, used, miss = build_audio(t, t0, t1)
        if used:     # 효과음 파일이 있으면 얹고, 없으면 무음 그대로
            wavp = dst + ".tmp.wav"; ww = wave.open(wavp, "wb"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(sr)
            ww.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); ww.close()
            tmpa = dst[:-4] + ".소리중.mp4"
            r = subprocess.run([ex, "-y", "-loglevel", "error", "-i", tmpv, "-i", wavp, "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                                "-t", f"{total:.4f}", tmpa], capture_output=True, creationflags=NOWIN)
            os.remove(wavp)
            if r.returncode == 0: os.replace(tmpa, tmpv)
            else: used = []; log("효과음 얹기 실패 — 무음으로 둠", r.stderr.decode("utf-8", "replace")[-200:])
    except Exception as ex_:
        used = []; log("효과음 준비 실패 — 무음으로 둠", type(ex_).__name__, ex_)
    bad = check_out(tmpv, total, need_audio=False)
    try: os.replace(tmpv, dst)
    except OSError:     # 대표가 영상을 열어 두면 윈도에서 덮어쓰기가 막힘 → 시각 붙인 이름으로
        dst = dst[:-4] + time.strftime("_%H%M%S") + ".mp4"; os.replace(tmpv, dst)
    from collections import Counter
    kinds = dict(Counter(x["구분"] for x in rows))
    J = {"화": "s01L", "조각": name, "작성": _now(), "영상": dst, "길이초": round(total, 2), "컷수": len(rows), "새로만든컷": made, "캐시컷": reused,
         "구분별": kinds, "효과음": used, "효과음없음": miss, "걸림": bad, "걸린초": round(time.time() - t_start, 1), "컷": rows}
    with open(os.path.join(out_dir, f"s01L_조각{name}_컷목록.json"), "w", encoding="utf-8") as f: json.dump(J, f, ensure_ascii=False, indent=1)
    log(f"조각 {name}: {len(rows)}컷 {total:.2f}초 · 새로 {made} · 캐시 {reused} · 구분 {kinds} · 걸림 {bad or '없음'} · {J['걸린초']}초 → {dst}")
    new = sum(1 for x in rows if str(x["구분"]).startswith("새층"))
    lines = [f"1화 조각 {name} 조립 끝({len(rows)}컷 · {total:.0f}초)", f"새 층 {new}컷 · 옛 그림 {len(rows) - new}컷 · 다시 만든 컷 {made}",
             ("걸림: " + "; ".join(bad))[:80] if bad else "1440x1080 · 24칸 이상 없음", f"영상: {dst}"]
    try:
        os.makedirs(P("기록", "알림대기"), exist_ok=True)
        with open(P("기록", "알림대기", f"조각조립_{name}.json"), "w", encoding="utf-8") as f:
            json.dump({"종류": "조각조립", "보낼때이후": not_before(), "만든때": _now(), "글": "\n".join(lines)}, f, ensure_ascii=False)
    except Exception as ex_: log("알림 대기 글 못 씀", ex_)
    return 1 if bad else 0


def cmd_piece(sel):
    try:
        with PieceLock(): return run_piece(sel)
    except Busy as e:
        put_request(f"9_조각조립_{'_'.join(sel)}_다시넣음_{int(time.time()) % 100000}", piece_request(sel))
        log("조각:", e, "— 같은 요청을 다시 넣고 물러남"); return 0


# ── 자체검사 ─────────────────────────────────────────────────────
def selftest():
    """자체검사 동안만 가짜 그림을 허용(JJ_SELFTEST) — 끝나면 원래대로(본 조립의 큐원 문은 그대로)."""
    old = os.environ.get("JJ_SELFTEST"); os.environ["JJ_SELFTEST"] = "1"
    try: return _selftest()
    finally:
        if old is None: os.environ.pop("JJ_SELFTEST", None)
        else: os.environ["JJ_SELFTEST"] = old


def _selftest():
    src = load_table(); tmp = tempfile.mkdtemp(prefix="시사자체검사_")
    try:
        set_art(tmp); log.path = os.path.join(tmp, "기록", "시사조립.txt")
        t = json.loads(json.dumps(src)); ok = True
        # 임시 폴더에도 컷표(검수표를 합친 사본)를 둔다 — 조각 조립(run_piece)은 컷표를 ART 에서 다시 읽는데,
        # 저장소 art\편집 이 없는 컴퓨터에서는 「컷표 없음」으로 자체검사가 멈췄음(2026-12-02 긴급 4_본편_최종조립)
        os.makedirs(os.path.join(tmp, "시사"), exist_ok=True)
        with open(os.path.join(tmp, "시사", "s01L_시사_컷표.json"), "w", encoding="utf-8") as f_:
            json.dump({k: v for k, v in src.items() if not k.startswith("_")}, f_, ensure_ascii=False)
        def must(c, m):
            nonlocal ok
            log(("통과 " if c else "걸림 ") + m)
            if not c: ok = False
        must(not check_table(t), "컷표 틈 없음·총초·효과음 건수: " + str(check_table(t)))
        u31, w31 = decide_unit({"컷": "03-1", "갈래": "정경", "길이초": 9.38, "카메라": {"종류": "훑기", "path": [[0.5, 0.0], [0.5, 1.0]], "s": 1.06, "step": 2}}, [])
        must(u31 == 2 and abs(cam_speed({"종류": "훑기", "path": [[0.5, 0.0], [0.5, 1.0]], "s": 1.06}) - (1 - 1 / 1.06)) < 1e-9,
             f"칸단위 속도 = 실제 이동량(경로 × (1 − 1/배율)) ÷ 길이초: 03-1(경로 1.0·9.38초·배율 1.06) → 2칸 ({u31} {w31})")
        u_f, _ = decide_unit({"컷": "x", "갈래": "정경", "길이초": 0.5, "카메라": {"종류": "훑기", "path": [[0.0, 0.5], [1.0, 0.5]], "s": 1.5}}, [])
        must(u_f == 1, "실제로 빨리 움직이는 훑기(경로 1.0·배율 1.5·0.5초)는 그대로 1칸")
        # 가짜 그림: 번호마다 색 다른 4:3 그림. k02b·k05b·k13a 는 일부러 뺀다(정지 대체 시험), 한 판은 구판 폴더에 둔다
        ids = sorted({c["그림"] for c in t["컷"] if c["그림"]}); skip = {"k02b", "k05b", "k13a"}
        for n, gid in enumerate(ids):
            if gid in skip: continue
            fold = t["검수"][gid]["판"] if gid in t["검수"] else "s01L본편_화그림_평가용"
            d = os.path.join(tmp, "결과", fold, "완성"); os.makedirs(d, exist_ok=True)
            arr = np.zeros((864, 1152, 3), np.uint8); xx = np.linspace(0, 255, 1152, dtype=np.uint8)
            arr[:, :, 0] = xx[None, :]; arr[:, :, 1] = (n * 29) % 200 + 30; arr[:, :, 2] = np.linspace(40, 200, 864, dtype=np.uint8)[:, None]
            im = Image.fromarray(arr); ImageDraw.Draw(im).text((500, 400), gid, font=font(120), fill=(255, 255, 255)); im.save(os.path.join(d, gid + ".png"))
        # 가짜 조정본 한 장(조정본이 우선인지 시험)
        gid = next(c["그림"] for c in t["컷"] if c["그림"] and t["검수"].get(c["그림"], {}).get("등급") == "조정" and c["그림"] not in skip)
        d = os.path.join(tmp, "결과", "s01L_조정본"); os.makedirs(d); Image.new("RGB", (1152, 864), (200, 60, 60)).save(os.path.join(d, gid + ".png"))
        # 가짜 소리: 이름마다 사인파(실제 소리 파일이 있으면 그것을 씀)
        sd = os.path.join(tmp, "소리", "효과음90"); os.makedirs(sd)
        for s in t["효과음"]:
            q = find_wav_real(s["이름"])
            if q: shutil.copy(q, os.path.join(sd, s["이름"] + ".wav")); continue
            w = wave.open(os.path.join(sd, s["이름"] + ".wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            x = (np.sin(np.arange(22050) * 2 * np.pi * 440 / 44100) * 12000).astype("<i2"); w.writeframes(x.tobytes()); w.close()
        pl = plan(t); sm = summary(pl)
        must(sm.get("정지대체", 0) >= 3, f"그림 없는 컷은 정지대체: {sm}")
        must(all(e["경로"] or e["구분"] == "글자카드" for e in pl), "모든 컷에 그림 또는 글자 카드가 있음")
        must(any(e.get("조정본") for e in pl), "조정본이 있으면 조정본을 씀")
        must(len(pl) == len(t["컷"]), "컷 수 일치")
        lst = os.path.join(OUTDIR(), "s01L_시사용_컷목록.json"); write_list(t, pl, lst); must(os.path.isfile(lst), "컷 목록 JSON 씀")
        cuts = prep_cuts(t, pl)
        for (a, b, nm) in ((0.0, 4.0, "앞(삑 정지음·자막)"), (22.0, 27.0, "오프닝 제목→바랜색 회상"), (113.5, 116.5, "암전"), (283.0, t["총초"], "끝 카드")):
            o = os.path.join(OUTDIR(), f"시험_{int(a)}.mp4"); r = render(t, cuts, a, b, o, nm + " ")
            bad = check_out(o, b - a); must(not bad and r["화면표준편차최소"] >= 3, f"{nm} {a}~{b}초 조립: {bad or '이상 없음'} 표준편차 {r['화면표준편차최소']:.1f} 소리 {r['소리']}")
        # 칸단위: 영상 칸 수 6915 · 같은 구간 길이·소리 일치 · 단위 규칙
        global FORCE
        must(int(round(t["총초"] * FPS)) == 6915, f"영상 칸 수 {int(round(t['총초'] * FPS))} = 6915")
        us = [c["_unit"] for c in cuts]; must(set(us) <= {1, 2, 3} and 3 in us and 2 in us and 1 in us, f"칸단위 1·2·3 모두 쓰임 {sorted(set(us))}")
        must(all(c["_unit"] == 1 for c in cuts if c.get("들어옴") is None and c["컷"] in ("01-1", "09-2") ) or load_edit() is None, "큰 효과 컷은 1칸")
        a, b2 = 60.0, 75.0; res = {}
        for fo in (1, 3, None):
            FORCE = fo; cs = prep_cuts(t, pl); o = os.path.join(OUTDIR(), f"단위_{fo}.mp4"); res[fo] = (render(t, cs, a, b2, o, f"칸단위{fo} "), probe(o))
        FORCE = None
        must(all(v[0]["칸"] == int(round(b2 * FPS)) - int(round(a * FPS)) for v in res.values()), "칸단위가 달라도 영상 칸 수 같음: " + str([v[0]["칸"] for v in res.values()]))
        must(abs(res[1][1]["길이"] - res[3][1]["길이"]) < 0.05 and abs(res[1][1]["길이"] - res[None][1]["길이"]) < 0.05, f"같은 구간 길이 일치 {[round(v[1]['길이'], 2) for v in res.values()]}")
        must(res[1][0]["소리"] == res[3][0]["소리"] == res[None][0]["소리"] and all(v[1]["소리"] for v in res.values()), "같은 구간 소리 일치")
        must(res[3][0]["만든칸"] <= res[1][0]["만든칸"], f"만든 칸 줄어듦: 1칸 {res[1][0]['만든칸']} → 3칸 {res[3][0]['만든칸']}")
        r = build_audio(t, 0.0, t["총초"]); must(len(r[2]) == len(t["효과음"]) and not r[3], f"효과음 컷표 {len(t['효과음'])}건 모두 자리 잡음: {len(r[2])}건, 없음 {r[3]}")
        # ── 조각 조립(2026-12-01): 컷그리기 새 층 → 장면 03 만 시험 영상 · 컷 캐시 · 잠금 ──
        must(piece_select(t, ["02"])[0] is None and piece_select(t, ["01"])[0] is None and piece_select(t, ["02-4"])[0] is None, "갈고리·오프닝은 조각에 안 넣음")
        nm, ix = piece_select(t, ["03"]); must(nm == "03" and [t["컷"][i]["컷"] for i in ix] == ["03-1", "03-4", "03-5", "03-6", "03-7", "03-8"], f"조각 03 = 03-1~03-8 ({nm})")
        nm2, ix2 = piece_select(t, ["03-4", "03-6"]); must(nm2 == "03-4_03-6" and len(ix2) == 3, "컷 범위 고르기 03-4~03-6")
        bid = "1201_000000"; R_ = f"s01L_컷그리기{bid}"; done = os.path.join(tmp, "결과", R_, "완성"); os.makedirs(done)
        GW, GH = 640, 480; bgp = os.path.join(done, "k03a-배경.png"); Image.new("RGB", (GW, GH), (20, 160, 60)).save(bgp)
        bdp = os.path.join(done, "k03d-배경.png"); Image.new("RGB", (GW, GH), (40, 40, 200)).save(bdp)
        lay = Image.new("RGBA", (GW, GH), (0, 0, 0, 0)); ImageDraw.Draw(lay).rectangle((260, 120, 380, 460), fill=(250, 200, 150, 255))
        afp = os.path.join(done, "k03f-배우_층.png"); lay.save(afp)
        mapd = os.path.join(tmp, "입체", "컷그리기", "s01L_부동산앞_낮"); os.makedirs(mapd)
        Image.new("RGB", (GW, GH), (120, 120, 120)).save(os.path.join(mapd, "부동산앞_컷k03f_배경_셀.png"))
        kd = os.path.join(tmp, "기록", "컷그리기", bid); os.makedirs(kd)
        json.dump({"묶음": bid, "지도": {"03-6": {"폴더": mapd, "배경": "부동산앞_컷k03f_배경"}}}, open(os.path.join(kd, "상태.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump({"k03a|배경": {"그림": bgp, "묶음": bid, "컷": "03-1"}, "k03d|배경": {"그림": bdp, "묶음": bid, "컷": "03-4"},
                   "k03f|배우": {"그림": afp, "묶음": bid, "컷": "03-6"}}, open(os.path.join(tmp, "기록", "컷그리기", "합격장부.json"), "w", encoding="utf-8"), ensure_ascii=False)
        pl2 = {e["컷"]: e for e in plan(t)}
        must(pl2["03-1"]["구분"] == "새층(배경만)" and pl2["03-1"]["경로"] == bgp and pl2["03-6"]["구분"] == "새층(배우+지도배경)", f"새 층을 먼저 씀 {pl2['03-1']['구분']} · {pl2['03-6']['구분']}")
        must(not pl2["03-7"].get("새층") and not pl2["04-1"].get("새층"), "새 층 없는 컷은 옛 고르기 그대로")
        cimg = np.asarray(Image.open(pl2["03-6"]["경로"]).convert("RGB"))
        must(tuple(int(v) for v in cimg[300, 320]) == (250, 200, 150) and tuple(int(v) for v in cimg[50, 50]) == (120, 120, 120), "배우 층만 → 뼈대 배경 지도 셀 위에 겹침")
        cs2 = prep_cuts(t, plan(t)); must(next(c for c in cs2 if c["컷"] == "03-1")["_box"] is None, "새 층 컷은 컷표 「네모」(옛 그림 자르기)를 안 씀")
        os.makedirs(os.path.join(tmp, "요청"), exist_ok=True)
        must(cmd_piece(["03"]) == 0, "조각 03 조립")
        vp = os.path.join(PIECE_DIR(), "s01L_조각03.mp4"); pr_ = probe(vp) if os.path.isfile(vp) else {}
        secs = (round(62.54 * FPS) - round(25.38 * FPS)) / FPS
        must(pr_.get("크기") == [W, H] and abs(pr_.get("초당칸", 0) - FPS) < 0.5 and abs(pr_.get("길이", 0) - secs) < 0.15, f"조각 영상 1440x1080·24칸·{secs:.2f}초: {pr_}")
        J1 = json.load(open(os.path.join(PIECE_DIR(), "s01L_조각03_컷목록.json"), encoding="utf-8"))
        must(J1["새로만든컷"] == 6 and J1["캐시컷"] == 0 and os.path.isfile(os.path.join(tmp, "기록", "알림대기", "조각조립_03.json")), f"첫 조립: 6컷 새로 · 알림 대기 글 ({J1['새로만든컷']})")
        cmd_piece(["03"]); J2 = json.load(open(os.path.join(PIECE_DIR(), "s01L_조각03_컷목록.json"), encoding="utf-8"))
        must(J2["새로만든컷"] == 0 and J2["캐시컷"] == 6, f"그림이 안 바뀌면 다시 안 만듦(캐시 {J2['캐시컷']})")
        Image.new("RGB", (GW, GH), (200, 40, 40)).save(bdp); os.utime(bdp, (time.time() + 5, time.time() + 5))
        cmd_piece(["03"]); J3 = json.load(open(os.path.join(PIECE_DIR(), "s01L_조각03_컷목록.json"), encoding="utf-8"))
        must(J3["새로만든컷"] == 1 and [x["컷"] for x in J3["컷"] if x["만듦"] != "캐시"] == ["03-4"], f"바뀐 컷(03-4)만 다시 만듦 ({J3['새로만든컷']})")
        must(len(glob_like(os.path.join(PIECE_DIR(), "_컷캐시"), "03-4_", ".mp4")) == 1, "같은 컷의 옛 캐시는 지움")
        with PieceLock():
            must(cmd_piece(["03"]) == 0 and any((_jload(q, {}) or {}).get("인자") == ["조각", "03"] and (_jload(q, {}) or {}).get("줄") == "계산" for q in glob_json(os.path.join(tmp, "요청"))),
                 "잠겨 있으면 같은 요청(계산 줄)을 다시 넣고 물러남")
        must(put_request("중복", piece_request(["03"])) is None, "같은 요청이 기다리면 또 넣지 않음")
    except (Exception, SystemExit):     # SystemExit 도 잡아 「자체검사 걸림」으로 남김(빠져나가면 까닭이 기록에 안 보임)
        log("자체검사 오류", traceback.format_exc()); ok = False
    finally:
        set_art(os.environ.get("JJ_ART", r"D:\art_train"))
        shutil.rmtree(tmp, ignore_errors=True)
    log("자체검사", "통과" if ok else "걸림"); return 0 if ok else 1


def find_wav_real(name):
    for p in (os.path.join(os.environ.get("JJ_ART", r"D:\art_train"), "소리", "효과음90", name + ".wav"),
              os.path.join(os.environ.get("JJ_ART", r"D:\art_train"), "시사", "효과음", name + ".wav"),
              os.path.join(HERE, "..", "..", "art_train", "시사", "효과음", name + ".wav")):
        if os.path.isfile(p): return p
    return None


def main(a):
    global FORCE
    a = list(a)
    if "--칸단위" in a:
        i = a.index("--칸단위")
        try: FORCE = int(a[i + 1])
        except Exception: raise SystemExit("--칸단위 뒤에는 1·2·3 중 하나")
        if FORCE not in (1, 2, 3): raise SystemExit("--칸단위 는 1·2·3")
        del a[i:i + 2]
    mode = a[0] if a else "자체검사"
    if mode == "자체검사": return selftest()
    if mode in ("점검", "첫장"): return run_real(mode)
    if mode == "조각" and not (len(a) >= 5 and a[1] == "s01L"):   # 한 조각 조립(조각 03 · 조각 03-1 03-8). 아래는 전체 조립이 띄우는 내부 구간
        return cmd_piece(a[1:])
    if mode == "조각":
        t = load_table(); pl = plan(t); cuts = prep_cuts(t, pl)
        r = render(t, cuts, float(a[2]), float(a[3]), a[4], f"조각{a[2]} ", video_only=True)
        json.dump(r, open(a[4] + ".json", "w", encoding="utf-8"), ensure_ascii=False); log("조각", a[2], a[3], r); return 0
    if mode == "돌기":
        if selftest() != 0: log("자체검사가 걸려 멈춤"); return 1
        return run_real("돌기")
    print(__doc__); return 2


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except SystemExit as e:
        log("멈춤", e); sys.exit(e.code if isinstance(e.code, int) else 1)
    except Exception:
        log("오류", traceback.format_exc()); sys.exit(1)
