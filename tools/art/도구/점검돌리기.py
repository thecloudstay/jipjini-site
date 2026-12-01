# -*- coding: utf-8 -*-
r"""중간 점검 실행기 — 세 줄(본 줄·상비 줄·둘째 줄)에 표본 점검을 붙이는 얇은 고리(2026-12-01 작업방식 표준 2절).

  pythonw 점검돌리기.py 돌기 [--옮길곳 <json>]   한 번 돎(작업 스케줄러가 5분마다 부름)
  python  점검돌리기.py 등록 | 해제 | 상태       작업 스케줄러 「미술팀\중간점검」 등록·해제, 지난 집계 보기
  python  점검돌리기.py 시험                     임시 폴더로 흉내 내어 스스로 시험(대표 컴퓨터 폴더는 건드리지 않음)

하는 일(한 번 돌 때):
  1. 게임 중이거나 본체 남은 메모리가 3GB 아래면 쉼(second_lane.py 의 판정을 그대로 부름).
  2. <결과>\<회차>\완성\ 에서 지난번 뒤로 새로 생긴 그림만 찾음. 본 것은 <기록>\점검돌리기_본것.json.
  3. 그림마다 옆 <이름>.json 에서 종류·장면(색대본 열쇠)을 읽음. 맨 위에 없으면 painter.py 가 남긴 「주문」의
     종류·id 에서 색대본 열쇠를 찾아 씀(파일은 고치지 않고 이 프로세스 안에서만 덧붙임).
     열쇠를 못 찾거나 자료가 없거나 인물 그림인데 마스크·투명 바탕이 없으면 「못 잼」으로 세고 건너뜀.
  4. 잴 수 있는 그림이 있으면 중간점검.cmd_sample(= 중간점검.py 표본)을 같은 프로세스에서 부름.
     같은 결함 3장 연속이면 중간점검이 요청\ 의 그 회차 요청을 보류\ 로 옮기고 보류\멈춤_<회차>.json 을 남김.
     이 실행기는 상비요청\·둘째요청\ 의 같은 회차 요청도 보류\ 로 옮겨 멈춤 파일 목록에 더함. 알림은 보내지 않음.
  5. 보류\멈춤_<회차>.json 이 있는 회차는 사람이 풀 때까지 재지 않고 본 것으로만 넘김.
  6. 하루 한 줄 집계 <기록>\점검집계.csv: 날짜,잰장수,탈락장수,멈춘회차수,못잰장수.
기록 <기록>\점검돌리기.txt(2000줄) · 잠금 <기록>\점검돌리기.lock(30분 지나면 죽은 잠금). 창을 띄우지 않음.
"""
import csv, glob, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)                      # D:\croll\코드 (second_lane.py 자리)
sys.path.insert(0, HERE); sys.path.insert(1, CODE)
import 중간점검 as M                               # noqa: E402

TASK = r"미술팀\중간점검"
PYW = r"C:\Users\thecl\AppData\Local\Python\pythoncore-3.15-64\pythonw.exe"
NOWIN = 0x08000000
LOCK_STALE = 1800
YOUNG = 60                                         # 자료 json 이 아직 안 써졌을 수 있는 새 그림(초)
HELPER = ("_윤곽경계", "_배경색", "_배경깊이", "_배경윤곽", "_인형층", "_인형마스크", "_인형전체마스크", "_앞가림",
          "_바닥마스크", "_벽바닥경계", "_마스크", "_붙임_", "_층", "모아보기", "모음")
HEAD = ["날짜", "잰장수", "탈락장수", "멈춘회차수", "못잰장수"]


# ───────────────────────── 바탕 ─────────────────────────
def places(a):
    P = M.places(a)
    P["작업"] = os.path.dirname(os.path.abspath(P["결과"]))
    P["본것"] = os.path.join(P["기록"], "점검돌리기_본것.json")
    P["집계"] = os.path.join(P["기록"], "점검집계.csv")
    P["글"] = os.path.join(P["기록"], "점검돌리기.txt")
    P["잠금"] = os.path.join(P["기록"], "점검돌리기.lock")
    P["상비"] = os.path.join(P["작업"], "상비요청"); P["둘째"] = os.path.join(P["작업"], "둘째요청")
    return P


