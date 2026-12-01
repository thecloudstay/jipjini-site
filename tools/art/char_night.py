# -*- coding: utf-8 -*-
r"""인물 전용 학습 「대기열이 빈 시간에 같이 돌리는 후보 작업」 — 2026-12-01 학습 감독.

작업반(art_jobs.py)이 요청 {"작업": "인물학습밤", "인물": "sae"} 를 가장 낮은 순위로 돌린다(그리기·채점 요청이 하나라도 있으면 뒤로, 줄이 3분 비어야 시작).
그리기 요청이 들어오면 작업반이 멈춤 표시(D:\art_train\학습\멈춤요청.txt)를 남기고, 이 도구가 다음 저장 지점에서 학습을 끝내고 물러난다.
저장 지점부터 이어 돌 수 있게 학습 상태(옵티마이저 포함)를 매 JJ_SAVE_STEPS 걸음마다 저장하고, 물러나면서 같은 요청을 줄 맨 끝에 다시 넣는다.
그리기와 학습은 3060(12GB) 한 장을 같이 쓰지 않는다: 작업반은 한 번에 하나만 돌리고, 학습은 그리기가 있으면 먼저 끝난다.

  python char_night.py 세기 [인물…]      통과 그림 수·각도·표정 분포를 세어 모자란 칸 목록을 만든다(학습 안 함)
  python char_night.py 학습 <인물>        세기 → 40장 미만이면 기록만 하고 끝 → 자료 만들기 → 학습(멈춤·이어 돌기)
  python char_night.py 비교 <인물> [파일] 같은 주문·같은 씨앗으로 기준·세기 0.6/0.7/0.8 을 그려 점검표를 만든다(멈춤 표시를 보며 5장씩)
  python char_night.py 자체검사           카드 없이 판단 부분만 검사

자료 규칙: 1화 컷 검수에서 「통과」이고, 시사에서 인물 결함이 없는 컷의 인물 그림만. 새로 내려받는 것 없음.
허가: 우리가 그린 그림만 쓴다(허가대장 「학습 가능」). 화풍 폴더 자료(make_dataset ref_set)는 쓰지 않는다.
"""
import glob, json, os, re, shutil, subprocess, sys, threading, time

ART = r"D:\art_train"
CODE = os.path.dirname(os.path.abspath(__file__))
STUDY = os.path.join(ART, "학습")
REQ = os.path.join(ART, "요청")
FLAG = os.path.join(STUDY, "멈춤요청.txt")
CHECK = os.path.join(ART, "자료점검")        # 배포 묶음이 넣어 두는 검수·세트·심리·주문 사본(저장소 art\ 아래 파일)
NOWIN = 0x08000000 if os.name == "nt" else 0

