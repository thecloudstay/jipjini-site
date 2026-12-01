# -*- coding: utf-8 -*-
r"""세트 일괄 — 장소·시간 목록을 한 명령으로 「찍기 → 첫 장 점검 → 한꺼번에 그리기 → 선따름 판정 → 다시 그리기 → 요약표」(2026-12-01 대표 「그림 그리기도 벌크로, 작업 한방에」).

요청(미술팀 요청 처리기 「실행」이 창 없이 부름 — 인자는 글자·숫자·「-」·「_」만, 8개까지)
  {"작업": "실행", "파일": "세트일괄", "인자": []}                                   ← 세트 명세(D:\art_train\세트\s01L_*.json) 전부·각 명세의 시간대 전부
  {"작업": "실행", "파일": "세트일괄", "인자": ["--장소", "식탁-방", "--시간", "낮-밤"]}  ← 고르기(목록은 「-」 또는 「,」로 잇기)
  {"작업": "실행", "파일": "세트일괄", "인자": ["상태"]}                              ← 지금 묶음의 단계·장면별 상태 한 줄씩
  선택: --화 s01L · --속도시험(2026-12-02부터 기본 끔 — 켤 때만) · --새로(끝나지 않은 묶음이 있어도 새로 시작) · --기다림분 30(게임이 끝나길 기다리는 한도)
  아래 둘은 이 프로그램이 스스로 요청\ 에 넣는다(사람이 넣지 않음)
  {"작업": "실행", "파일": "세트일괄", "인자": ["판정", "<묶음>", "첫장|1|2|3"]}
  {"작업": "실행", "파일": "세트일괄", "인자": ["속도시험", "<묶음>", "--작게", "77", "--장수", "4"]}   ← 77 = 원래 크기의 77%(832×1216 → 640×960 꼴)
  python 세트일괄.py 자체검사                                                       ← 임시 폴더에서 가짜 찍기·가짜 그리기로 전 과정을 흉내(대표 폴더 안 건드림)

하는 일
  0. 흡수: 요청\·보류\ 에 남은 세트 요청 — 그리기 {"회차": "s01L_세트<장소><시간>"} 과 실행 {"파일": "세트찍기", "인자": [장소, (시간), (컷…)]} —
     을 이 묶음에 넣고 파일은 보류\세트일괄_흡수\<묶음>\ 으로 옮김(같은 그림을 두 번 그리지 않게). 예: 9_s01L_세트부동산앞낮.json · 2_세트찍기_부동산앞.json
  1. 찍기: 세트찍기.py 를 부르기만 함(고치지 않음). 「여럿」 기능이 있으면 「여럿 --장소 … --시간 … --그리기끔」(동시 실행은 세트찍기가 맡음),
     없거나 블렌더가 없어 안 돌면 장소·시간마다 「세트찍기 <장소> <시간> [컷…] --그리기끔」. 주문\s01L_세트<장소><시간>.json 은 세트찍기가 씀.
  2. 첫 장 점검: 장면(장소·시간)마다 중간점검.measure(종류 세트)로 첫 각도의 부위 그림을 잼. 첫 장 탈락이면 그 장면은 통째로 빼고 기록.
     첫 장이 통과하면 나머지 각도도 재고(파이썬만, 수 초), 걸린 각도의 주문만 뺌(넘기기 전 검사).
  3. 그리기: 통과분 주문을 한 회차 「s01L_세트일괄<묶음>」으로 합쳐 painter 가 한 실행에서 차례로 그리게 함.
     작업방식 표준 2절대로 먼저 한 장(첫 장면 첫 각도 세기 0.35)만 그려 선따름·조건 적용을 재고, 통과하면 같은 회차에 나머지를 넣음(이미 그린 장은 painter 가 건너뜀).
     고침 2026-12-01(그리기 시간 두 배 원인): 세트찍기 주문서에는 각도마다 세기 0.35·0.5(덧붙인 컷은 0.8 도)가 함께 들어 있어 한꺼번에 다 그렸다.
     이제 각도마다 세기 0.35 한 장만 그리고(FIRST), 0.5 는 선따름 미달 각도만 다시 그릴 때 씀(LADDER). 0.8 비교판은 묶음에서 그리지 않음.
     요청 순서: 9_<회차>(그리기) → 판정 요청 → 속도시험 요청(본 그리기와 다시 그리기 사이의 빈 그래픽 카드 시간).
  4. 판정: 같은카메라검사.background(선따름, 거리 6화소) ≥ 0.7 이면 통과. 각도마다 그린 장 중 하나라도 통과하면 그 각도 통과,
     채택은 통과한 것 중 세기가 큰 장(칠 결이 더 살아 있음). 세기 0.35 가 미달인 각도만 다시 1차 세기 0.5 로 한 번 더 그림
     (씨앗을 바꿈, 같은 세트 각도들은 같은 씨앗). 그래도 미달이면 「일부」로 남김. 안 그려진 장은 한 번만 다시 넣음. 색 이탈(셀 밑그림 대비 평균 ΔE2000)은 참고로 잼.
  5. 요약표: <기록>\세트일괄\<묶음>.json·.md(장면별 장수·걸린 초·통과/탈락·원인) + 세트일괄_최근.json·.md. 판정 때마다 고쳐 씀(끝나면 「끝」).
     텔레그램: 보내지 않고 <기록>\알림대기\세트일괄_<묶음>.json 에 짧은 글과 「보낼때이후」(아침 8시 전이면 그날 08:00)만 남김.
  속도시험: 그리던 그림 모델·설정은 그대로, 시험 주문(회차 s01L_속도시험<묶음>)만 그림. 같은 세트 주문 몇 장을 4가지로 —
     기준(원래 크기·28걸음) · 작게(77%로 그려 원래 크기로 확대) · 걸음20 · 작게+걸음20. 걸음 수는 이 프로세스 안에서만 바꿈(painter.py 안 고침).
     2026-12-01 결과 채택: 크기는 그대로, 걸음 20(SET_STEPS) — 묶음 주문마다 「걸음」: 20 을 넣음(다시 그리기·빠진 장도 같은 주문을 복사하므로 그대로).
     시험 주문에서는 그 「걸음」을 빼서 「기준」이 계속 규격서 28걸음으로 그려짐(비교 기준 유지).
     장당 실행초(그림 프로그램 기록)·선따름·색 이탈(밑그림 대비·기준 그림 대비)을 표로 → <기록>\세트일괄\<묶음>\속도시험.json·.md·모음표.png.
     확대: 란초스(즉시) 기본, 확대 모델(Real-ESRGAN 애니 6B, BSD 3조항)이 D:\art_train\모델\확대\ 에 있으면 그것도 따로 잼.
규칙: 창 없이(자식 프로세스는 CREATE_NO_WINDOW·보통 아래). 게임 중이면 찍기·속도시험을 멈춤(second_lane 판정 — 「게임중에도_그림.txt」 있으면 안 멈춤).
     잠금 <기록>\세트일괄.lock(띄운 프로세스가 죽었으면 죽은 잠금). 끝나지 않은 묶음이 있으면 새 묶음은 안 시작(「--새로」로만).
     실행 기록 <기록>\세트일괄.txt(2000줄). 인증 키·비밀값·키 파일은 읽지 않는다.
"""
import glob, json, os, re, shutil, statistics, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(1, CODE)