def log(P, msg):
    try:
        os.makedirs(P["기록"], exist_ok=True)
        with open(P["글"], "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        with open(P["글"], encoding="utf-8") as f: ls = f.readlines()
        if len(ls) > 2200:
            with open(P["글"], "w", encoding="utf-8") as f: f.writelines(ls[-2000:])
    except Exception: pass


def rest_reason(P):
    """second_lane.py 의 판정을 그대로 씀. 쉴 까닭(글) 또는 None."""
    try:
        import second_lane as S
    except Exception as e:
        return None if os.environ.get("JJ_점검_자원무시") else f"second_lane 못 부름({type(e).__name__}) — 쉼"
    if os.environ.get("JJ_점검_자원무시"): return None
    if S._game_rest(S.paths(P["작업"])): return "게임 중이라 쉼"
    ram = S.free_ram_mb()
    if ram is not None and ram < S.MIN_RAM_MB: return f"본체 남은 메모리 {ram}MB < {S.MIN_RAM_MB}MB — 쉼"
    return None


# ───────────────────────── 그림 자료 ─────────────────────────
def scripts(L):
    """색대본(합격선.json 의 「색」「대본」) → (회차 머리, {열쇠}). 머리는 파일 이름 앞부분(s01L_색대본 → s01L)."""
    p = os.path.join(M.REPO, L["색"]["대본"])
    if not os.path.exists(p): p = os.path.join(HERE, os.path.basename(L["색"]["대본"]))
    d = M._load(p, {}) or {}
    head = os.path.basename(p).split("_")[0]
    return head, {s.get("열쇠") for s in d.get("장면") or [] if s.get("열쇠")}


def is_helper(name):
    b = os.path.splitext(name)[0]
    return b.startswith("_") or any(h in b for h in HELPER)


def has_alpha(p):
    try:
        from PIL import Image
        with Image.open(p) as im: return im.mode in ("RGBA", "LA", "P")
    except Exception: return False


def judge(img, ep, head, keys):
    """→ (덧붙일 값 dict, None) 또는 (None, 못 잰 까닭)."""
    side = M._load(os.path.splitext(img)[0] + ".json")
    if not isinstance(side, dict): return None, "자료 json 없음"
    o = side.get("주문") if isinstance(side.get("주문"), dict) else {}
    kind = side.get("종류") or o.get("종류")
    if kind not in ("세트", "인물", "배경"): kind = "인물" if o.get("인물") else ("배경" if o else None)
    if not kind: return None, "종류 없음"
    add = {} if side.get("종류") else {"종류": kind}
    if kind == "세트": return add, None
    key = side.get("장면") if side.get("장면") in keys else None
    if not key:
        oid = str(o.get("id") or os.path.splitext(os.path.basename(img))[0])
        if oid.startswith(head) or ep.startswith(head):
            hit = sorted((k for k in keys if k in oid), key=len, reverse=True)
            key = hit[0] if hit else None
    if not key: return None, "색대본 열쇠 없음"
    if side.get("장면") != key: add["장면"] = key
    if kind == "인물" and not side.get("마스크") and not has_alpha(img): return None, "인물인데 마스크·투명 바탕 없음"
    return add, None


def mark_folder(folder, names):
    """중간점검의 회차 상태에 본 것으로만 적음(셈·연속은 그대로) — 못 잰 그림이 표본 간격을 차지하지 않게."""
    if not names: return
    stp = os.path.join(folder, "_중간점검_상태.json"); st = M._load(stp, {}) or {}
    st["본것"] = sorted(set(st.get("본것", [])) | set(names)); M._dump(stp, st)


def hold_other_lanes(P, ep):
    moved = []
    for d in (P["상비"], P["둘째"]):
        for q in glob.glob(os.path.join(d, "*.json")):
            b = os.path.basename(q)
            if b in ("진행중.json", "상태.json", "감시중.json"): continue
            if M._req_episode(q) == ep or b.startswith(ep + "_") or b.startswith(ep + "."):
                moved.append(os.path.basename(d) + "\\" + M._move(q, P["보류"]))
    return moved


# ───────────────────────── 한 번 돌기 ─────────────────────────
def tick(a, P, L):
    seen_all = M._load(P["본것"], {}) or {}
    head, keys = scripts(L)
    tot = {"잰": 0, "탈락": 0, "멈춤": 0, "못잼": 0}; why_cnt = {}
    now = time.time()
    for folder in sorted(glob.glob(os.path.join(P["결과"], "*", "완성"))):
        ep = os.path.basename(os.path.dirname(folder))
        rec = seen_all.get(folder) or {}; seen = set(rec.get("본것", []))
        imgs = [p for p in glob.glob(os.path.join(folder, "*")) if p.lower().endswith(M.IMG_EXT) and os.path.basename(p) not in seen]
        if not imgs: continue
        if any(now - os.path.getmtime(p) < YOUNG and not os.path.exists(os.path.splitext(p)[0] + ".json")
               and not is_helper(os.path.basename(p)) for p in imgs):
            log(P, f"{ep}: 막 생긴 그림의 자료가 아직 없음 — 다음 번에"); continue
        names = [os.path.basename(p) for p in imgs]
        if os.path.exists(os.path.join(P["보류"], f"멈춤_{ep}.json")):
            mark_folder(folder, names); seen |= set(names)
            seen_all[folder] = {"본것": sorted(seen), "마지막": time.strftime("%Y-%m-%d %H:%M:%S")}
            log(P, f"{ep}: 멈춤 중 — 새 그림 {len(names)}장 재지 않고 넘김"); continue
        ok, skip, add = [], [], {}
        for p in imgs:
            b = os.path.basename(p)
            if is_helper(b): skip.append(b); continue
            v, why = judge(p, ep, head, keys)
            if why:
                skip.append(b); tot["못잼"] += 1; why_cnt[why] = why_cnt.get(why, 0) + 1
                rec.setdefault("못잼", {}); rec["못잼"][why] = rec["못잼"].get(why, 0) + 1
            else:
                ok.append(b)
                if v: add[os.path.splitext(p)[0] + ".json"] = v
        mark_folder(folder, skip)
        if ok:
            stp = os.path.join(folder, "_중간점검_상태.json")
            before = {h["그림"] for h in (M._load(stp, {}) or {}).get("표본", [])}
            real = M._load

            def load2(p, d=None, _r=real, _add=add):
                x = _r(p, d)
                return dict(x, **_add[p]) if p in _add and isinstance(x, dict) else x
            M._load = load2
            try: code = M.cmd_sample(["표본", folder], P, L)
            finally: M._load = real
            new = [h for h in (M._load(stp, {}) or {}).get("표본", []) if h["그림"] not in before]
            tot["잰"] += len(new); tot["탈락"] += sum(1 for h in new if not h["통과"])
            if code == 1:
                tot["멈춤"] += 1
                sp = os.path.join(P["보류"], f"멈춤_{ep}.json"); s = M._load(sp, {}) or {}
                more = hold_other_lanes(P, ep)
                s["보류로옮긴요청"] = (s.get("보류로옮긴요청") or []) + more; M._dump(sp, s)
                log(P, f"{ep}: 멈춤 — {', '.join(s.get('결함', []))} · 상비·둘째 요청 {len(more)}건 더 보류")
        seen |= set(names)
        rec.update(본것=sorted(seen), 마지막=time.strftime("%Y-%m-%d %H:%M:%S")); seen_all[folder] = rec
    M._dump(P["본것"], seen_all)
    add_daily(P, tot)
    line = f"돌기: 잼 {tot['잰']} · 탈락 {tot['탈락']} · 멈춘 회차 {tot['멈춤']} · 못 잼 {tot['못잼']}" + \
           (f" ({', '.join(f'{k} {v}' for k, v in why_cnt.items())})" if why_cnt else "")
    log(P, line); print(line); return tot


def add_daily(P, t):
    day = time.strftime("%Y-%m-%d"); rows = []
    if os.path.exists(P["집계"]):
        with open(P["집계"], encoding="utf-8-sig", newline="") as f: rows = [r for r in csv.reader(f) if r and r[0] != "날짜"]
    if rows and rows[-1][0] == day:
        r = rows[-1]; rows[-1] = [day] + [str(int(r[i + 1]) + v) for i, v in enumerate((t["잰"], t["탈락"], t["멈춤"], t["못잼"]))]
    else: rows.append([day, str(t["잰"]), str(t["탈락"]), str(t["멈춤"]), str(t["못잼"])])
    os.makedirs(P["기록"], exist_ok=True); tmp = P["집계"] + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f: w = csv.writer(f); w.writerow(HEAD); w.writerows(rows)
    os.replace(tmp, P["집계"])


def run(a):
    P = places(a); L, _ = M.limits()
    why = rest_reason(P)
    if why: log(P, why); print(why); return 0
    os.makedirs(P["기록"], exist_ok=True)
    if os.path.exists(P["잠금"]) and time.time() - os.path.getmtime(P["잠금"]) > LOCK_STALE: os.remove(P["잠금"])
    try: fd = os.open(P["잠금"], os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: log(P, "다른 실행이 보는 중 — 건너뜀"); return 0
    os.write(fd, str(os.getpid()).encode()); os.close(fd)
    try:
        with M.Lock(P): tick(a, P, L)
        return 0
    except SystemExit as e: log(P, f"중간점검 잠금: {e} — 건너뜀"); return 0
    except Exception as e: log(P, f"실패: {type(e).__name__} {e}"); return 4
    finally:
        try: os.remove(P["잠금"])
        except OSError: pass


# ───────────────────────── 등록·해제·상태 ─────────────────────────
def _sch(args):
    kw = {"creationflags": NOWIN} if os.name == "nt" else {}
    r = subprocess.run(["schtasks"] + args, capture_output=True, text=True, **kw)
    print((r.stdout or r.stderr).strip()); return r.returncode


def register():
    py = PYW if os.path.exists(PYW) else sys.executable.replace("python.exe", "pythonw.exe")
    tr = f'"{py}" "{os.path.abspath(__file__)}" 돌기'
    return _sch(["/Create", "/TN", TASK, "/TR", tr, "/SC", "MINUTE", "/MO", "5", "/F"])


def unregister(): return _sch(["/Delete", "/TN", TASK, "/F"])


def status(a):
    P = places(a)
    if os.name == "nt": _sch(["/Query", "/TN", TASK, "/FO", "LIST"])
    if os.path.exists(P["집계"]):
        with open(P["집계"], encoding="utf-8-sig") as f: print("".join(f.readlines()[-8:]).strip())
    s = M._load(P["본것"], {}) or {}
    for k, v in s.items():
        if v.get("못잼"): print(os.path.basename(os.path.dirname(k)), "못 잼:", v["못잼"])
    return 0


# ───────────────────────── 시험(임시 폴더) ─────────────────────────
def selftest():
    import numpy as np
    from PIL import Image
    d = tempfile.mkdtemp(prefix="점검돌리기_"); os.environ["JJ_점검_자원무시"] = "1"
    art = os.path.join(d, "art"); res = os.path.join(art, "결과")
    for x in ("요청", "상비요청", "둘째요청", "보류", "기록"): os.makedirs(os.path.join(art, x))
    op = os.path.join(d, "옮길곳.json")
    json.dump({"작업폴더": art, "요청": os.path.join(art, "요청"), "결과": res, "보류": os.path.join(art, "보류"), "기록": os.path.join(art, "기록")},
              open(op, "w", encoding="utf-8"), ensure_ascii=False)
    a = ["--옮길곳", op]; P = places(a); bad = []

    def must(c, m): print(("통과 " if c else "실패 ") + m); c or bad.append(m)

    def draw(ep, i, col, side, old=True):
        f = os.path.join(res, ep, "완성"); os.makedirs(f, exist_ok=True)
        p = os.path.join(f, f"{ep}-배경-거실-아침-k{i:02d}.png")
        Image.fromarray(np.full((64, 96, 3), col, np.uint8)).save(p)
        if side is not None: json.dump(side, open(p[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False)
        if old: os.utime(p, (time.time() - 300 + i,) * 2)
        return p
    bgo = lambda ep, i: {"주문": {"id": f"{ep}-배경-거실-아침-k{i:02d}", "종류": "배경", "인물": []}}
    # 가: 정상 배경 회차(s01L) 첫 장으로 색이 실제 재지는지 먼저 확인
    p0 = draw("s01L본편", 0, (250, 250, 250), bgo("s01L본편", 0))
    L, _ = M.limits(); head, keys = scripts(L)
    v, why = judge(p0, "s01L본편", head, keys)
    r = M.measure(p0, v["종류"], ["--장면", v["장면"]], L)
    must(v.get("장면") == "거실-아침" and r["걸림"], f"첫 장: 주문 id 에서 열쇠 「{v.get('장면')}」 · 항목 {len(r['항목'])}개 · 걸림 {r['걸림']}")
    for i in range(1, 30): draw("s01L본편", i, (250, 250, 250), bgo("s01L본편", i))
    for n, fol in ((os.path.join(P["요청"], "s01L본편_칸2.json"), {"작업": "그리기", "회차": "s01L본편"}),
                   (os.path.join(P["상비"], "P1_01.json"), {"작업": "그리기", "회차": "s01L본편", "단계": "완성"}),
                   (os.path.join(P["둘째"], "채점.json"), {"작업": "채점", "회차": "s01L본편"}),
                   (os.path.join(P["요청"], "다른회차.json"), {"작업": "그리기", "회차": "s02L"})):
        json.dump(fol, open(n, "w", encoding="utf-8"), ensure_ascii=False)
    # 나: 자료 없는 회차 · 인물(마스크 없음) 회차
    for i in range(5): draw("s02L", i, (200, 200, 200), None)
    for i in range(4): draw("상비시험_01", i, (200, 200, 200), {"주문": {"id": f"상비시험_01-k{i}", "인물": ["sae"]}})
    draw("s02L", 99, (0, 0, 0), None); os.rename(os.path.join(res, "s02L", "완성", "s02L-배경-거실-아침-k99.png"), os.path.join(res, "s02L", "완성", "k99_바닥마스크.png"))
    run(a)
    sp = os.path.join(P["보류"], "멈춤_s01L본편.json"); s = M._load(sp, {}) or {}
    must(os.path.exists(sp), f"연속 3장 같은 결함 → 멈춤 파일 ({s.get('결함')})")
    held = set(s.get("보류로옮긴요청") or [])
    must(not os.path.exists(os.path.join(P["요청"], "s01L본편_칸2.json")) and not os.path.exists(os.path.join(P["상비"], "P1_01.json"))
         and not os.path.exists(os.path.join(P["둘째"], "채점.json")), f"세 줄의 같은 회차 요청 보류로 옮김 {sorted(held)}")
    must(os.path.exists(os.path.join(P["요청"], "다른회차.json")), "다른 회차 요청은 그대로")
    rows = list(csv.reader(open(P["집계"], encoding="utf-8-sig")))
    must(rows[0] == HEAD and rows[1][1:] == ["3", "3", "1", "9"], f"집계 한 줄 {rows[1]} (잼 3·탈락 3·멈춤 1·못 잼 9)")
    run(a); rows = list(csv.reader(open(P["집계"], encoding="utf-8-sig")))
    must(len(rows) == 2 and rows[1][1:] == ["3", "3", "1", "9"], f"두 번째 돌기: 같은 그림 다시 안 잼 {rows[1]}")
    # 다: 새 그림만(정상 회차) · 막 생긴 그림 미루기
    os.remove(sp)
    for i in range(30, 40): draw("s01L본편", i, (250, 250, 250), bgo("s01L본편", i))
    st0 = M._load(os.path.join(res, "s01L본편", "완성", "_중간점검_상태.json"))
    run(a); rows = list(csv.reader(open(P["집계"], encoding="utf-8-sig")))
    st1 = M._load(os.path.join(res, "s01L본편", "완성", "_중간점검_상태.json"))
    must(rows[1][1] == "4" and st1["셈"] == st0["셈"] + 10, f"새 그림 10장만 셈({st0['셈']}→{st1['셈']}), 표본 1장 더 잼")
    draw("s03", 0, (1, 1, 1), None, old=False); run(a)
    must("s03-배경-거실-아침-k00.png" not in str(M._load(P["본것"])), "막 생긴(자료 없는) 그림은 다음 번으로 미룸")
    # 라: 잠금
    open(P["잠금"], "w").close(); before = open(P["글"], encoding="utf-8").read().count("다른 실행")
    run(a); must(open(P["글"], encoding="utf-8").read().count("다른 실행") == before + 1, "잠금이 있으면 건너뜀")
    os.remove(P["잠금"])
    print("못 잼 까닭:", {os.path.basename(os.path.dirname(k)): v.get("못잼") for k, v in (M._load(P["본것"]) or {}).items() if v.get("못잼")})
    print("임시 폴더", d); shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}"); return 1 if bad else 0


def main(a):
    c = a[0] if a else "돌기"
    if c == "돌기": return run(a[1:])
    if c == "등록": return register()
    if c == "해제": return unregister()
    if c == "상태": return status(a[1:])
    if c == "시험": return selftest()
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