MIN_TOTAL = 40          # 이 아래면 「부족」 — 학습하지 않고 모자란 칸만 적는다
HARD_MIN = 20           # 대표가 「적은자료허용」을 켜도 이 아래는 학습하지 않음(규정 20~40장)
SAVE_STEPS = int(os.environ.get("JJ_SAVE_STEPS", "30"))    # 걸음당 2~5초 → 1~3분마다 저장
PAUSE_WAIT = 240        # 멈춤 표시 뒤 다음 저장을 기다리는 최대 초(넘으면 마지막 저장에서 바로 끊음)
CUT_PAT = re.compile(r"k\d{2}[a-z]")
PID_MAP = {"sin": "rang", "새댁": "sae", "새신랑": "rang", "sae": "sae", "rang": "rang"}   # 세트·심리 표기 → 인물 설정 파일 이름
# 목표(인물당 40장): 각도 칸 · 구도 칸 · 표정 칸(인물 설정의 표정 이름 전부 최소 3장)
NEED_VIEW = {"정면": 10, "비스듬": 10, "옆": 8}
NEED_SHOT = {"얼굴·가슴위": 8, "상반신": 8, "전신": 8}
NEED_EXP = 3

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def _j(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d
def _find(*cands):
    for c in cands:
        if c and os.path.exists(c): return c
    return None
def _repo_art():   # 저장소 안에서 돌 때(자체검사·미리 세기)의 art 폴더
    return os.path.normpath(os.path.join(CODE, "..", "..", "art"))

# ---------- 1. 통과 그림 세기 ----------
VIEW_KW = [("뒤", ("from behind", "back view", "seen from the back")), ("비스듬", ("three-quarter", "three quarter", "3/4")),
           ("옆", ("profile", "side view", "from the side", "sideways", "looking to the side")),
           ("정면", ("front view", "facing the camera", "looking at the camera", "straight on", "frontal"))]
SHOT_KW = [("얼굴·가슴위", ("close-up", "closeup", "face shot", "chest-up", "bust", "head and shoulders")),
           ("상반신", ("waist-up", "upper body", "medium shot", "knee-up")), ("전신", ("full body", "whole body", "full-body"))]

def bucket(text, table, default="미상"):
    t = (text or "").lower()
    for name, kws in table:
        if any(k in t for k in kws): return name
    return default

def exp_name(raw, names):
    """심리표의 표정 글(「기본(결의)」 등) → 인물 설정 표정 이름. 못 맞추면 원문 앞 낱말."""
    for n in names:
        if n and n in (raw or ""): return n
    return (raw or "미상").split("(")[0].strip() or "미상"

def passed_cuts(inspect, sisa):
    """컷 검수 「통과」 − 시사에서 인물 결함이 걸린 컷. → (통과 컷 집합, 뺀 컷 {컷: 까닭})"""
    ok = {k for k, v in (inspect.get("컷") or {}).items() if v.get("등급") == "통과"}
    out = {}
    for d in (sisa.get("결함") or []):
        if "인물" not in str(d.get("종류", "")): continue
        for c in CUT_PAT.findall(str(d.get("컷", "")) + " " + str(d.get("설명", ""))):
            if c in ok: out[c] = f"시사 {d.get('종류')} {d.get('번호')}번"
    return ok - set(out), out

def load_sources():
    base = _repo_art()
    ins = _j(_find(os.path.join(CHECK, "검수_s01L_컷별.json"), os.path.join(base, "점검", "검수_s01L_컷별.json")), {})
    sisa = _j(_find(os.path.join(CHECK, "시사_s01L_편집본2.json"), os.path.join(base, "점검", "시사_s01L_편집본2.json")), {})
    mind = _j(_find(os.path.join(CHECK, "s01L_심리.json"), os.path.join(base, "작품", "s01L_심리.json")), {})
    sets = []
    for d in (os.path.join(CHECK, "세트"), os.path.join(base, "세트")):
        for f in sorted(glob.glob(os.path.join(d, "s01L_*.json"))): sets.append(_j(f, {}))
        if sets: break
    orders = []
    for d in (os.path.join(ART, "주문"), os.path.join(CHECK, "주문"), os.path.join(base, "주문")):
        for f in glob.glob(os.path.join(d, "s01L*.json")):
            o = _j(f, [])
            o = o.get("그림") or o.get("주문") or [] if isinstance(o, dict) else o
            orders += [x for x in o if isinstance(x, dict)]
    return ins, sisa, mind, sets, orders

def instances(cuts, sets, mind, orders, names_by_pid):
    """통과 컷 → 인물별 그림 후보 [{인물, 컷, 자세, 각도, 구도, 표정}]."""
    ex = {}
    for ln in (mind.get("줄") or []):
        c = ln.get("컷")
        if not c: continue
        for who, v in (ln.get("인물") or {}).items(): ex[(c, PID_MAP.get(who, who))] = v.get("표정", "")
    ordtxt = {}
    for o in orders:
        cid = str(o.get("id", ""))
        for c in CUT_PAT.findall(cid):
            ordtxt.setdefault(c, "")
            ordtxt[c] += " " + str(o.get("지시문", "")) + " " + str(o.get("구도", "")) + " " + str(o.get("지시어_추가", ""))
    rows = []
    for s in sets:
        for a in (s.get("배우자리") or []):
            who = PID_MAP.get(a.get("누구"), a.get("누구"))
            for c in (a.get("컷") or []):
                if c not in cuts: continue
                txt = ordtxt.get(c, "")
                rows.append({"인물": who, "컷": c, "자세": a.get("자세", ""), "각도": bucket(txt, VIEW_KW), "구도": bucket(txt, SHOT_KW),
                             "표정": exp_name(ex.get((c, who), ""), names_by_pid.get(who, []))})
    return rows

def white_files(cut, pid, passed_src):
    """대표 컴퓨터에서 그 컷의 인물 흰 바탕 그림 파일. 없으면 []."""
    out = []
    ver = (passed_src.get(cut) or {}).get("판", "")
    dirs = []
    for d in glob.glob(os.path.join(ART, "결과", "s01L*", "완성")):
        dirs.append(d)
    dirs.sort(key=lambda d: (ver not in d, d))
    for d in dirs:
        out = [f for f in glob.glob(os.path.join(d, f"*{cut}*흰바탕*.png")) if pid in os.path.basename(f) or "sae" not in os.path.basename(f) and "rang" not in os.path.basename(f)]
        if out: return out[:1]
    return []

def tally(pid, rows, names):
    mine = [r for r in rows if r["인물"] == pid]
    n = len(mine)
    cnt = lambda key: {k: sum(1 for r in mine if r[key] == k) for k in sorted({r[key] for r in mine})}
    view, shot, exp = cnt("각도"), cnt("구도"), cnt("표정")
    short = []
    for axis, need, have in (("각도", NEED_VIEW, view), ("구도", NEED_SHOT, shot), ("표정", {k: NEED_EXP for k in names}, exp)):
        for k, m in need.items():
            if have.get(k, 0) < m: short.append({"축": axis, "칸": k, "있음": have.get(k, 0), "필요": m, "모자람": m - have.get(k, 0)})
    return {"인물": pid, "통과그림": n, "기준": MIN_TOTAL, "판정": ("충분" if n >= MIN_TOTAL and not short else "부족"),
            "각도": view, "구도": shot, "표정": exp, "모자란칸": short, "모자란장수": max(0, MIN_TOTAL - n)}

def count(pids=("sae", "rang")):
    ins, sisa, mind, sets, orders = load_sources()
    cuts, dropped = passed_cuts(ins, sisa)
    names = {p: list((_j(_find(os.path.join(ART, "규격서", "인물", p + ".json"), os.path.join(_repo_art(), "인물", p + ".json")), {}) or {}).get("표정", {}).keys()) for p in pids}
    rows = instances(cuts, sets, mind, orders, names)
    res = {"날짜": time.strftime("%Y-%m-%d %H:%M"), "통과컷": sorted(cuts), "시사로뺀컷": dropped, "컷검수": ins.get("등급별_컷수"),
           "인물": [tally(p, rows, names[p]) for p in pids], "그림": rows,
           "한계": "각도·구도는 주문서 지시문 글에서 읽음(주문서가 없으면 「미상」). 흰 바탕 그림 파일은 대표 컴퓨터에서만 확인"}
    return res

def write_count(res):
    os.makedirs(STUDY, exist_ok=True)
    json.dump(res, open(os.path.join(STUDY, "인물학습_자료세기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = [f"# 인물 학습 자료 세기 ({res['날짜']})", "", f"통과 컷 {len(res['통과컷'])}개: {' '.join(res['통과컷'])}", ""]
    for t in res["인물"]:
        L += [f"## {t['인물']} — 통과 그림 {t['통과그림']}장 / 기준 {t['기준']}장 → {t['판정']}", "",
              "| 축 | 있는 것 |", "|---|---|"] + [f"| {a} | {', '.join(f'{k} {v}' for k, v in t[a].items()) or '없음'} |" for a in ("각도", "구도", "표정")]
        L += ["", "모자란 칸", "", "| 축 | 칸 | 있음 | 필요 | 모자람 |", "|---|---|---:|---:|---:|"] + [f"| {s['축']} | {s['칸']} | {s['있음']} | {s['필요']} | {s['모자람']} |" for s in t["모자란칸"]] + [""]
    open(os.path.join(STUDY, "인물학습_자료세기.md"), "w", encoding="utf-8").write("\n".join(L))

# ---------- 2. 멈춤·이어 돌기 ----------
def pause_wanted():
    try: return os.path.exists(FLAG) and time.time() - os.path.getmtime(FLAG) < 6 * 3600
    except Exception: return False

def states(name):
    """저장 지점 폴더(완결된 것만: 학습 상태 파일이 있고 20초 넘게 안 바뀜) 최신순."""
    out = []
    for d in glob.glob(os.path.join(STUDY, name + "-*-state")):
        ts = os.path.join(d, "train_state.json")
        if os.path.exists(ts) and time.time() - os.path.getmtime(ts) > 20: out.append((os.path.getmtime(ts), d))
    return [d for _, d in sorted(out, reverse=True)]

def prune(name, keep=1):
    for d in states(name)[keep:]: shutil.rmtree(d, ignore_errors=True)

def decide_pause(flag_time, now, newest_state_time):
    """멈춤 표시를 본 뒤: 그 뒤에 저장이 생겼거나 PAUSE_WAIT 가 지났으면 끊는다."""
    if newest_state_time and newest_state_time > flag_time: return "저장 뒤 끝냄"
    if now - flag_time > PAUSE_WAIT: return "기다림 한도 — 마지막 저장에서 끊음"
    return None

def kill_tree(pid):
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, creationflags=NOWIN, timeout=60)

def game_off(why):
    try: open(os.path.join(os.path.dirname(CODE), "game_on.txt"), "w", encoding="utf-8").write("off " + why + " " + time.strftime("%Y-%m-%d %H:%M"))
    except Exception: pass

def requeue(pid, task="인물학습밤", extra=None):
    os.makedirs(REQ, exist_ok=True)
    p = os.path.join(REQ, f"{task}_{pid}_이어.json")
    if not os.path.exists(p): json.dump(dict({"작업": task, "인물": pid}, **(extra or {})), open(p, "w", encoding="utf-8"), ensure_ascii=False)
    return p

# ---------- 3. 자료 만들기 ----------
def build_data(pid, rows, ins_src):
    """통과 그림의 흰 바탕 파일 → D:\\art_train\\학습자료_인물\\<pid>\\10_<pid>char (그림 + 「<pid>char, 꼬리표」). 고정 특징 꼬리표는 정확히 같은 낱말만 뺀다."""
    import tagger
    P = _j(os.path.join(ART, "규격서", "인물", pid + ".json"), {}) or {}
    fixed = {t.replace("_", " ") for t in P.get("필수꼬리표", [])}
    d = os.path.join(ART, "학습자료_인물", pid, f"10_{pid}char")
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(d)
    n = 0
    for r in rows:
        if r["인물"] != pid: continue
        for f in white_files(r["컷"], pid, ins_src):
            t, rate = tagger.tags(f)
            cap = [x for x in t if x.replace("_", " ") not in fixed]
            name = f"{pid}_{r['컷']}"
            shutil.copy(f, os.path.join(d, name + ".png"))
            open(os.path.join(d, name + ".txt"), "w", encoding="utf-8").write(f"{pid}char, " + ", ".join(cap)); n += 1
    return os.path.dirname(d), n

# ---------- 4. 학습 ----------
def run_train(pid, data, st_path, st):
    name = st["이름"]; stl = os.path.join(ART, "train_style.py")   # 대표 컴퓨터의 학습 실행기는 D:\art_train 에 있음(art_jobs·char_lora 와 같음)
    py = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
    env = dict(os.environ, JJ_DATA=data, JJ_NAME=name, JJ_EPOCHS=os.environ.get("JJ_EPOCHS", "8"), JJ_SAVE_STEPS=str(SAVE_STEPS))
    last = states(name)
    if last: env["JJ_RESUME"] = last[0]; log("이어 돌기:", last[0])
    pr = subprocess.Popen([py, "-u", stl], env=env, cwd=CODE, creationflags=NOWIN | 0x200)
    flag_t = None
    while pr.poll() is None:
        time.sleep(15)
        prune(name)
        if pause_wanted():
            flag_t = flag_t or os.path.getmtime(FLAG)
            ss = states(name); why = decide_pause(flag_t, time.time(), os.path.getmtime(os.path.join(ss[0], "train_state.json")) if ss else 0)
            if why:
                kill_tree(pr.pid); game_off("학습멈춤")
                st["멈춤"] = st.get("멈춤", 0) + 1; st["마지막멈춤"] = f"{time.strftime('%m-%d %H:%M')} {why}"
                json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                requeue(pid); log("멈춤:", why); return 75
    return pr.returncode

def main_train(pid):
    os.makedirs(STUDY, exist_ok=True)
    st_path = os.path.join(STUDY, f"밤학습_{pid}.json")
    st = _j(st_path, {}) or {}
    if st.get("끝"): log("이미 끝남:", st.get("결과")); return 0
    res = count((pid,)); write_count(res); t = res["인물"][0]
    log(f"통과 그림 {t['통과그림']}장 · 판정 {t['판정']} · 모자란 칸 {len(t['모자란칸'])}")
    allow = bool(st.get("적은자료허용"))
    try: allow = allow or bool(_j(os.path.join(REQ, "기록", f"{pid}_적은자료허용.json"), {}).get("허용"))
    except Exception: pass
    if t["통과그림"] < MIN_TOTAL and not (allow and t["통과그림"] >= HARD_MIN):
        st.update({"상태": "자료부족", "기록": time.strftime("%Y-%m-%d %H:%M"), "통과그림": t["통과그림"], "모자란장수": t["모자란장수"]})
        json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log(f"자료 부족({t['통과그림']}장 < {MIN_TOTAL}) — 학습하지 않음. 목록: {os.path.join(STUDY, '인물학습_자료세기.md')}"); return 0
    if "이름" not in st: st["이름"] = f"인물_{pid}_판" + time.strftime("%Y%m%d_%H%M")
    ins, sisa, mind, sets, orders = load_sources(); cuts, _ = passed_cuts(ins, sisa)
    data = os.path.join(ART, "학습자료_인물", pid)
    if not glob.glob(os.path.join(data, f"10_{pid}char", "*.png")):
        data, n = build_data(pid, [r for r in res["그림"]], {c: {"판": (ins["컷"][c] or {}).get("판", "")} for c in cuts}); log("자료", n, "장 만듦")
        if n < HARD_MIN: st["상태"] = "흰바탕그림부족"; json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1); log("흰 바탕 그림 파일이 모자람", n); return 0
    st["상태"] = "학습중"; json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rc = run_train(pid, data, st_path, st)
    if rc == 75: return 0          # 그리기에 자리를 내줌 — 같은 요청이 줄 끝에 다시 들어가 있음
    fin = os.path.join(STUDY, st["이름"] + ".safetensors")
    st.update({"상태": "학습끝" if rc == 0 and os.path.exists(fin) else f"실패({rc})", "끝": rc == 0 and os.path.exists(fin), "결과": fin})
    json.dump(st, open(st_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if st["끝"]: requeue(pid, "인물비교밤")
    return rc

# ---------- 5. 학습 전후 비교 ----------
STRENGTHS = [0.6, 0.7, 0.8]
SETTING_9C = {"참고들": [], "마네킹": False, "색맞춤": False, "얼굴고침": False, "등신검사": False, "자세세기": 0.6}   # 판9c 설정(art/학습/sae_인물학습.md 6절)

def vram_sampler(stop, out, uuid=""):
    """3060 의 쓰는 메모리 최댓값(MB). 5초마다 nvidia-smi."""
    while not stop.is_set():
        try:
            o = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                               timeout=20, creationflags=NOWIN).stdout.strip().splitlines()
            g = max((l.split(",") for l in o if "," in l), key=lambda x: int(x[2].strip() or 0))
            out["카드"] = g[0].strip(); out["전체MB"] = int(g[2]); out["최대MB"] = max(out.get("최대MB", 0), int(g[1]))
        except Exception: pass
        stop.wait(5)

def face_drop(sidecar):
    """얼굴 탈락 = 얼굴 크기 못 잼(얼굴 없음) 또는 기준 대비 0.75~1.33배 밖."""
    r = sidecar.get("얼굴크기_기준대비")
    return r is None or not (0.75 <= r <= 1.33)

def main_compare(pid, lora=None):
    import painter
    st = _j(os.path.join(STUDY, f"밤학습_{pid}.json"), {}) or {}
    lora = lora or st.get("결과")
    if not lora or not os.path.exists(lora): log("학습 파일이 없어 비교 못 함"); return 1
    base = _j(os.path.join(ART, "주문", "고정시험.json"), None) or _j(os.path.join(_repo_art(), "주문", "고정시험.json"), [])
    base = [o for o in (base.get("주문", []) if isinstance(base, dict) else base) if pid in (o.get("인물") or [])]
    rounds = [("기준", None)] + [(f"세기{s}", s) for s in STRENGTHS]
    stop = threading.Event(); vr = {}
    results = {}
    for tag, s in rounds:
        rn = f"인물비교_{pid}_{tag}"
        orders = [dict(o, **SETTING_9C, id=o["id"], 단계="완성", 학습파일=("" if s is None else [[lora, s]])) for o in base]
        json.dump(orders, open(os.path.join(ART, "주문", rn + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        out = os.path.join(ART, "결과", rn, "완성")
        vr[tag] = {}; stop = threading.Event()
        th = threading.Thread(target=vram_sampler, args=(stop, vr[tag]), daemon=True); th.start()
        todo = [o["id"] for o in orders if not os.path.exists(os.path.join(out, o["id"] + ".png"))]
        for i in range(0, len(todo), 5):                        # 5장씩 그리고 사이마다 멈춤 표시를 본다
            if pause_wanted():
                stop.set(); requeue(pid, "인물비교밤"); log("그리기에 자리를 내줌 — 이어서 비교"); return 0
            painter.paint(rn, "완성", only=set(todo[i:i + 5]))
        stop.set()
        side = [_j(f[:-4] + ".json", {}) for f in sorted(glob.glob(os.path.join(out, "*.png")))]
        sec = [x.get("걸린초") for x in side if x.get("걸린초")]
        results[tag] = {"장수": len(side), "얼굴탈락": sum(1 for x in side if face_drop(x)), "장당초": round(sum(sec) / len(sec), 1) if sec else None,
                        "그래픽메모리최대MB": vr[tag].get("최대MB"), "카드": vr[tag].get("카드"), "카드전체MB": vr[tag].get("전체MB")}
        results[tag]["얼굴탈락률"] = round(results[tag]["얼굴탈락"] / max(1, len(side)), 3)
    json.dump(results, open(os.path.join(STUDY, f"인물비교_{pid}_점검표.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    L = [f"# {pid} 학습 전후 비교 점검표 ({time.strftime('%Y-%m-%d %H:%M')})", "", f"학습 파일: {os.path.basename(lora)} · 같은 고정시험 {len(base)}건 · 같은 씨앗 · 판9c 설정", "",
         "| 회차 | 장수 | 얼굴 탈락 | 탈락률 | 장당 초 | 그래픽 메모리 최대(MB) |", "|---|---:|---:|---:|---:|---:|"]
    L += [f"| {k} | {v['장수']} | {v['얼굴탈락']} | {v['얼굴탈락률']:.1%} | {v['장당초']} | {v['그래픽메모리최대MB']} / {v['카드전체MB']} |" for k, v in results.items()]
    L += ["", "얼굴 탈락: 얼굴 크기를 못 재거나 기준 대비 0.75~1.33배 밖. 그래픽 메모리 최대는 그리는 동안 5초마다 잰 값.",
          "채택 제안은 같은인물·그림체·몸짓자유도 세 항목이 모두 나빠지지 않을 때만(채점표 비교는 별도).", ""]
    open(os.path.join(STUDY, f"인물비교_{pid}_점검표.md"), "w", encoding="utf-8").write("\n".join(L))
    log("점검표", os.path.join(STUDY, f"인물비교_{pid}_점검표.md")); return 0

# ---------- 자체검사 ----------
def self_test():
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    must(bucket("A three-quarter view, chest-up", VIEW_KW) == "비스듬" and bucket("seen in profile", VIEW_KW) == "옆" and bucket("zzz", VIEW_KW) == "미상", "각도 글 읽기")
    must(bucket("Chest-up shot", SHOT_KW) == "얼굴·가슴위" and bucket("full body", SHOT_KW) == "전신", "구도 글 읽기")
    must(exp_name("기본(결의)", ["기본", "웃음"]) == "기본" and exp_name("충격 흰자 눈", ["기본"]) == "충격 흰자 눈", "표정 이름 맞춤")
    ins = {"컷": {"k01c": {"등급": "통과"}, "k02c": {"등급": "통과"}, "k03a": {"등급": "조정"}}}
    sisa = {"결함": [{"번호": 3, "종류": "인물 판 불일치", "컷": "02-1(그림 k02c)", "설명": ""}, {"번호": 4, "종류": "소리", "컷": "k01c"}]}
    c, d = passed_cuts(ins, sisa)
    must(c == {"k01c"} and "k02c" in d, "시사 인물 결함이 있는 컷은 자료에서 뺌(소리 결함은 안 뺌)")
    rows = [{"인물": "sae", "컷": "k01c", "각도": "정면", "구도": "전신", "표정": "기본"}]
    t = tally("sae", rows, ["기본", "웃음"])
    must(t["판정"] == "부족" and t["모자란장수"] == 39 and any(s["칸"] == "웃음" and s["모자람"] == 3 for s in t["모자란칸"]), "40장 미만이면 부족 + 모자란 칸 목록")
    must(PID_MAP["sin"] == "rang", "세트의 sin 은 인물 설정 rang")
    must(decide_pause(100, 150, 0) is None and decide_pause(100, 150, 120) == "저장 뒤 끝냄" and decide_pause(100, 100 + PAUSE_WAIT + 1, 50) is not None, "멈춤 판단: 새 저장을 기다리되 한도에서 끊음")
    must(face_drop({"얼굴크기_기준대비": None}) and not face_drop({"얼굴크기_기준대비": 1.02}) and face_drop({"얼굴크기_기준대비": 1.6}), "얼굴 탈락 판단")
    print("자체 검사", "통과" if ok else "실패"); return ok

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    elif a[0] == "세기":
        r = count(tuple(a[1:]) or ("sae", "rang")); write_count(r)
        for t in r["인물"]: print(t["인물"], t["통과그림"], "장", t["판정"], "· 모자란 칸", len(t["모자란칸"]))
    elif a[0] == "학습" and len(a) > 1: sys.exit(main_train(a[1]))
    elif a[0] == "비교" and len(a) > 1: sys.exit(main_compare(a[1], a[2] if len(a) > 2 else None))
    else: print(__doc__)