EP = "s01L"
WIN = os.name == "nt"
NOWIN, BELOW = 0x08000000, 0x00004000
FIRST = 0.35                  # 첫 그리기 세기 — 각도마다 이 한 장만(고침 2026-12-01: 0.35·0.5 를 한꺼번에 그려 시간이 두 배였음)
LADDER = (0.5,)               # 다시 그리기 차수별 세기 — 0.35 가 선따름 미달일 때만 0.5
def _bg_limits():
    """선따름 기준·거리 — 합격선(art/점검/합격선.json 「배경」, 중간점검.limits 와 같은 파일) 한 곳에서 읽음(2026-12-02 정8).
    예전엔 코드 상수(0.7·6)라 합격선을 올려도 세트일괄·컷그리기는 안 바뀌었다. 합격선을 못 읽으면 예전 값."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 중간점검 as _M
        b = (_M.limits()[0] or {}).get("배경") or {}
        return float(b.get("선따름_최소", 0.7)), int(b.get("선따름_거리", 6))
    except BaseException: return 0.7, 6


NEED, DIST = _bg_limits()      # 같은카메라검사 선따름 기준·거리(컷그리기요청도 이 값을 가져다 씀)
# 세트·배경 그림 걸음 수(그리기 한 번의 반복 횟수) — 이 한 곳에서만 바꾼다. 컷그리기요청.py 배경 층도 이 값을 가져다 씀.
# 근거(2026-12-01 속도시험, 부동산앞 가까이 4장·1152×864): 기준 28걸음 장당 48.1초 → 20걸음 34.5초(28% 빨라짐),
#   선따름 1.0 유지, 기준 대비 색 차 0.9(작게+란초스 확대 3.4 · 작게+확대 모델 3.6 보다 훨씬 작음) → 크기는 그대로, 걸음만 20.
# 인물 얼굴·표정판은 28 그대로: painter 는 「인물」이 있는 주문(얼굴 고침이 붙는 그림)에는 주문 「걸음」을 쓰지 않는다(painter.order_steps).
import 걸음표                  # 2026-12-02 정9: 값은 걸음표.py 한 자리(세트찍기 단독·배경판 주문·painter 기본도 같은 표)
SET_STEPS = 걸음표.세트배경
LOCK_STALE = 6 * 3600
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")


# ───────────────────────── 바탕 ─────────────────────────
def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1, default=_num)
    os.replace(tmp, p)


def _num(o):
    try:
        import numpy as np
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.bool_): return bool(o)
    except Exception: pass
    return str(o)


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def _list(v): return [x for x in str(v).replace(",", "-").split("-") if x] if v else None


def art():
    e = os.environ.get("JJ_ART")
    if e: return e
    d = _load(os.path.join(HERE, "옮길곳.json"), {}) or {}
    return d.get("작업폴더") or r"D:\art_train"


def P():
    a = art(); rec = os.path.join(a, "기록")
    return {"art": a, "요청": os.path.join(a, "요청"), "보류": os.path.join(a, "보류"), "결과": os.path.join(a, "결과"),
            "주문": os.path.join(a, "주문"), "세트": os.path.join(a, "세트"), "입체": os.path.join(a, "입체", "세트"),
            "기록": rec, "일괄": os.path.join(rec, "세트일괄"), "글": os.path.join(rec, "세트일괄.txt"),
            "잠금": os.path.join(rec, "세트일괄.lock"), "지금": os.path.join(rec, "세트일괄", "지금.json"),
            "알림": os.path.join(rec, "알림대기"), "세트찍기상태": os.path.join(rec, "세트찍기_상태.json")}


def log(msg):
    p = P()["글"]
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        if os.path.getsize(p) > 400_000:
            with open(p, encoding="utf-8") as f: ls = f.readlines()
            with open(p, "w", encoding="utf-8") as f: f.writelines(ls[-2000:])
    except Exception: pass
    print(msg, flush=True)


def now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            code = ctypes.c_ulong(); k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
            return code.value == 259
        except Exception: return False
    try: os.kill(pid, 0); return True
    except OSError: return False


class Busy(Exception): pass


class Lock:
    def __init__(self): self.p = P()["잠금"]

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p):
            d = _load(self.p, {}) or {}
            if _alive(d.get("pid")) and time.time() - float(d.get("때", 0)) < LOCK_STALE:
                raise Busy(f"다른 세트 일괄이 도는 중(pid {d.get('pid')})")
            try: os.remove(self.p)
            except OSError: pass
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise Busy("다른 세트 일괄이 막 잠금을 잡음")
        os.write(fd, json.dumps({"pid": os.getpid(), "때": time.time()}).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


def gaming():
    if os.environ.get("JJ_세트일괄_게임"): return os.environ["JJ_세트일괄_게임"] == "1"
    try:
        import second_lane as S
        return bool(S._game_rest(S.paths(art())))
    except Exception: return False


def wait_game(minutes):
    """게임 중이면 끝나길 기다림. 한도를 넘기면 False."""
    t0 = time.time(); said = False
    while gaming():
        if not said: log("게임 중 — 기다림"); said = True
        if time.time() - t0 > minutes * 60: return False
        time.sleep(float(os.environ.get("JJ_세트일괄_게임쉼", 30)))
    if said: log(f"게임 끝 — {round(time.time() - t0)}초 쉬고 이어 감")
    return True


def child(cmd, logp, timeout=4 * 3600):
    """자식 프로세스를 창 없이·보통 아래로 → (코드, 초)."""
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    t0 = time.time()
    with open(logp, "a", encoding="utf-8") as f:
        f.write(f"=== {now()} {' '.join(cmd[1:])}\n"); f.flush()
        kw = {"creationflags": NOWIN | BELOW} if WIN else {}
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", JJ_ART=art())
        pr = subprocess.Popen(cmd, cwd=HERE, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, close_fds=True, **kw)
        try: code = pr.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            pr.kill(); code = -9
    return code, round(time.time() - t0, 1)


def put_requests(items):
    r"""요청\ 에 차례대로 넣음. 처리기는 수정 시각 순으로 집으므로 시각을 1초씩 벌려 둠. 반쯤 쓴 파일을 집지 않게 임시 이름 → 바꿔 달기."""
    rq = P()["요청"]; os.makedirs(rq, exist_ok=True); t = time.time(); out = []
    for i, (name, body) in enumerate(items):
        p = os.path.join(rq, name + ".json"); tmp = p + ".쓰는중"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
        os.replace(tmp, p); os.utime(p, (t + i, t + i)); out.append(name)
    log("요청 넣음: " + ", ".join(out))
    return out


# ───────────────────────── 묶음 상태 ─────────────────────────
def sdir(bid): return os.path.join(P()["일괄"], bid)
def spath(bid): return os.path.join(sdir(bid), "상태.json")
def load_state(bid): return _load(spath(bid))
def save_state(st): st["고친때"] = now(); _dump(spath(st["묶음"]), st)
def key(pl, t): return f"{pl}|{t}"
def scene_rn(ep, pl, t): return f"{ep}_세트{pl}{t}"


def specs(ep):
    """→ {장소: [시간대…]} (세트 명세가 있는 것만, 「방」이 있는 명세)."""
    out = {}
    for p in sorted(glob.glob(os.path.join(P()["세트"], f"{ep}_*.json"))):
        S = _load(p)
        if isinstance(S, dict) and "방" in S: out[os.path.basename(p)[len(ep) + 1:-5]] = list(S.get("시간대") or ["낮"])
    return out


# ───────────────────────── 0. 흡수 ─────────────────────────
def absorb(ep, sp, bid, dry=False):
    r"""요청\·보류\ 의 세트 요청을 묶음 대상으로 → [(장소, 시간, 컷들, 파일)]."""
    found = []
    names = {scene_rn(ep, pl, t): (pl, t) for pl, ts in sp.items() for t in ts}
    for d in (P()["요청"], P()["보류"]):
        for p in sorted(glob.glob(os.path.join(d, "*.json"))):
            b = os.path.basename(p)
            if b in ("진행중.json", "감시중.json") or b.startswith("멈춤_"): continue
            j = _load(p)
            if not isinstance(j, dict): continue
            hit = None
            if j.get("작업") == "그리기" and j.get("회차") in names:
                hit = names[j["회차"]] + ([],)
            elif j.get("작업") == "실행" and j.get("파일") == "세트찍기":
                a = [str(x) for x in (j.get("인자") or [])]
                if a and a[0] in sp:
                    t = a[1] if len(a) > 1 and a[1] in sp[a[0]] else sp[a[0]][0]
                    hit = (a[0], t, [x for x in a[1:] if x.startswith("k")])
            if hit: found.append(hit + (p,))
    if not dry and found:
        dst = os.path.join(P()["보류"], "세트일괄_흡수", bid); os.makedirs(dst, exist_ok=True)
        for *_, p in found:
            try: shutil.move(p, os.path.join(dst, os.path.basename(p)))
            except Exception as e: log(f"흡수 옮기기 실패 {p}: {e}")
        log("흡수: " + ", ".join(f"{os.path.basename(p)}→{pl} {t}" for pl, t, _, p in found))
    return found


# ───────────────────────── 1. 찍기 ─────────────────────────
def _shoot_src(): return os.path.join(HERE, "세트찍기.py")


def shoot_many_supported():
    try: return "def cmd_many" in open(_shoot_src(), encoding="utf-8").read()
    except Exception: return False


def shoot(targets, ep, bid, wait_min):
    """targets: [{"장소","시간","컷"}] → {키: {"찍기": 끝|실패|멈춤…, "초": x, "방식": 여럿|하나씩, "까닭"}}"""
    res = {}; lp = os.path.join(sdir(bid), "세트찍기_출력.txt")
    py = [sys.executable, "-u", _shoot_src()]
    if os.environ.get("JJ_세트일괄_가짜찍기"): return _fake_shoot(targets, ep)
    plain = [x for x in targets if not x["컷"]]
    rest = [x for x in targets if x["컷"]]
    if plain and shoot_many_supported():
        groups = {}
        for x in plain: groups.setdefault(x["장소"], []).append(x["시간"])
        bytimes = {}
        for pl, ts in groups.items(): bytimes.setdefault(tuple(ts), []).append(pl)
        for ts, pls in bytimes.items():
            if not wait_game(wait_min): break
            t0 = time.time()
            code, sec = child(py + ["여럿", "--장소", "-".join(pls), "--시간", "-".join(ts), "--그리기끔", "--화", ep], lp)
            s = _load(P()["세트찍기상태"], {}) or {}
            fresh = os.path.exists(P()["세트찍기상태"]) and os.path.getmtime(P()["세트찍기상태"]) >= t0 - 1
            if not fresh:
                log(f"세트찍기 여럿이 상태를 남기지 않음(코드 {code}, 블렌더 없음·다른 묶음 도는 중일 수 있음) — 하나씩으로 찍음")
                continue
            for pl in pls:
                for t in ts:
                    v = ((s.get("상태") or {}).get(pl) or {}).get(t, "없음")
                    res[key(pl, t)] = {"찍기": v, "초": ((s.get("초") or {}).get(pl) or {}).get(t), "방식": "여럿",
                                       "까닭": s.get("멈춘까닭") if v != "끝" else None}
    for x in targets:
        k = key(x["장소"], x["시간"])
        if k in res: continue
        if not wait_game(wait_min): res[k] = {"찍기": "멈춤(게임)", "초": None, "방식": "하나씩"}; continue
        code, sec = child(py + [x["장소"], x["시간"]] + list(x["컷"]) + ["--그리기끔"], lp, timeout=3600)
        res[k] = {"찍기": "끝" if code == 0 else "실패", "초": sec, "방식": "하나씩", "까닭": None if code == 0 else f"세트찍기 코드 {code}"}
        log(f"찍기 {x['장소']} {x['시간']}: {res[k]['찍기']} {sec}초")
    return res


def _fake_shoot(targets, ep):
    """자체검사: 블렌더 없이 찍은 폴더·주문서를 만듦(JJ_세트일괄_가짜찍기 = 실패시킬 장소들 「-」)."""
    import numpy as np
    from PIL import Image
    bad = set(_list(os.environ.get("JJ_세트일괄_가짜찍기")) or []) - {"1"}
    res = {}
    for x in targets:
        pl, t = x["장소"], x["시간"]; k = key(pl, t)
        if pl in bad: res[k] = {"찍기": "실패", "초": 0.1, "방식": "가짜", "까닭": "가짜 실패"}; continue
        tag = f"{ep}_{pl}_{t}"; out = os.path.join(P()["입체"], tag); os.makedirs(out, exist_ok=True)
        cams = [{"id": f"{pl}_{a}", "각도": a} for a in ("대원경", "중간", "가까이")]
        _dump(os.path.join(out, "촬영.json"), {"카메라": cams})
        W, H = 192, 144
        for i, c in enumerate(cams):
            body = np.zeros((H, W, 3), np.uint8)
            edge_hit = os.environ.get("JJ_세트일괄_가짜잘림") == f"{pl}_{i}"
            x0 = 0 if edge_hit else 70
            body[30:120, x0:x0 + 40] = (200, 120, 90)
            Image.fromarray(body).save(os.path.join(out, c["id"] + "_부위.png"))
            e = np.zeros((H, W), np.uint8); e[::12, :] = 255; e[:, ::16] = 255
            Image.fromarray(e).save(os.path.join(out, c["id"] + "_윤곽.png"))
            cel = np.full((H, W, 3), 200, np.uint8); cel[e > 0] = (30, 30, 30)
            Image.fromarray(cel).save(os.path.join(out, c["id"] + "_셀.png"))
        rn = scene_rn(ep, pl, t)
        orders = [{"id": f"{rn}-{c['id']}-칠{int(s * 100):02d}", "종류": "배경", "씨앗": 52001, "크기": [W, H],
                   "색밑그림": {"그림": f"입체/세트/{tag}/{c['id']}_셀.png", "세기": s}} for c in cams for s in (0.35, 0.5)]
        _dump(os.path.join(P()["주문"], rn + ".json"), {"회차": rn, "주문": orders})
        res[k] = {"찍기": "끝", "초": 0.2, "방식": "가짜"}
    return res


# ───────────────────────── 2. 첫 장 점검 ─────────────────────────
def midcheck(ep, pl, t):
    """→ {"첫장": 통과|탈락|못잼, "각도": {id: {"통과", "걸림"}}, "까닭"}"""
    import 중간점검 as M
    L, _ = M.limits()
    folder = os.path.join(P()["입체"], f"{ep}_{pl}_{t}")
    J = _load(os.path.join(folder, "촬영.json"), {}) or {}
    cams = [c["id"] for c in J.get("카메라") or []]
    if not cams: return {"첫장": "못잼", "각도": {}, "까닭": "촬영.json 없음"}
    out = {"첫장": None, "각도": {}, "까닭": None}
    for i, cid in enumerate(cams):
        p = os.path.join(folder, cid + "_부위.png")
        if not os.path.exists(p): r = {"통과": False, "걸림": ["부위 그림 없음"]}
        else:
            try: r = M.measure(p, "세트", [], L)
            except Exception as e: r = {"통과": False, "걸림": [f"재기 실패 {type(e).__name__} {e}"]}
        out["각도"][cid] = {"통과": bool(r["통과"]), "걸림": list(r.get("걸림") or [])[:3]}
        if i == 0:
            out["첫장"] = "통과" if r["통과"] else "탈락"
            if not r["통과"]: out["까닭"] = f"첫 장({cid.rsplit('_', 1)[-1]}) " + "; ".join(out["각도"][cid]["걸림"]); break
    try: M.log(M.places(), f"세트일괄 첫장 {ep}_{pl}_{t}: {out['첫장']} · 각도 통과 {sum(v['통과'] for v in out['각도'].values())}/{len(cams)}")
    except Exception: pass
    return out


def first_only(ol):
    """각도마다 첫 그리기 한 장만 — 세기 FIRST(0.35) 주문, 없으면 그 각도의 가장 낮은 세기. 0.5·0.8 은 그리지 않음(0.5 는 다시 그리기 몫)."""
    by = {}
    for o in ol:
        cid = _cid_of(o)
        if cid is None: continue
        s = float((o.get("색밑그림") or {}).get("세기") or 0)
        cur = by.get(cid)
        key_ = (abs(s - FIRST) > 1e-6, s)
        if cur is None or key_ < cur[0]: by[cid] = (key_, o)
    keep = {id(v[1]) for v in by.values()}
    return [o for o in ol if id(o) in keep]


def _cid_of(o):
    g = ((o.get("색밑그림") or {}).get("그림") or "").replace("\\", "/")
    return os.path.basename(g)[:-len("_셀.png")] if g.endswith("_셀.png") else None


# ───────────────────────── 시작 ─────────────────────────
def cmd_start(a):
    ep = _arg(a, "--화", EP); wait_min = float(_arg(a, "--기다림분", 30))
    cur = _load(P()["지금"])
    if cur and "--새로" not in a:
        st = load_state(cur.get("묶음", ""))
        if st and st.get("단계") != "끝":
            log(f"끝나지 않은 묶음 {cur['묶음']}(단계 {st.get('단계')}) — 새로 시작하지 않음(「--새로」로만)"); return 0
    sp = specs(ep)
    if not sp: log(f"세트 명세 없음({P()['세트']}\\{ep}_*.json)"); return 2
    bid = time.strftime("%m%d_%H%M%S")
    for i in range(1, 30):   # 같은 초에 두 번 시작해도 회차·결과 폴더가 겹치지 않게
        if not os.path.exists(sdir(bid)): break
        bid = time.strftime("%m%d_%H%M%S") + f"_{i}"
    R = f"{ep}_세트일괄{bid}"
    places = _list(_arg(a, "--장소")) or list(sp); times = _list(_arg(a, "--시간"))
    unknown = [pl for pl in places if pl not in sp]
    if unknown: log(f"명세 없는 장소는 뺌: {unknown}")
    tg = {}
    for pl in places:
        if pl not in sp: continue
        for t in (times or sp[pl]):
            if t not in sp[pl]: log(f"{pl}: 명세에 없는 시간대 {t} — 뺌"); continue
            if t in sp[pl]: tg[key(pl, t)] = {"장소": pl, "시간": t, "컷": [], "흡수": None}
    for pl, t, cuts, p in absorb(ep, sp, bid):
        x = tg.setdefault(key(pl, t), {"장소": pl, "시간": t, "컷": [], "흡수": None})
        x["컷"] = sorted(set(x["컷"]) | set(cuts)); x["흡수"] = (x["흡수"] or []) + [os.path.basename(p)]
    if not tg: log("찍을 장면 없음"); return 2
    st = {"묶음": bid, "화": ep, "회차": R, "시작": now(), "시작초": time.time(), "단계": "찍기", "장면": {}, "그림": {}, "요청": [],
          "다시": {}, "그리기재시도": {}, "속도시험": None, "옵션": {"속도시험": "--속도시험" in a}}   # 2026-12-02 효6: 걸음 20 채택 뒤라 기본 끔(16장·약 10분이 묶음마다 주공정 순위로 상비를 밀어냄) — 필요할 때만 --속도시험
    for k, x in tg.items(): st["장면"][k] = dict(x, 찍기=None, 점검=None, 주문=0, 각도={})
    os.makedirs(sdir(bid), exist_ok=True); save_state(st); _dump(P()["지금"], {"묶음": bid, "회차": R, "시작": st["시작"]})
    log(f"묶음 {bid} 시작: 장면 {len(tg)}개 — " + ", ".join(f"{x['장소']} {x['시간']}" for x in tg.values()))
    # 1. 찍기
    t0 = time.time()
    shot = shoot(list(tg.values()), ep, bid, wait_min)
    for k, v in shot.items(): st["장면"][k]["찍기"] = v
    st["찍기초"] = round(time.time() - t0, 1); save_state(st)
    # 2. 첫 장 점검 + 주문 모으기
    orders = []
    for k, sc in st["장면"].items():
        sv = sc.get("찍기") or {}
        if sv.get("찍기") != "끝":
            sc["판정"] = "빠짐"; sc["원인"] = f"찍기 {sv.get('찍기') or '안 됨'}" + (f" ({sv['까닭']})" if sv.get("까닭") else ""); continue
        mc = midcheck(ep, sc["장소"], sc["시간"]); sc["점검"] = mc
        if mc["첫장"] != "통과":
            sc["판정"] = "빠짐"; sc["원인"] = "첫 장 점검 " + (mc.get("까닭") or mc["첫장"]); log(f"{sc['장소']} {sc['시간']}: {sc['원인']} — 뺌"); continue
        rn = scene_rn(ep, sc["장소"], sc["시간"]); op = os.path.join(P()["주문"], rn + ".json")
        od = _load(op, {}) or {}; ol = od.get("주문", od) if isinstance(od, dict) else od
        if not isinstance(ol, list) or not ol: sc["판정"] = "빠짐"; sc["원인"] = f"주문서 없음 {rn}"; continue
        if os.path.getmtime(op) < st["시작초"] - 1 and not os.environ.get("JJ_세트일괄_가짜찍기"):
            log(f"주의: {rn} 주문서가 이번 찍기 전 것(세트찍기가 주문을 안 씀?) — 그대로 씀")
        ok_ang = {cid for cid, v in mc["각도"].items() if v["통과"]}
        skip = sorted(cid for cid, v in mc["각도"].items() if not v["통과"])
        sc["점검빠진각도"] = {cid: mc["각도"][cid]["걸림"] for cid in skip}
        tag = f"{ep}_{sc['장소']}_{sc['시간']}"
        n = 0
        for o in first_only(ol):
            cid = _cid_of(o)
            if cid is None or cid not in ok_ang: continue
            s = float((o.get("색밑그림") or {}).get("세기") or 0)
            orders.append(dict(o, 걸음=SET_STEPS, _일괄={"장면": k, "각도": cid, "세기": s, "폴더": f"입체/세트/{tag}", "차수": 0})); n += 1
            sc["각도"].setdefault(cid, {"그림": [], "판정": None})
        sc["주문"] = n
    if not orders:
        st["단계"] = "끝"; st["끝난때"] = now(); save_state(st); finish(st, "그릴 장면 없음"); return 1
    # 3. 그리기 — 첫 장 먼저
    st["주문수"] = len(orders); _dump(os.path.join(sdir(bid), "전체주문.json"), {"회차": R, "주문": orders})
    g0 = orders[0]["_일괄"]   # 첫 장면 첫 각도의 가장 낮은 세기
    first = min((o for o in orders if o["_일괄"]["장면"] == g0["장면"] and o["_일괄"]["각도"] == g0["각도"]), key=lambda o: o["_일괄"]["세기"])
    st["첫그림"] = first["id"]
    _dump(os.path.join(P()["주문"], R + ".json"), {"회차": R, "설명": f"세트 일괄 {bid} — 첫 장만(통과하면 나머지를 같은 회차에)", "주문": [first]})
    st["요청"] += put_requests([(f"9_{R}", {"작업": "그리기", "회차": R, "단계": "완성"}),
                               (f"9_세트일괄판정_{bid}_첫장", {"작업": "실행", "파일": "세트일괄", "인자": ["판정", bid, "첫장"]})])
    st["단계"] = "첫그림"; save_state(st); write_summary(st)
    log(f"묶음 {bid}: 찍기 {st['찍기초']}초 · 그릴 장면 {sum(1 for s in st['장면'].values() if s.get('주문'))} · 주문 {len(orders)}장 · 첫 장 {first['id']} 그리기 요청")
    return 0


# ───────────────────────── 4. 판정 ─────────────────────────
def color_drift(painted, base, n=256):
    import numpy as np
    from PIL import Image
    import 중간점검 as M
    a = Image.open(painted).convert("RGB"); b = Image.open(base).convert("RGB")
    W = n; H = max(1, round(n * b.size[1] / b.size[0]))
    la = M.rgb2lab(np.asarray(a.resize((W, H), Image.BILINEAR))); lb = M.rgb2lab(np.asarray(b.resize((W, H), Image.BILINEAR)))
    return round(float(M.de00(la, lb).mean()), 2)


def judge_one(o, png):
    import 같은카메라검사 as C
    g = o["_일괄"]; folder = os.path.join(P()["art"], g["폴더"].replace("/", os.sep))
    r = {"id": o["id"], "그림": png, "세기": g["세기"], "차수": g["차수"], "각도": g["각도"]}
    if not os.path.exists(png): r.update(그려짐=False, 통과=False, 걸림=["안 그려짐"]); return r
    try:
        b = C.background(folder, g["각도"], png, DIST, NEED)
        r.update(그려짐=True, 선따름=b["세트선따름"], 통과=bool(b["통과"]), 걸림=b["걸림"])
    except Exception as e: r.update(그려짐=True, 통과=False, 걸림=[f"선따름 못 잼 {type(e).__name__} {e}"])
    try: r["색이탈"] = color_drift(png, os.path.join(folder, g["각도"] + "_셀.png"))
    except Exception: r["색이탈"] = None
    side = _load(png[:-4] + ".json", {}) or {}
    r["걸린초"] = side.get("걸린초"); r["배경조건"] = side.get("배경조건"); r["색밑그림적용"] = side.get("색밑그림")
    return r


def _round_name(st, k): return st["회차"] if k <= 1 else f"{st['회차']}_다시{k - 1}"


def _orders_of(st, rn):
    d = _load(os.path.join(P()["주문"], rn + ".json"), {}) or {}
    return d.get("주문", []) if isinstance(d, dict) else d


def judge_round(st, rn):
    out = os.path.join(P()["결과"], rn, "완성"); res = []
    for o in _orders_of(st, rn):
        if "_일괄" not in o: continue
        r = judge_one(o, os.path.join(out, o["id"] + ".png")); r["회차"] = rn; res.append(r)
        st["그림"][o["id"]] = r
        sc = st["장면"][o["_일괄"]["장면"]]; ang = sc["각도"].setdefault(o["_일괄"]["각도"], {"그림": [], "판정": None})
        if o["id"] not in ang["그림"]: ang["그림"].append(o["id"])
    return res


def angle_status(st):
    """각도마다 통과 여부·채택 그림 갱신 → 미달 각도 [(장면키, 각도)]."""
    bad = []
    for k, sc in st["장면"].items():
        for cid, ang in (sc.get("각도") or {}).items():
            rs = [st["그림"][i] for i in ang["그림"] if i in st["그림"]]
            ok = [r for r in rs if r.get("통과")]
            if ok:
                best = max(ok, key=lambda r: (r["세기"], r.get("선따름") or 0))
                ang.update(판정="통과", 채택=best["id"], 채택세기=best["세기"], 선따름=best.get("선따름"))
            elif rs and all(not r.get("그려짐") for r in rs):
                ang.update(판정="안 그려짐", 채택=None)
            elif rs:
                top = max((r for r in rs if r.get("선따름") is not None), key=lambda r: r["선따름"], default=None)
                ang.update(판정="미달", 채택=None, 선따름=(top or {}).get("선따름")); bad.append((k, cid))
    return bad


def _missing(res): return [r for r in res if not r.get("그려짐")]


def _halted(rn): return os.path.exists(os.path.join(P()["보류"], f"멈춤_{rn}.json"))


def cmd_judge(a):
    bid, which = a[1], (a[2] if len(a) > 2 else "1")
    st = load_state(bid)
    if not st: log(f"묶음 {bid} 상태 없음"); return 2
    if st.get("단계") == "끝": log(f"묶음 {bid} 이미 끝"); return 0
    R = st["회차"]
    if which == "첫장":
        full = (_load(os.path.join(sdir(bid), "전체주문.json"), {}) or {}).get("주문", [])
        res = judge_round(st, R); r = st["그림"].get(st["첫그림"]) or {}
        if not r.get("그려짐"):
            n = st["그리기재시도"].get(R + "_첫장", 0)
            if n < 1 and not _halted(R):
                st["그리기재시도"][R + "_첫장"] = n + 1
                st["요청"] += put_requests([(f"9_{R}_첫장다시", {"작업": "그리기", "회차": R, "단계": "완성"}),
                                           (f"9_세트일괄판정_{bid}_첫장다시", {"작업": "실행", "파일": "세트일괄", "인자": ["판정", bid, "첫장"]})])
                save_state(st); log("첫 그림이 안 그려짐 — 한 번 다시 넣음"); return 0
            st["단계"] = "끝"; st["끝난때"] = now(); save_state(st); finish(st, "첫 그림이 안 그려짐(그림 프로그램·painter 기록을 볼 것)"); return 1
        cond = r.get("배경조건") or []
        sane = ("윤곽" in cond) and r.get("색밑그림적용") is not None
        if not sane or not r.get("통과"):
            why = [] if sane else [f"조건이 안 걸림(배경조건 {cond}, 색밑그림 {r.get('색밑그림적용')})"]
            why += [] if r.get("통과") else [f"선따름 {r.get('선따름')} < {NEED}"]
            st["단계"] = "끝"; st["끝난때"] = now(); angle_status(st); save_state(st)
            finish(st, "첫 그림 탈락 — 전체 보류: " + "; ".join(why)); return 1
        _dump(os.path.join(P()["주문"], R + ".json"), {"회차": R, "설명": f"세트 일괄 {bid} — 통과 장면 전부(첫 장은 이미 그려 건너뜀)", "주문": full})
        items = [(f"9_{R}_전체", {"작업": "그리기", "회차": R, "단계": "완성"}),
                 (f"9_세트일괄판정_{bid}_1", {"작업": "실행", "파일": "세트일괄", "인자": ["판정", bid, "1"]})]
        if st["옵션"].get("속도시험"):
            items.append((f"9_세트일괄속도시험_{bid}", {"작업": "실행", "파일": "세트일괄", "인자": ["속도시험", bid]}))
        st["요청"] += put_requests(items); st["단계"] = "그리기"; save_state(st); write_summary(st)
        log(f"첫 그림 통과(선따름 {r.get('선따름')}, {r.get('걸린초')}초) — 나머지 {len(full) - 1}장 그리기 요청"); return 0
    k = int(which); rn = _round_name(st, k)
    res = judge_round(st, rn); miss = _missing(res)
    if miss and not _halted(rn) and st["그리기재시도"].get(rn, 0) < 1:
        st["그리기재시도"][rn] = st["그리기재시도"].get(rn, 0) + 1
        st["요청"] += put_requests([(f"9_{rn}_빠진장", {"작업": "그리기", "회차": rn, "단계": "완성"}),
                                   (f"9_세트일괄판정_{bid}_{k}_빠진장", {"작업": "실행", "파일": "세트일괄", "인자": ["판정", bid, str(k)]})])
        save_state(st); write_summary(st); log(f"판정 {k}: 안 그려진 {len(miss)}장 — 한 번 다시 넣음"); return 0
    bad = angle_status(st)
    log(f"판정 {k}({rn}): {len(res)}장 · 통과 {sum(1 for r in res if r.get('통과'))} · 안 그려짐 {len(miss)} · 미달 각도 {len(bad)}")
    if bad and k - 1 < len(LADDER):
        s = LADDER[k - 1]; nrn = _round_name(st, k + 1); new = []
        full = (_load(os.path.join(sdir(bid), "전체주문.json"), {}) or {}).get("주문", [])
        for sk, cid in bad:
            src = [o for o in full if o["_일괄"]["장면"] == sk and o["_일괄"]["각도"] == cid]
            if not src: continue
            o = dict(min(src, key=lambda o: o["_일괄"]["세기"]))
            base = re.sub(r"-칠\d+$", "", o["id"])
            o["id"] = f"{base}-다시{k}-칠{int(round(s * 100)):02d}"
            o["씨앗"] = int(o.get("씨앗") or 0) + 7919 * k
            o["색밑그림"] = dict(o.get("색밑그림") or {}, 세기=s)
            o["_일괄"] = dict(o["_일괄"], 세기=s, 차수=k)
            o["장면"] = f"{o.get('장면', '')} · 선따름 미달 다시 {k}차(세기 {s})"
            new.append(o)
        if new:
            _dump(os.path.join(P()["주문"], nrn + ".json"), {"회차": nrn, "설명": f"세트 일괄 {bid} 다시 {k}차 — 선따름 {NEED} 미달 각도, 세기 {s}", "주문": new})
            st["다시"][str(k)] = {"회차": nrn, "세기": s, "장수": len(new), "각도": [f"{sk.replace('|', ' ')} {cid}" for sk, cid in bad]}
            st["요청"] += put_requests([(f"9_{nrn}", {"작업": "그리기", "회차": nrn, "단계": "완성"}),
                                       (f"9_세트일괄판정_{bid}_{k + 1}", {"작업": "실행", "파일": "세트일괄", "인자": ["판정", bid, str(k + 1)]})])
            st["단계"] = f"다시{k}"; save_state(st); write_summary(st); return 0
    st["단계"] = "끝"; st["끝난때"] = now(); save_state(st); finish(st); return 0


# ───────────────────────── 5. 요약표 ─────────────────────────
def summarize(st):
    rows = []
    for k, sc in st["장면"].items():
        angs = sc.get("각도") or {}
        imgs = [st["그림"][i] for a in angs.values() for i in a.get("그림", []) if i in st["그림"]]
        drawn = [r for r in imgs if r.get("그려짐")]
        dsec = round(sum(float(r.get("걸린초") or 0) for r in drawn), 1)
        ok = [c for c, a in angs.items() if a.get("판정") == "통과"]
        bad = [c for c, a in angs.items() if a.get("판정") == "미달"]
        miss = [c for c, a in angs.items() if a.get("판정") == "안 그려짐"]
        mc = sc.get("점검") or {}
        cause = sc.get("원인")
        if not cause:
            cs = [f"{c.rsplit('_', 1)[-1]} 선따름 {angs[c].get('선따름')}" for c in bad] + [f"{c.rsplit('_', 1)[-1]} 안 그려짐" for c in miss]
            cs += [f"{c.rsplit('_', 1)[-1]} 점검 탈락({'; '.join(w)[:60]})" for c, w in (sc.get("점검빠진각도") or {}).items()]
            cause = " · ".join(cs) or "-"
        verdict = sc.get("판정") or ("진행 중" if any(a.get("판정") is None for a in angs.values()) else
                                     "통과" if angs and len(ok) == len(angs) and not sc.get("점검빠진각도") else
                                     "탈락" if not ok else "일부")
        sv = sc.get("찍기") or {}
        rows.append({"장소": sc["장소"], "시간": sc["시간"], "찍기": sv.get("찍기"), "찍기초": sv.get("초"), "첫장점검": mc.get("첫장"),
                     "각도": len(mc.get("각도") or {}), "그릴각도": len(angs), "주문장수": sc.get("주문", 0),
                     "그린장수": len(drawn), "다시그린장수": sum(1 for r in drawn if r.get("차수")), "그리기초": dsec,
                     "통과각도": len(ok), "판정": verdict, "원인": cause,
                     "채택": {c: a.get("채택") for c, a in angs.items() if a.get("채택")}, "흡수": sc.get("흡수")})
    drawn = [r for r in st["그림"].values() if r.get("그려짐")]
    secs = [float(r["걸린초"]) for r in drawn if r.get("걸린초")]
    tot = {"장면": len(rows), "통과": sum(r["판정"] == "통과" for r in rows), "일부": sum(r["판정"] == "일부" for r in rows),
           "탈락": sum(r["판정"] == "탈락" for r in rows), "빠짐": sum(r["판정"] == "빠짐" for r in rows),
           "그린장수": len(drawn), "그리기초": round(sum(secs), 1), "장당평균초": round(statistics.mean(secs), 1) if secs else None,
           "장당중앙초": round(statistics.median(secs), 1) if secs else None, "찍기초": st.get("찍기초"),
           "선따름통과장": sum(1 for r in drawn if r.get("통과")),
           "걸린시간_시작부터초": round(time.time() - float(st.get("시작초", time.time())), 0)}
    return rows, tot


def write_summary(st, note=None):
    rows, tot = summarize(st)
    J = {"묶음": st["묶음"], "회차": st["회차"], "단계": st.get("단계"), "시작": st.get("시작"), "끝난때": st.get("끝난때"),
         "기준": {"선따름": NEED, "거리": DIST, "첫세기": FIRST, "다시세기": list(LADDER)}, "합계": tot, "장면": rows, "다시": st.get("다시"),
         "속도시험": st.get("속도시험"), "알림": note,
         "그림": {i: {k: r.get(k) for k in ("회차", "그림", "세기", "차수", "선따름", "색이탈", "걸린초", "통과")} for i, r in st["그림"].items()}}
    base = os.path.join(P()["일괄"], st["묶음"])
    _dump(base + ".json", J)
    L = [f"# 세트 일괄 {st['묶음']} — {st.get('단계')}", "",
         f"회차 {st['회차']} · 시작 {st.get('시작')} · 끝 {st.get('끝난때') or '-'}", ""]
    if note: L += [f"알림: {note}", ""]
    L += [f"장면 {tot['장면']} = 통과 {tot['통과']} · 일부 {tot['일부']} · 탈락 {tot['탈락']} · 빠짐 {tot['빠짐']}", "",
          f"그린 장 {tot['그린장수']} · 그리기 {tot['그리기초']}초 · 장당 평균 {tot['장당평균초']}초 · 중앙 {tot['장당중앙초']}초 · 찍기 {tot['찍기초']}초", "",
          f"선따름 기준 {NEED}(거리 {DIST}화소) · 첫 그리기 세기 {FIRST} 한 장 · 미달 각도만 다시 세기 {' → '.join(map(str, LADDER))}", "",
          "| 장소 | 시간 | 찍기 | 찍기초 | 첫장 | 그릴 각도 | 주문 | 그린 장 | 다시 | 그리기초 | 통과 각도 | 판정 | 원인 |",
          "|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for r in rows:
        L.append(f"| {r['장소']} | {r['시간']} | {r['찍기'] or '-'} | {r['찍기초'] if r['찍기초'] is not None else '-'} | {r['첫장점검'] or '-'} | "
                 f"{r['그릴각도']} | {r['주문장수']} | {r['그린장수']} | {r['다시그린장수']} | {r['그리기초']} | {r['통과각도']}/{r['그릴각도']} | "
                 f"{r['판정']} | {str(r['원인']).replace('|', '/')} |")
    sp = st.get("속도시험")
    if sp and sp.get("표"):
        L += ["", "## 속도 시험", "", "| 방식 | 크기 | 걸음 | 장당 실행초 | 빨라짐 | 선따름 평균 | 선따름 최저 | 색 이탈 | 기준 대비 색 차 | 판정 |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
        for v in sp["표"]:
            L.append(f"| {v['방식']} | {v['크기']} | {v['걸음']} | {v['장당실행초']} | {v['빨라짐']} | {v['선따름평균']} | {v['선따름최저']} | {v['색이탈']} | {v['기준대비색차']} | {v['판정']} |")
        L += ["", f"자세히: {sp.get('표파일')}"]
    L += ["", f"자세한 값: {base}.json"]
    md = "\n".join(L) + "\n"
    with open(base + ".md", "w", encoding="utf-8") as f: f.write(md)
    shutil.copyfile(base + ".json", os.path.join(P()["기록"], "세트일괄_최근.json"))
    shutil.copyfile(base + ".md", os.path.join(P()["기록"], "세트일괄_최근.md"))
    return J


def not_before(t=None):
    """텔레그램은 아침 8시 이후만 — 8시 전이면 그날 08:00, 아니면 지금."""
    lt = time.localtime(t or time.time())
    if lt.tm_hour < 8: return time.strftime("%Y-%m-%d 08:00:00", lt)
    return time.strftime("%Y-%m-%d %H:%M:%S", lt)


def finish(st, note=None):
    J = write_summary(st, note); tot = J["합계"]
    causes = {}
    for r in J["장면"]:
        if r["판정"] in ("탈락", "일부", "빠짐"):
            c = re.sub(r"[0-9.]+", "", str(r["원인"]).split(" · ")[0]).strip()[:40]; causes[c] = causes.get(c, 0) + 1
    top = sorted(causes.items(), key=lambda x: -x[1])[:3]
    lines = [f"세트 일괄 {st['묶음']} 끝",
             f"장면 {tot['장면']}: 통과 {tot['통과']} · 일부 {tot['일부']} · 탈락 {tot['탈락']} · 빠짐 {tot['빠짐']}",
             f"그림 {tot['그린장수']}장 · {round((tot['그리기초'] or 0) / 60)}분 · 장당 {tot['장당중앙초']}초(중앙)"]
    if top: lines.append("원인: " + " / ".join(f"{c} {n}" for c, n in top))
    if note: lines.append(note[:80])
    sp = st.get("속도시험") or {}
    best = next((v for v in sp.get("표") or [] if v.get("판정") == "쓸 만함" and v["방식"] != "기준"), None)
    if best: lines.append(f"속도: {best['방식']} 장당 {best['장당실행초']}초({best['빨라짐']}) 품질 유지")
    lines.append(f"표: {os.path.join(P()['일괄'], st['묶음'])}.md")
    _dump(os.path.join(P()["알림"], f"세트일괄_{st['묶음']}.json"),
          {"종류": "세트일괄", "보낼때이후": not_before(), "만든때": now(), "글": "\n".join(lines)})
    cur = _load(P()["지금"], {}) or {}
    if cur.get("묶음") == st["묶음"]:
        try: os.remove(P()["지금"])
        except OSError: pass
    log(f"묶음 {st['묶음']} 끝 — " + " · ".join(lines[1:3]))


def cmd_status(a):
    cur = _load(P()["지금"], {}) or {}
    bid = (a[1] if len(a) > 1 else None) or cur.get("묶음")
    if not bid:
        p = os.path.join(P()["기록"], "세트일괄_최근.md")
        print(open(p, encoding="utf-8").read() if os.path.exists(p) else "묶음 없음"); return 0
    st = load_state(bid)
    if not st: print("상태 없음", bid); return 2
    rows, tot = summarize(st)
    print(f"묶음 {bid} 단계 {st.get('단계')} · 그린 {tot['그린장수']}장")
    for r in rows: print(f"  {r['장소']} {r['시간']}: {r['판정']} 그린 {r['그린장수']}/{r['주문장수']} · {r['원인']}")
    return 0


# ───────────────────────── 속도 시험 ─────────────────────────
class GamePause(Exception): pass


def _r32(v): return max(256, int(round(v / 32.0)) * 32)


def pick_test_orders(full, n):
    """장면·각도가 겹치지 않게 고르고 세기를 번갈아(0.35·0.5)."""
    seen, out = set(), []
    for o in full:
        g = o["_일괄"]; k = (g["장면"], g["각도"])
        if k in seen: continue
        steps_ = (FIRST,) + tuple(LADDER)
        want = steps_[len(out) % len(steps_)]
        if abs(g["세기"] - want) > 1e-6:
            alt = next((x for x in full if x["_일괄"]["장면"] == g["장면"] and x["_일괄"]["각도"] == g["각도"] and abs(x["_일괄"]["세기"] - want) < 1e-6), None)
            if alt is None:   # 고침 2026-12-01: 전체주문에는 이제 0.35 만 있음 — 같은 주문의 세기만 바꿔 시험
                alt = dict(o, id=re.sub(r"-칠\d+$", "", o["id"]) + f"-칠{int(round(want * 100)):02d}",
                           색밑그림=dict(o.get("색밑그림") or {}, 세기=want), _일괄=dict(g, 세기=want))
            o = alt
        seen.add(k); out.append(o)
        if len(out) >= n: break
    return out


def variants(o, pct):
    w, h = (list(o.get("크기") or [1152, 864]) + [864])[:2]
    sw, sh = _r32(w * pct / 100.0), _r32(h * pct / 100.0)
    return [("기준", {}, (w, h), 28), ("작게", {"크기": [sw, sh]}, (sw, sh), 28),
            ("걸음20", {"_걸음": 20}, (w, h), 20), ("작게20", {"크기": [sw, sh], "_걸음": 20}, (sw, sh), 20)]


def _esrgan():
    try:
        import 작은확대 as U
        if not os.path.exists(U.MODEL): return None
        import spandrel, torch
        dev = torch.device("cuda") if torch.cuda.is_available() else torch.device("cpu")
        m = spandrel.ModelLoader().load_from_file(U.MODEL).model.eval().to(dev)
        return lambda arr: U.up4(m, arr, dev)
    except Exception as e:
        log(f"확대 모델 못 씀 — 란초스만 {type(e).__name__} {str(e)[:80]}"); return None


def cmd_speed(a):
    bid = a[1]; st = load_state(bid)
    if not st: log(f"묶음 {bid} 상태 없음"); return 2
    pct = int(_arg(a, "--작게", 77)); n = int(_arg(a, "--장수", 4))
    d = sdir(bid); sp_state = os.path.join(d, "속도시험_상태.json"); ss = _load(sp_state, {}) or {}
    if gaming():
        k = int(ss.get("미룸", 0))
        if k < 3:
            ss["미룸"] = k + 1; _dump(sp_state, ss)
            put_requests([(f"9_세트일괄속도시험_{bid}", {"작업": "실행", "파일": "세트일괄", "인자": ["속도시험", bid, "--작게", str(pct), "--장수", str(n)]})])
            log("속도시험: 게임 중 — 뒤로 미룸"); return 0
        log("속도시험: 게임 중이 길어 그만둠"); return 0
    full = (_load(os.path.join(d, "전체주문.json"), {}) or {}).get("주문", [])
    picks = pick_test_orders(full, n)
    if not picks: log("속도시험: 고를 주문 없음"); return 2
    TR = f"{st['화']}_속도시험{bid}"; orders = []; meta = {}
    for o in picks:
        for name, ov, size, steps in variants(o, pct):
            # 빠른판(8걸음 학습 파일)은 painter 가 걸음을 덮어쓰므로 이 시험에서는 끔 — 빠른판 비교는 도구\빠른그리기시험.py 몫
            x = dict(o, **ov, 빠른판=False); x["id"] = f"{o['id']}-{name}"; x["_시험"] = {"방식": name, "원본": o["id"], "원래크기": list((o.get("크기") or [1152, 864])[:2])}
            if "_걸음" not in ov: x.pop("_걸음", None)
            x.pop("걸음", None)   # 묶음 주문의 걸음(SET_STEPS)을 빼야 「기준」·「작게」가 규격서 단계 걸음(28)으로 그려짐 — 시험 걸음은 「_걸음」만
            orders.append(x); meta[x["id"]] = {"방식": name, "크기": f"{size[0]}×{size[1]}", "걸음": steps, "원본": o["id"]}
    _dump(os.path.join(P()["주문"], TR + ".json"), {"회차": TR, "설명": "속도 시험 — 모델·설정은 그대로, 크기·걸음만 시험 주문에서 바꿈", "주문": orders})
    times = ss.get("시간", {}); cur = {"id": None}
    import painter, comfy
    orig_wf, orig_run, orig_fetch = painter.workflow, comfy.run, painter.fetch_all

    def wf2(o, stage, R, lora):
        if gaming(): raise GamePause()
        w, p, ng = orig_wf(o, stage, R, lora)
        if o.get("_걸음"):
            for node in w.values():
                if isinstance(node.get("inputs"), dict) and "steps" in node["inputs"]: node["inputs"]["steps"] = int(o["_걸음"])
        cur["id"] = o["id"]; return w, p, ng

    def run2(wf, timeout=1800):
        t = time.time(); out = orig_run(wf, timeout)
        times.setdefault(cur["id"], []).append({"실행초": (getattr(comfy, "LAST", {}) or {}).get("실행초"), "벽시계초": round(time.time() - t, 1)})
        return out
    painter.workflow, comfy.run, painter.fetch_all = wf2, run2, (lambda: None)
    paused = False
    try:
        first = [x["id"] for x in orders if x["_시험"]["원본"] == picks[0]["id"]]
        painter.paint(TR, "완성", set(first))   # 첫 장(첫 주문의 네 방식)부터 — 하나라도 안 나오면 멈춤
        outdir = os.path.join(P()["결과"], TR, "완성")
        lost = [i for i in first if not os.path.exists(os.path.join(outdir, i + ".png"))]
        if lost: log(f"속도시험: 첫 주문에서 안 나온 방식 {lost} — 멈춤"); ss.update(시간=times, 멈춤="첫 장 실패"); _dump(sp_state, ss); return 1
        painter.paint(TR, "완성")
    except GamePause:
        paused = True
    finally:
        painter.workflow, comfy.run, painter.fetch_all = orig_wf, orig_run, orig_fetch
        ss["시간"] = times; _dump(sp_state, ss)
    if paused:
        k = int(ss.get("미룸", 0))
        if k < 3:
            ss["미룸"] = k + 1; _dump(sp_state, ss)
            put_requests([(f"9_세트일괄속도시험_{bid}", {"작업": "실행", "파일": "세트일괄", "인자": ["속도시험", bid, "--작게", str(pct), "--장수", str(n)]})])
        log("속도시험: 게임 중 — 그린 데까지 두고 뒤로 미룸"); return 0
    return speed_report(st, TR, orders, meta, times, pct)


def speed_report(st, TR, orders, meta, times, pct):
    import numpy as np
    from PIL import Image
    import 같은카메라검사 as C
    outdir = os.path.join(P()["결과"], TR, "완성"); d = sdir(st["묶음"])
    up = None; up_tried = False; rows = []
    for x in orders:
        m = meta[x["id"]]; png = os.path.join(outdir, x["id"] + ".png")
        if not os.path.exists(png): rows.append(dict(m, id=x["id"], 그려짐=False)); continue
        W0, H0 = x["_시험"]["원래크기"]; g = x["_일괄"]; folder = os.path.join(P()["art"], g["폴더"].replace("/", os.sep))
        cands = [("", png, 0.0)]
        im = Image.open(png).convert("RGB")
        if im.size != (W0, H0):
            t = time.time(); lz = png[:-4] + "_확대란초스.png"; im.resize((W0, H0), Image.LANCZOS).save(lz)
            cands = [("란초스", lz, round(time.time() - t, 2))]
            if not up_tried: up = _esrgan(); up_tried = True
            if up:
                t = time.time(); es = png[:-4] + "_확대모델.png"
                Image.fromarray(up(np.asarray(im))).resize((W0, H0), Image.LANCZOS).save(es); cands.append(("확대모델", es, round(time.time() - t, 2)))
        tl = times.get(x["id"]) or []
        ex = tl[0].get("실행초") if tl else None; wall = tl[0].get("벽시계초") if tl else None
        side = _load(png[:-4] + ".json", {}) or {}
        for upn, path, ups in cands:
            r = dict(m, id=x["id"], 원본=x["_시험"]["원본"], 확대=upn or "-", 확대초=ups, 그려짐=True, 실행초=ex, 벽시계초=wall,
                     걸린초=side.get("걸린초"), 다시그림=len(tl) - 1 if tl else None, 그림=path)
            try: r["선따름"] = C.background(folder, g["각도"], path, DIST, NEED)["세트선따름"]
            except Exception as e: r["선따름"] = None; r["잼오류"] = str(e)[:80]
            try: r["색이탈"] = color_drift(path, os.path.join(folder, g["각도"] + "_셀.png"))
            except Exception: r["색이탈"] = None
            rows.append(r)
    base = {r["원본"]: r["그림"] for r in rows if r.get("그려짐") and r["방식"] == "기준"}
    for r in rows:
        if r.get("그려짐") and r["원본"] in base:
            try: r["기준대비색차"] = 0.0 if r["방식"] == "기준" else color_drift(r["그림"], base[r["원본"]])
            except Exception: r["기준대비색차"] = None
    groups = {}
    for r in rows:
        if r.get("그려짐"): groups.setdefault((r["방식"], r["확대"]), []).append(r)

    def med(v):
        v = [x for x in v if x is not None]; return round(statistics.median(v), 1) if v else None

    def mean(v):
        v = [x for x in v if x is not None]; return round(statistics.mean(v), 3) if v else None
    b = groups.get(("기준", "-"), [])
    bsec = med([r["실행초"] or r["걸린초"] for r in b]); bline = mean([r["선따름"] for r in b]); bcol = mean([r["색이탈"] for r in b])
    table = []
    order = [("기준", "-"), ("작게", "란초스"), ("작게", "확대모델"), ("걸음20", "-"), ("작게20", "란초스"), ("작게20", "확대모델")]
    for kk in order:
        g = groups.get(kk)
        if not g: continue
        sec = med([(r["실행초"] or r["걸린초"] or 0) + (r["확대초"] or 0) for r in g])
        ln = mean([r["선따름"] for r in g]); lmin = min((r["선따름"] for r in g if r["선따름"] is not None), default=None)
        col = mean([r["색이탈"] for r in g]); dcol = mean([r.get("기준대비색차") for r in g])
        bmin = min((r["선따름"] for r in b if r["선따름"] is not None), default=None)
        floor_ok = (lmin or 0) >= NEED or (bmin is not None and bmin < NEED)   # 기준부터 미달이면 바닥선 대신 기준과의 차만 봄
        ok = (kk[0] == "기준") or (ln is not None and bline is not None and ln >= bline - 0.03 and floor_ok
                                    and col is not None and bcol is not None and col <= bcol + 2.0)
        table.append({"방식": kk[0] + ("" if kk[1] == "-" else f"+{kk[1]}"), "크기": g[0]["크기"], "걸음": g[0]["걸음"], "장수": len(g),
                      "장당실행초": sec, "빨라짐": (f"{round((1 - sec / bsec) * 100)}%" if sec and bsec else "-"),
                      "선따름평균": ln, "선따름최저": lmin, "색이탈": col, "기준대비색차": dcol,
                      "판정": "기준" if kk[0] == "기준" else ("쓸 만함" if ok else "품질 떨어짐")})
    sheet = os.path.join(d, "속도시험_모음표.png")
    try: contact_sheet(rows, sheet)
    except Exception as e: log(f"모음표 못 만듦 {e}")
    full_n = st.get("주문수") or 0
    J = {"묶음": st["묶음"], "회차": TR, "작게비율": pct, "기준": {"장당실행초": bsec, "참고_대표측정_완성832x1216_28걸음": {"평균": 46.6, "중앙": 36.3}},
         "표": table, "장": rows, "모음표": sheet,
         "본묶음_어림": {t["방식"]: round((t["장당실행초"] or 0) * full_n / 60, 1) for t in table} if full_n else None,
         "판정기준": f"선따름 평균 ≥ 기준−0.03 · 최저 ≥ {NEED} · 색 이탈 ≤ 기준+2.0 이면 「쓸 만함」"}
    jp = os.path.join(d, "속도시험.json"); _dump(jp, J)
    L = [f"# 속도 시험 {st['묶음']}", "", f"회차 {TR} · 작게 {pct}% · 시험 주문 {len(orders)}건(원본 {len(base) or '?'}건 × 4가지)", "",
         "| 방식 | 크기 | 걸음 | 장수 | 장당 실행초 | 빨라짐 | 선따름 평균 | 선따름 최저 | 색 이탈 | 기준 대비 색 차 | 판정 |",
         "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for t in table:
        L.append(f"| {t['방식']} | {t['크기']} | {t['걸음']} | {t['장수']} | {t['장당실행초']} | {t['빨라짐']} | {t['선따름평균']} | {t['선따름최저']} | {t['색이탈']} | {t['기준대비색차']} | {t['판정']} |")
    if J["본묶음_어림"]: L += ["", f"본 묶음 {full_n}장 어림(분): " + " · ".join(f"{k} {v}" for k, v in J["본묶음_어림"].items())]
    L += ["", J["판정기준"], "", f"모음표(줄 = 원본 주문, 칸 = 기준·작게·걸음20·작게20): {sheet}", "", "장당 실행초는 그림 프로그램 기록의 실행 시간(줄 기다림 뺌) 중앙값 + 확대 초."]
    with open(os.path.join(d, "속도시험.md"), "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
    st = load_state(st["묶음"]) or st
    st["속도시험"] = {"표": table, "표파일": os.path.join(d, "속도시험.md"), "모음표": sheet}
    save_state(st)
    if st.get("단계") == "끝": write_summary(st)
    log("속도시험 끝: " + " · ".join(f"{t['방식']} {t['장당실행초']}초 선따름 {t['선따름평균']} {t['판정']}" for t in table))
    return 0


def contact_sheet(rows, out, tw=288):
    from PIL import Image
    src = {}
    for r in rows:
        if r.get("그려짐") and r["확대"] in ("-", "란초스"): src.setdefault(r["원본"], {})[r["방식"]] = r["그림"]
    cols = ["기준", "작게", "걸음20", "작게20"]
    if not src: return None
    th = int(tw * 0.75); pad = 6
    sheet = Image.new("RGB", (len(cols) * (tw + pad) + pad, len(src) * (th + pad) + pad), (255, 255, 255))
    for i, (k, v) in enumerate(src.items()):
        for j, c in enumerate(cols):
            if c in v:
                im = Image.open(v[c]).convert("RGB"); im.thumbnail((tw, th))
                sheet.paste(im, (pad + j * (tw + pad), pad + i * (th + pad)))
    sheet.save(out); return out


# ───────────────────────── 자체 검사 ─────────────────────────
def selftest():
    import tempfile
    import numpy as np
    from PIL import Image
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="세트일괄_"); old = dict(os.environ)
    os.environ.update(JJ_ART=d, JJ_세트일괄_가짜찍기="1", JJ_세트일괄_게임="0")
    try:
        for pl, ts in (("식탁", ["낮", "밤"]), ("부동산앞", ["낮"]), ("현관", ["낮"])):
            _dump(os.path.join(d, "세트", f"s01L_{pl}.json"), {"방": {"가로": 5}, "시간대": ts})
        os.makedirs(os.path.join(d, "요청", "끝"), exist_ok=True); os.makedirs(os.path.join(d, "보류"), exist_ok=True)
        _dump(os.path.join(d, "보류", "9_s01L_세트부동산앞낮.json"), {"작업": "그리기", "회차": "s01L_세트부동산앞낮", "단계": "완성"})
        _dump(os.path.join(d, "보류", "2_세트찍기_부동산앞.json"), {"작업": "실행", "파일": "세트찍기", "인자": ["부동산앞", "낮"]})
        _dump(os.path.join(d, "보류", "멈춤_다른회차.json"), {"회차": "다른"})
        _dump(os.path.join(d, "요청", "3_다른일.json"), {"작업": "그리기", "회차": "고정시험"})
        os.environ["JJ_세트일괄_가짜잘림"] = "현관_0"      # 현관 첫 장 가장자리 잘림 → 장면 빠짐
        drawn = {"n": 0}

        def fake_painter(rn):
            """그리기: 짝수 번째 「중간」 각도의 세기 0.5 는 선을 잃은 그림(미달), 「가까이」 는 처음엔 모두 미달 → 다시 1차에서 통과."""
            od = _load(os.path.join(d, "주문", rn + ".json"), {})
            out = os.path.join(d, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
            for o in od.get("주문", []):
                dst = os.path.join(out, o["id"] + ".png")
                if os.path.exists(dst): continue
                g = o["_일괄"]; cel = os.path.join(d, g["폴더"].replace("/", os.sep), g["각도"] + "_셀.png")
                lose = (g["각도"].endswith("가까이") and g["차수"] == 0) or (g["각도"].endswith("중간") and g["세기"] == 0.5)
                if lose: Image.fromarray(np.full((144, 192, 3), 180, np.uint8)).save(dst)
                else: shutil.copyfile(cel, dst)
                _dump(dst[:-4] + ".json", {"걸린초": 30.0 + drawn["n"] % 5, "배경조건": ["깊이", "윤곽"], "색밑그림": g["세기"]})
                drawn["n"] += 1

        def pump(limit=30):
            """요청 처리기 흉내: 수정 시각 순으로 하나씩."""
            ran = []
            for _ in range(limit):
                q = sorted((p for p in glob.glob(os.path.join(d, "요청", "*.json"))), key=os.path.getmtime)
                if not q: break
                p = q[0]; j = _load(p); shutil.move(p, os.path.join(d, "요청", "끝", os.path.basename(p)))
                ran.append(os.path.basename(p)[:-5])
                if j.get("작업") == "그리기" and j.get("회차", "").startswith("s01L_세트일괄"): fake_painter(j["회차"])
                elif j.get("작업") == "실행" and j.get("파일") == "세트일괄":
                    if j["인자"][0] == "속도시험": continue   # 그림 프로그램이 없어 여기서는 건너뜀(표 만들기는 아래에서 따로)
                    main(j["인자"])
            return ran

        code = main([])
        st = load_state((_load(P()["지금"]) or {}).get("묶음"))
        must(code == 0 and st and st["단계"] == "첫그림", f"시작 → 첫그림 단계 (코드 {code})")
        must(not os.path.exists(os.path.join(d, "보류", "9_s01L_세트부동산앞낮.json")) and
             os.path.exists(os.path.join(d, "보류", "세트일괄_흡수", st["묶음"], "2_세트찍기_부동산앞.json")), "보류의 부동산앞 두 요청을 흡수해 옮김")
        must(os.path.exists(os.path.join(d, "보류", "멈춤_다른회차.json")) and os.path.exists(os.path.join(d, "요청", "3_다른일.json")), "다른 요청·멈춤 파일은 그대로")
        must(st["장면"]["현관|낮"]["판정"] == "빠짐" and "첫 장" in st["장면"]["현관|낮"]["원인"], f"현관 첫 장 잘림 → 빠짐 ({st['장면']['현관|낮'].get('원인')})")
        must(len(_orders_of(st, st["회차"])) == 1, "첫 장만 먼저 주문")
        full0 = (_load(os.path.join(sdir(st["묶음"]), "전체주문.json")) or {})["주문"]
        must(full0 and all(o["_일괄"]["세기"] == FIRST for o in full0) and len(full0) == len({(o["_일괄"]["장면"], o["_일괄"]["각도"]) for o in full0}),
             f"전체 주문은 각도마다 세기 0.35 한 장만({len(full0)}장, 0.5 는 안 그림)")
        must(all(o.get("걸음") == SET_STEPS == 20 for o in full0), f"묶음 주문마다 걸음 {SET_STEPS}(세트·배경 — 크기는 그대로)")
        must(st["옵션"].get("속도시험") is False and (NEED, DIST) == _bg_limits(), "효6: 속도시험은 기본 끔(--속도시험 일 때만) · 정8: 선따름 기준은 합격선에서 읽음")
        must(main([]) == 0 and "끝나지 않은 묶음" in open(P()["글"], encoding="utf-8").read(), "끝나지 않은 묶음이 있으면 새로 시작 안 함")
        os.remove(os.path.join(d, "요청", "3_다른일.json"))
        ran = pump()
        st = load_state(st["묶음"])
        must(st["단계"] == "끝", f"요청 흐름 끝까지: {ran}")
        must(any("다시1" in r for r in ran) and not any("다시2" in r for r in ran) and st["다시"]["1"]["세기"] == 0.5, "가까이 각도만 다시 1차(세기 0.5)에서 통과 → 2차 없음")
        rows, tot = summarize(st)
        sik = next(r for r in rows if r["장소"] == "식탁" and r["시간"] == "낮")
        must(sik["판정"] == "통과" and sik["통과각도"] == 3 and sik["다시그린장수"] == 1, f"식탁 낮: 통과 3/3·다시 1장 ({sik})")
        mid = st["장면"]["식탁|낮"]["각도"]["식탁_중간"]
        must(mid["채택세기"] == 0.35, "중간 각도: 0.5 는 미달, 0.35 채택")
        ga = st["장면"]["식탁|낮"]["각도"]["식탁_가까이"]
        must(ga["채택"].endswith("다시1-칠50"), f"가까이 각도: 다시 1차(0.5) 그림 채택 {ga.get('채택')}")
        must(tot["그린장수"] == 12, f"그린 장 = 각도 9 × 0.35 한 장 + 미달 가까이 3장 다시 = 12 (고치기 전에는 0.35·0.5 를 다 그려 21) → {tot['그린장수']}")
        bp = os.path.join(d, "기록", "세트일괄", st["묶음"])
        must(os.path.exists(bp + ".json") and os.path.exists(bp + ".md") and os.path.exists(os.path.join(d, "기록", "세트일괄_최근.md")), "요약표 json·md")
        al = _load(os.path.join(d, "알림대기", f"세트일괄_{st['묶음']}.json")) or _load(os.path.join(d, "기록", "알림대기", f"세트일괄_{st['묶음']}.json"))
        must(al and al["보낼때이후"] >= time.strftime("%Y-%m-%d 08:00:00") and len(al["글"].splitlines()) <= 7, "알림 대기 글(8시 이후·7줄 이내)")
        must(not_before(time.mktime(time.strptime("2026-12-02 03:10", "%Y-%m-%d %H:%M"))) == "2026-12-02 08:00:00"
             and not_before(time.mktime(time.strptime("2026-12-02 09:10", "%Y-%m-%d %H:%M"))) == "2026-12-02 09:10:00", "새벽 3시 → 08:00, 9시 → 그대로")
        # 가까이가 0.35 도 0.5(다시 1차)도 미달이면 더 그리지 않고 「일부」
        def fake_painter2(rn):
            od = _load(os.path.join(d, "주문", rn + ".json"), {}); out = os.path.join(d, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
            for o in od.get("주문", []):
                dst = os.path.join(out, o["id"] + ".png"); g = o["_일괄"]
                if os.path.exists(dst): continue
                if g["각도"].endswith("가까이"): Image.fromarray(np.full((144, 192, 3), 180, np.uint8)).save(dst)
                else: shutil.copyfile(os.path.join(d, g["폴더"].replace("/", os.sep), g["각도"] + "_셀.png"), dst)
                _dump(dst[:-4] + ".json", {"걸린초": 40.0, "배경조건": ["깊이", "윤곽"], "색밑그림": g["세기"]})
        os.environ["JJ_세트일괄_가짜잘림"] = ""
        main(["--장소", "부동산앞"]); ran = []
        for _ in range(30):
            q = sorted(glob.glob(os.path.join(d, "요청", "*.json")), key=os.path.getmtime)
            if not q: break
            p = q[0]; j = _load(p); shutil.move(p, os.path.join(d, "요청", "끝", os.path.basename(p))); ran.append(os.path.basename(p)[:-5])
            if j.get("작업") == "그리기": fake_painter2(j["회차"])
            elif j.get("파일") == "세트일괄" and j["인자"][0] != "속도시험": main(j["인자"])
        root = os.path.join(d, "기록", "세트일괄")
        st2 = max((load_state(b) for b in os.listdir(root) if os.path.isdir(os.path.join(root, b))), key=lambda s: s["시작초"])
        r2 = summarize(st2)[0][0]
        must(any("다시1" in r for r in ran) and not any("다시2" in r for r in ran) and st2["다시"]["1"]["세기"] == 0.5 and r2["판정"] == "일부" and "가까이 선따름" in r2["원인"],
             f"0.35 미달 → 0.5 한 번, 그래도 미달이면 「일부」+원인 ({r2['판정']} · {r2['원인']})")
        # 잠금
        with Lock():
            try:
                with Lock(): must(False, "잠금 두 번")
            except Busy: must(True, "같은 때 두 번 못 돎(잠금)")
        open(P()["잠금"], "w").write(json.dumps({"pid": 999999, "때": time.time()}))
        with Lock(): must(True, "죽은 프로세스의 잠금은 치우고 잡음")
        # 속도시험 표(그림 프로그램 없이 — 가짜 그림·가짜 시간)
        st3 = st2; TR = "s01L_속도시험x"; full = (_load(os.path.join(sdir(st3["묶음"]), "전체주문.json")) or {})["주문"]
        picks = pick_test_orders(full, 2); orders, meta, times = [], {}, {}
        must(len(picks) == 2 and picks[0]["_일괄"]["세기"] == 0.35 and picks[1]["_일괄"]["세기"] == 0.5, "시험 주문: 각도 겹치지 않게·세기 번갈아")
        out = os.path.join(d, "결과", TR, "완성"); os.makedirs(out, exist_ok=True)
        for o in picks:
            for name, ov, size, steps in variants(dict(o, 크기=[192, 144]), 77):
                x = dict(o, **ov); x["id"] = f"{o['id']}-{name}"; x["_시험"] = {"방식": name, "원본": o["id"], "원래크기": [192, 144]}
                orders.append(x); meta[x["id"]] = {"방식": name, "크기": f"{size[0]}×{size[1]}", "걸음": steps, "원본": o["id"]}
                g = o["_일괄"]; cel = Image.open(os.path.join(d, g["폴더"].replace("/", os.sep), g["각도"] + "_셀.png"))
                cel.resize(size).save(os.path.join(out, x["id"] + ".png"))
                times[x["id"]] = [{"실행초": {"기준": 40.0, "작게": 24.0, "걸음20": 29.0, "작게20": 18.0}[name], "벽시계초": 1}]
        must(variants({"크기": [832, 1216]}, 77)[1][2] == (640, 928) or variants({"크기": [832, 1216]}, 77)[1][2] == (640, 960), f"832×1216 의 77% → {variants({'크기': [832, 1216]}, 77)[1][2]}")
        speed_report(st3, TR, orders, meta, times, 77)
        J = _load(os.path.join(sdir(st3["묶음"]), "속도시험.json"))
        tb = {t["방식"]: t for t in J["표"]}
        must(tb["기준"]["장당실행초"] == 40.0 and tb["작게+란초스"]["빨라짐"] == "40%" and tb["걸음20"]["빨라짐"] == "28%", f"장당 초·빨라짐 {[(k, v['장당실행초'], v['빨라짐']) for k, v in tb.items()]}")
        must(all(t["선따름평균"] is not None and t["색이탈"] is not None for t in J["표"]), "속도시험 선따름·색 이탈 잼")
        must(os.path.exists(J["모음표"]), "속도시험 모음표 그림")
        print(open(os.path.join(sdir(st3["묶음"]), "속도시험.md"), encoding="utf-8").read())
        print(open(bp + ".md", encoding="utf-8").read())
        # 속도시험 엮음: 진짜 painter.workflow 에 걸음·크기가 걸리는지(그림 프로그램은 흉내 — 받기·설치·재시작은 끔)
        try:
            import painter, comfy
            keep = (painter.ART, painter._ip_setup, painter.restart_comfy, comfy.start, comfy.has_node, comfy.run, comfy.out_path, comfy.to_input)
            seen = []; tmpd = os.path.join(d, "_가짜그림"); os.makedirs(tmpd, exist_ok=True)

            def fake_run(wf, timeout=1800):
                w, h, stp = wf["4"]["inputs"]["width"], wf["4"]["inputs"]["height"], wf["5"]["inputs"]["steps"]; seen.append((w, h, stp))
                q = os.path.join(tmpd, f"o{len(seen)}.png"); Image.new("RGB", (w, h), (200, 200, 200)).save(q)
                comfy.LAST.clear(); comfy.LAST.update({"실행초": 1.0})
                return {"7": {"images": [{"filename": os.path.basename(q), "subfolder": "", "type": "output"}]}}
            painter.ART = d; painter._ip_setup = lambda: None; painter.restart_comfy = lambda: None
            comfy.start = lambda *x, **k: True; comfy.has_node = lambda c: False; comfy.run = fake_run
            comfy.out_path = lambda it: os.path.join(tmpd, it["filename"]); comfy.to_input = lambda q: q
            try: cmd_speed(["속도시험", st3["묶음"], "--장수", "1"])
            finally: (painter.ART, painter._ip_setup, painter.restart_comfy, comfy.start, comfy.has_node, comfy.run, comfy.out_path, comfy.to_input) = keep
            must(len(seen) == 4 and seen[2][2] == 20 and seen[3][2] == 20 and seen[0][2] != 20 and seen[1][0] <= seen[0][0],
                 f"속도시험: 진짜 painter 작업도에 걸음 20·작게 크기가 걸림 {seen}")
        except ImportError as e:
            print("건너뜀 속도시험 엮음(painter 를 못 불러옴)", e)
        src = open(os.path.abspath(__file__), encoding="utf-8").read()
        must("NOWIN | BELOW" in src and "stdout=f" in src, "자식 프로세스 창 없이·출력은 파일로")
        must("세트찍기.py" in src and "def cmd_many" in src, "세트찍기는 부르기만(여럿 기능 있으면 여럿)")
    finally:
        os.environ.clear(); os.environ.update(old)
        print("임시 폴더", d); shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


# ───────────────────────── 입구 ─────────────────────────
def main(a):
    a = list(a)
    c = a[0] if a and not a[0].startswith("--") else "시작"
    if c == "자체검사": return selftest()
    if c == "상태": return cmd_status(a)
    if c not in ("시작", "판정", "속도시험"): print(__doc__); return 2
    try:
        with Lock():
            if c == "판정": return cmd_judge(a)
            if c == "속도시험": return cmd_speed(a)
            return cmd_start(a[1:] if a and a[0] == "시작" else a)
    except Busy as e:
        if c in ("판정", "속도시험") and len(a) > 1:   # 이어지는 고리가 끊기지 않게 같은 요청을 다시 넣음
            put_requests([(f"9_세트일괄{c}_{a[1]}_다시넣음", {"작업": "실행", "파일": "세트일괄", "인자": a})])
        log(f"{c}: {e} — 건너뜀"); return 0
    except Exception as e:
        import traceback
        log(f"{c} 실패: {type(e).__name__} {e}"); traceback.print_exc(); return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
