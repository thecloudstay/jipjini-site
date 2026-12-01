# -*- coding: utf-8 -*-
r"""세트 찍기 작업 줄 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 무대 감독, 세트 방식 시험 1).

한 장소씩(기존)
  {"작업": "실행", "파일": "세트찍기", "인자": ["식탁", "밤", "k08b", "k12e"]}   ← 장소·시간대·(덧붙일 컷 카메라들)
  {"작업": "실행", "파일": "세트찍기", "인자": ["부동산앞", "낮"]}
  {"작업": "실행", "파일": "세트찍기", "인자": ["점검"]}                        ← 블렌더·CC0 자산 묶음 있는지만

여럿 동시(2026-12-01 추가 — 블렌더 여러 개를 장소 단위로 나눠 동시에)
  {"작업": "실행", "파일": "세트찍기", "인자": ["여럿"]}                               ← 1화 모든 장소·모든 시간대, 동시 개수는 권장값
  {"작업": "실행", "파일": "세트찍기", "인자": ["여럿", "--동시", "3", "--장소", "식탁-방"]}  ← 목록은 「-」 또는 「,」로 잇기
  {"작업": "실행", "파일": "세트찍기", "인자": ["다시"]}                               ← 지난 묶음에서 실패·멈춘 장소(그 시간대)만
  {"작업": "실행", "파일": "세트찍기", "인자": ["동시시험"]}                           ← 동시 1·2·3 개로 같은 장소들을 찍어 권장값을 정함
  python 세트찍기.py 자체검사                                                         ← 가짜 일로 나눔·멈춤·줄임·다시·잠금 시험(블렌더 없이)
  공통 선택: --화 s01L · --시간 낮-밤(모든 장소에 같은 시간대만) · --그리기끔 · --기다림분 30 · --재시도 1

하는 일(한 장소·한 시간대)
  ① D:\art_train\세트\s01L_<장소>.json 을 읽어 여섯 각도(대원경·전경·중간·가까이·부감·낮은앙각) + 덧붙인 컷 카메라 촬영 주문을 만듦
  ② 찍기 — 블렌더(D:\art_train\blender\blender.exe)가 있으면 블렌더(자산창고 CC0 가구를 상자 자리에), 없으면 scene3d(형태 조각)
     → D:\art_train\입체\세트\s01L_<장소>_<시간>\ 에 각도마다 색·깊이·윤곽·셀·부위·가림 + 모음.png·부위모음.png·찍기_기록.json
  ③ 칠만 얹는 그림 주문(색 밑그림 세기 0.35·0.5, 덧붙인 컷은 지금 본편 값 0.8 도 — 전·후 비교) → D:\art_train\주문\<회차>.json
  ④ 그 주문을 그리는 요청을 D:\art_train\요청\ 에 스스로 넣음(대표 손 없이 이어짐). 「--그리기끔」 인자를 주면 넣지 않음.

여럿 동시의 규칙
  · 나눔: 장소 하나 = 일꾼 프로세스 하나(그 장소의 시간대를 차례로). 시간대가 많은 장소부터 띄움(식탁 4개가 맨 끝에 남지 않게).
  · 첫 장 먼저(작업방식 표준 2절): 첫 장소의 첫 시간대가 블렌더로 찍히고 경고(선 소음·식별 패스 미적용)가 없어야 나머지를 띄움.
  · 동시 개수: 「--동시」 > 기록\세트찍기_동시권장.json(동시시험이 정함) > 2. 상한 3.
  · 자원(second_lane.py 와 같은 판정): 게임 중이면 도는 일꾼을 모두 끝내고(그 시간대는 처음부터 다시) 기다림 — 「--기다림분」이 지나면
    묶음을 「멈춤」으로 남기고 끝남(「다시」로 이어 함). 본체 남은 메모리 3GB 아래면 새로 띄우지 않음, 1.5GB 아래면 가장 늦게 띄운
    일꾼을 끝내고 그 묶음 동안 동시 개수를 하나 줄임. 큰 그래픽 카드(3060) 남은 용량이 블렌더 하나 몫 + 300MB 보다 작아도 안 띄움.
    블렌더 하나 몫(메모리·그래픽 메모리)은 돌면서 잰 값으로 고쳐 감.
  · 창: 일꾼은 창 없이(CREATE_NO_WINDOW)·「보통 아래」 우선순위, 블렌더는 set_build 가 -b(배경)·창 없이 띄움.
  · 실패: 실패한 시간대만 묶음 끝에 「--재시도」번(기본 1) 다시. 그래도 실패면 상태에 남겨 「다시」로.
기록(D:\art_train\기록\)
  세트찍기.txt(실행 기록, 2000줄) · 세트찍기_시간.csv(묶음마다 한 줄: 동시·장소·장면·총초·실패·멈춤·최저메모리·그래픽최대)
  세트찍기_상태.json(지난 묶음의 장소·시간대별 결과 — 「다시」가 읽음) · 세트찍기_묶음\<묶음>\<장소>.txt·.json(일꾼 출력·결과)
  세트찍기_동시시험.csv·.md · 세트찍기_동시권장.json · 잠금 세트찍기.lock(띄운 프로세스가 죽었으면 죽은 잠금)
인증 키·비밀값은 다루지 않는다.
"""
import collections, csv, json, os, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import set_build as B

EP = "s01L"
WIN = os.name == "nt"
NOWIN = 0x08000000
BELOW = 0x00004000
MAX_N = 3                      # 대표 지시: 처음 2개, 여유 보고 3개까지
MIN_RAM_MB = 3072              # second_lane.MIN_RAM_MB 와 같음(새로 띄우지 않는 선)
HARD_RAM_MB = 1536             # 이 아래면 하나 끝내고 줄임
GPU_MARGIN_MB = 300
EST0 = {"램": 2048, "그래픽": 1500}   # 블렌더 하나 몫 첫 짐작(MB) — 돌면서 잰 값으로 바꿈
POLL = 5.0
GAME_POLL = 30.0
SPEEDUP_MIN = 0.10             # 동시시험: 하나 더 늘려 10% 넘게 빨라질 때만 권장값을 올림


# ───────────────────────── 한 장소·한 시간대(기존) ─────────────────────────
def one(place, t=None, extra=(), draw=True, order=True, out_root=None, ep=None):
    """→ (코드, 기록). 코드 0 성공 · 1 엔진 없음 · 2 세트 명세 없음."""
    ep = ep or EP
    sp = os.path.join(B.ART, "세트", f"{ep}_{place}.json")
    S = B._load(sp)
    if not S: print("세트 명세 없음", sp, flush=True); return 2, {"엔진": "없음", "까닭": "세트 명세 없음"}
    t = t or (S.get("시간대") or ["낮"])[0]
    J = B.shoot_order(S, t=t)
    for k in extra:
        c = (S.get("컷카메라") or {}).get(k)
        if not c or "자리" not in c: print("컷 카메라 없음", k, flush=True); continue
        J["카메라"].append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0,
                          "화면": [B.W0, B.H0], "id": f"{place}_컷{k}", "각도": f"컷 {k}"})
    tag = f"{ep}_{place}_{t}"; out = os.path.join(out_root or os.path.join(B.ART, "입체", "세트"), tag); os.makedirs(out, exist_ok=True)
    jp = os.path.join(out, "촬영.json"); B._dump(jp, J)
    led = os.path.join(B.ART, "자산창고", "자산창고_대장.json")
    r = B.shoot(sp, jp, out, "자동", led if os.path.exists(led) else None)
    print(json.dumps({k: v for k, v in r.items() if k != "장"}, ensure_ascii=False), flush=True)
    if r.get("엔진") in (None, "없음"): return 1, r
    if not order: return 0, r
    rn = f"{ep}_세트{place}{t}"
    po = B.paint_order(J, f"입체/세트/{tag}", rn, (0.35, 0.5))
    for c in J["카메라"]:   # 덧붙인 컷: 지금 본편 값(0.8)도 — 같은 세트 밑그림에서 세기만 다른 전·후
        if str(c.get("각도", "")).startswith("컷"):
            po["주문"] += B.paint_order(dict(J, 카메라=[c]), f"입체/세트/{tag}", rn, (0.8,))["주문"]
    B._dump(os.path.join(B.ART, "주문", rn + ".json"), po)
    print("주문", rn, len(po["주문"]), "장", flush=True)
    if draw:
        rq = os.path.join(B.ART, "요청", f"9_{rn}.json")
        with open(rq, "w", encoding="utf-8") as f: json.dump({"작업": "그리기", "회차": rn, "단계": "완성"}, f, ensure_ascii=False)
        print("요청 넣음", rq, flush=True)
    return 0, r


def main_single(a):
    if not a or a[0] == "점검": B.check(); return 0
    place, t = a[0], (a[1] if len(a) > 1 and not a[1].startswith("-") else None)
    extra = [x for x in a[2:] if x.startswith("k")]
    if "--뼈대인형" in a: os.environ["JJ_RIG"] = "1"   # 뼈대 인형으로 찍기(덩어리 인형 대신) — 시험은 도구/뼈대시험.py
    code, _ = one(place, t, extra, draw="--그리기끔" not in a)
    return code


# ───────────────────────── 바탕 ─────────────────────────
def P():
    rec = os.path.join(B.ART, "기록")
    return {"기록": rec, "글": os.path.join(rec, "세트찍기.txt"), "시간": os.path.join(rec, "세트찍기_시간.csv"),
            "상태": os.path.join(rec, "세트찍기_상태.json"), "묶음": os.path.join(rec, "세트찍기_묶음"),
            "잠금": os.path.join(rec, "세트찍기.lock"), "권장": os.path.join(rec, "세트찍기_동시권장.json"),
            "시험csv": os.path.join(rec, "세트찍기_동시시험.csv"), "시험md": os.path.join(rec, "세트찍기_동시시험.md")}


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


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def _list(v): return [x for x in str(v or "").replace(",", "-").split("-") if x] if v else None


def _lane():
    try:
        import second_lane as S
        return S
    except Exception: return None


# ───────────────────────── 자원 재기(자체검사가 바꿔 끼움) ─────────────────────────
def probe():
    """→ {"게임": bool, "램": 남은MB|None, "카드": {이름,전체MB,쓰는MB}|None, "블렌더": (개수, 합MB)}."""
    S = _lane(); r = {"게임": False, "램": None, "카드": None, "블렌더": blender_rss()}
    if os.environ.get("JJ_세트_자원무시"):   # 시험 상자 전용(대표 컴퓨터에서는 쓰지 않음): 게임·메모리 판정 없이 블렌더 메모리만 잼
        if S: r["램_참고"] = S.free_ram_mb()
        return r
    if S:
        try: r["게임"] = bool(S._game_rest(S.paths(B.ART)))
        except Exception: pass
        r["램"] = S.free_ram_mb()
        try:
            cards = S.parse_smi(S.smi_text())
            if cards:   # 큰 카드(3060 12GB) — 블렌더 EEVEE 가 화면 카드로 그림. 1050 은 둘째 줄 몫
                big = [c for c in cards if "3060" in c["이름"]] or [max(cards, key=lambda c: c["전체MB"])]
                r["카드"] = big[0]
        except Exception: pass
    return r


_RSS = {"때": 0.0, "값": (0, 0)}


def blender_rss(every=15.0):
    """지금 도는 블렌더(세트 찍기) 개수·합친 실제 메모리(MB). tasklist 는 무거워 15초에 한 번만(그 사이는 지난 값)."""
    if time.time() - _RSS["때"] < every: return _RSS["값"]
    _RSS["값"] = _rss_now(); _RSS["때"] = time.time(); return _RSS["값"]


def _rss_now():
    n, mb = 0, 0
    try:
        if WIN:
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq blender.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                                 errors="ignore", timeout=15, creationflags=NOWIN).stdout
            for ln in out.splitlines():
                c = [x.strip('"') for x in ln.split('","')]
                if len(c) >= 5 and c[0].lower().startswith("blender"):
                    n += 1; mb += int("".join(ch for ch in c[4] if ch.isdigit()) or 0) // 1024
        else:
            for d in os.listdir("/proc"):
                if not d.isdigit(): continue
                try:
                    cmd = open(f"/proc/{d}/cmdline", "rb").read().decode("utf-8", "ignore")
                    if "set_blender.py" not in cmd: continue   # 블렌더 본체(-P set_blender.py)만 — 일꾼 파이썬은 이 글이 없음
                    for ln in open(f"/proc/{d}/status"):
                        if ln.startswith("VmRSS:"): n += 1; mb += int(ln.split()[1]) // 1024
                except Exception: continue
    except Exception: pass
    return n, mb


# ───────────────────────── 일감 목록 ─────────────────────────
def jobs_for(ep, places=None, times=None):
    """→ [{"장소", "시간": [...]}] 시간대 많은 장소 먼저."""
    out = []
    names = places or [os.path.basename(p)[len(ep) + 1:-5] for p in sorted(_glob(os.path.join(B.ART, "세트", f"{ep}_*.json")))]
    for pl in names:
        S = B._load(os.path.join(B.ART, "세트", f"{ep}_{pl}.json"))
        if not isinstance(S, dict) or "방" not in S: continue
        ts = times or S.get("시간대") or ["낮"]
        out.append({"장소": pl, "시간": list(ts)})
    out.sort(key=lambda j: -len(j["시간"]))
    return out


def _glob(p):
    import glob
    return glob.glob(p)


# ───────────────────────── 일꾼 ─────────────────────────
def worker(a):
    """한장소 <장소> --시간 a-b --결과 <json> [--화] [--그리기끔] [--주문끔] [--출력 <폴더>]"""
    place = a[0]; times = _list(_arg(a, "--시간")) or [None]; res = _arg(a, "--결과"); ep = _arg(a, "--화", EP)
    R = {"장소": place, "pid": os.getpid(), "시작": time.time(), "시간": {}}
    fake = os.environ.get("JJ_세트_가짜일")   # 자체검사용: 블렌더 대신 이 초만큼 쉼
    for t in times:
        t0 = time.time()
        if fake:
            time.sleep(float(fake))
            if place == os.environ.get("JJ_세트_가짜죽음"): os._exit(3)
            flag = os.path.join(os.path.dirname(res), f"실패한번_{place}")
            bad = place in (os.environ.get("JJ_세트_가짜실패") or "").split("-") and not os.path.exists(flag)
            if bad: open(flag, "w").close()
            code, r = (1, {"엔진": "없음"}) if bad else (0, {"엔진": "블렌더", "장": []})
        else:
            try: code, r = one(place, t, draw="--그리기끔" not in a, order="--주문끔" not in a, out_root=_arg(a, "--출력"), ep=ep)
            except Exception as e: code, r = 3, {"엔진": "없음", "까닭": f"{type(e).__name__} {e}"}
        warn = [x.get("경고") for x in (r.get("장") or []) if x.get("경고")] + [x["id"] for x in (r.get("장") or []) if x.get("없음")]
        ok = code == 0 and r.get("엔진") == "블렌더"
        R["시간"][t or "기본"] = {"코드": code, "엔진": r.get("엔진"), "초": round(time.time() - t0, 1), "통과": ok and not warn,
                                 "경고": warn[:6], "까닭": r.get("까닭")}
        B._dump(res, R)   # 시간대 하나 끝날 때마다 — 조율자가 첫 장 점검·끊긴 뒤 남은 시간대 계산에 씀
    return 0 if all(v["통과"] for v in R["시간"].values()) else 1


def _spawn(cmd, logp):
    os.makedirs(os.path.dirname(logp), exist_ok=True)
    f = open(logp, "a", encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", JJ_ART=B.ART)
    kw = {"creationflags": NOWIN | BELOW} if WIN else {"start_new_session": True}
    pr = subprocess.Popen(cmd, cwd=HERE, env=env, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, close_fds=True, **kw)
    pr._log = f
    return pr


def _kill(pr):
    try:
        if WIN: subprocess.run(["taskkill", "/PID", str(pr.pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN)
        else:
            import signal
            os.killpg(pr.pid, signal.SIGKILL)
    except Exception: pass
    try: pr.wait(30)
    except Exception: pass
    try: pr._log.close()
    except Exception: pass


# ───────────────────────── 조율자 ─────────────────────────
def run_many(jobs, cap, bid, opt):
    """jobs 를 장소 단위 일꾼으로 동시에 돌림 → 결과 dict. opt: 그리기끔·주문끔·출력·화·기다림분·재시도·첫장·고정"""
    d = os.path.join(P()["묶음"], bid); os.makedirs(d, exist_ok=True)
    pend = collections.deque(dict(j, 시도=0) for j in jobs)
    run = {}                                   # 장소 → {"pr","t0","res","시간"}
    st = {j["장소"]: {t: "대기" for t in j["시간"]} for j in jobs}
    sec = {}; est = dict(EST0); cap_now = cap; hold = 0.0
    gate = bool(opt.get("첫장")); gate_place = jobs[0]["장소"] if jobs else None
    pk = {"카드": None, "_카드전체": None, "최대동시": 0, "최저램": None, "그래픽최대": None, "그래픽바탕": None, "블렌더하나램": 0}
    game_since = None; stopped = None; T0 = time.time()

    def remaining(name, j):
        R = B._load(run[name]["res"], {}) or {}
        return [t for t in j["시간"] if not (R.get("시간", {}).get(t or "기본") or {}).get("통과")]

    def reap(name, killed_why=None):
        it = run.pop(name); j = it["job"]
        if killed_why: _kill(it["pr"])
        else:
            try: it["pr"]._log.close()
            except Exception: pass
        R = B._load(it["res"], {}) or {}
        for t, v in (R.get("시간") or {}).items():
            st[name][t] = "끝" if v.get("통과") else "실패"; sec.setdefault(name, {})[t] = v.get("초")
        left = [t for t in j["시간"] if st[name].get(t) != "끝"]
        if not killed_why:   # 결과를 못 쓰고 죽은 일꾼(파이썬 오류·강제 종료)도 실패로
            for t in left: st[name][t] = "실패"
        if killed_why:
            for t in left: st[name][t] = killed_why
            pend.appendleft(dict(j, 시간=left)); log(f"{name}: {killed_why} — 남은 시간대 {left} 다시 줄에")
        elif left and j["시도"] < int(opt.get("재시도", 1)):
            pend.append(dict(j, 시간=left, 시도=j["시도"] + 1)); log(f"{name}: 실패 {left} — 묶음 끝에 다시({j['시도'] + 1}번째)")
        else:
            log(f"{name}: {'끝' if not left else '실패 ' + str(left)} · {round(time.time() - it['t0'], 1)}초")
        return R

    def start(j):
        name = j["장소"]; res = os.path.join(d, f"{name}.json")
        try: os.remove(res)
        except OSError: pass
        cmd = [sys.executable, "-u", os.path.abspath(__file__), "한장소", name, "--시간", "-".join(t for t in j["시간"] if t),
               "--결과", res, "--화", opt.get("화", EP)]
        for k in ("그리기끔", "주문끔"):
            if opt.get(k): cmd.append("--" + k)
        if opt.get("출력"): cmd += ["--출력", opt["출력"]]
        run[name] = {"pr": _spawn(cmd, os.path.join(d, f"{name}.txt")), "t0": time.time(), "res": res, "job": j}
        for t in j["시간"]: st[name][t] = "도는중"
        log(f"{name}: 띄움 {j['시간']} (동시 {len(run)}/{cap_now})")

    while pend or run:
        R = probe(); now = time.time()
        ram = R["램"]; card = R["카드"]; nb, bmb = R["블렌더"]
        lo = ram if ram is not None else R.get("램_참고")
        if lo is not None: pk["최저램"] = lo if pk["최저램"] is None else min(pk["최저램"], lo)
        if card:
            pk["카드"] = f"{card['이름']} {card['전체MB']}MB"; pk["_카드전체"] = card["전체MB"]
            if pk["그래픽바탕"] is None and not run: pk["그래픽바탕"] = card["쓰는MB"]
            pk["그래픽최대"] = max(pk["그래픽최대"] or 0, card["쓰는MB"])
        if nb: pk["블렌더하나램"] = max(pk["블렌더하나램"], bmb // nb); est["램"] = max(EST0["램"] // 2, pk["블렌더하나램"] + 256)
        if card and nb and pk["그래픽바탕"] is not None:
            est["그래픽"] = max(400, (card["쓰는MB"] - pk["그래픽바탕"]) // nb + 200)
        pk["최대동시"] = max(pk["최대동시"], len(run))
        # 게임 — 모두 끝내고 기다림
        if R["게임"]:
            if game_since is None:
                game_since = now
                for name in list(run): reap(name, "멈춤(게임)")
                log("게임 중 — 일꾼 모두 끝냄, 기다림")
            if now - game_since > float(opt.get("기다림분", 30)) * 60:
                stopped = "게임이 길어 멈춤"; break
            time.sleep(GAME_POLL); continue
        if game_since is not None: log(f"게임 끝 — {round(now - game_since)}초 쉬고 이어 감"); game_since = None
        # 메모리 바닥 — 가장 늦게 띄운 것 끝내고 하나 줄임
        if ram is not None and ram < HARD_RAM_MB and len(run) > 1:
            name = max(run, key=lambda n: run[n]["t0"])
            reap(name, "멈춤(메모리)"); cap_now = max(1, len(run)); hold = now + 60
            log(f"본체 남은 메모리 {ram}MB < {HARD_RAM_MB}MB — 동시 {cap_now} 로 줄임"); continue
        # 끝난 일꾼 거두기
        for name in [n for n, it in run.items() if it["pr"].poll() is not None]:
            Rw = reap(name)
            if gate and name == gate_place:
                gate = False
                if not any(v.get("통과") for v in (Rw.get("시간") or {}).values()):
                    stopped = "첫 장 탈락"; log(f"첫 장 탈락({name}) — 나머지 안 띄움: {Rw.get('시간')}")
        if stopped: break
        # 첫 장 점검: 첫 장소의 첫 시간대가 통과할 때까지 하나만
        if gate and gate_place in run:
            Rg = B._load(run[gate_place]["res"], {}) or {}
            v = next(iter((Rg.get("시간") or {}).values()), None)
            if v is not None:
                gate = False
                if not v.get("통과"):
                    stopped = "첫 장 탈락"; log(f"첫 장 탈락({gate_place}) {v}"); break
                log(f"첫 장 통과({gate_place} {round(v.get('초') or 0)}초) — 나머지 띄움")
        limit = 1 if gate else cap_now
        # 새로 띄우기
        while pend and len(run) < limit and now >= hold:
            if ram is not None:
                need = MIN_RAM_MB + (est["램"] if run else 0)
                if ram < need:
                    if not run: log(f"본체 남은 메모리 {ram}MB < {need}MB — 기다림")
                    break
            if card and run:
                free = card["전체MB"] - card["쓰는MB"]
                if free < est["그래픽"] + GPU_MARGIN_MB: break
            start(pend.popleft()); ram = None if ram is None else ram - est["램"]
            if card: card = dict(card, 쓰는MB=card["쓰는MB"] + est["그래픽"])
            if gate: break
        time.sleep(POLL)
    if stopped:
        for name in list(run): reap(name, "멈춤(" + stopped + ")")
        for j in pend:
            for t in j["시간"]:
                if st[j["장소"]].get(t) in ("대기", "도는중"): st[j["장소"]][t] = "멈춤(" + stopped + ")"
    tot = round(time.time() - T0, 1)
    scenes = sum(len(v) for v in st.values())
    fail = sum(1 for v in st.values() for s in v.values() if s == "실패")
    held = sum(1 for v in st.values() for s in v.values() if s.startswith("멈춤") or s in ("대기", "도는중"))
    return {"묶음": bid, "동시": cap, "장소": len(st), "장면": scenes, "총초": tot, "실패": fail, "멈춤": held, "멈춘까닭": stopped,
            "상태": st, "초": sec, "짐작": est, **pk}


def _lock():
    p = P()["잠금"]; os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        try: pid = int(open(p).read().strip() or 0)
        except Exception: pid = 0
        S = _lane()
        alive = S._alive(pid) if S else (time.time() - os.path.getmtime(p) < 6 * 3600)
        if alive: return False
        os.remove(p)
    try: fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: return False
    os.write(fd, str(os.getpid()).encode()); os.close(fd); return True


def _unlock():
    try: os.remove(P()["잠금"])
    except OSError: pass


TIME_HEAD = ["날짜", "묶음", "종류", "동시", "장소수", "장면수", "총초", "장면당초", "실패", "멈춤", "멈춘까닭", "최대동시", "최저남은메모리MB",
             "블렌더하나메모리MB", "그래픽바탕MB", "그래픽최대MB"]


def _time_row(r, kind):
    p = P()["시간"]; new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(TIME_HEAD)
        w.writerow([time.strftime("%Y-%m-%d %H:%M"), r["묶음"], kind, r["동시"], r["장소"], r["장면"], r["총초"],
                    round(r["총초"] / max(1, r["장면"]), 1), r["실패"], r["멈춤"], r["멈춘까닭"] or "", r["최대동시"], r["최저램"] or "",
                    r["블렌더하나램"] or "", r["그래픽바탕"] if r["그래픽바탕"] is not None else "", r["그래픽최대"] or ""])


def _cap(a):
    v = _arg(a, "--동시")
    if v and v.isdigit(): return max(1, min(MAX_N, int(v)))
    rec = B._load(P()["권장"], {}) or {}
    return max(1, min(MAX_N, int(rec.get("권장") or 2)))


def _opt(a):
    return {"그리기끔": "--그리기끔" in a, "화": _arg(a, "--화", EP), "기다림분": float(_arg(a, "--기다림분", 30)),
            "재시도": int(_arg(a, "--재시도", 1)), "첫장": "--첫장끔" not in a}


def _need_blender():
    if os.environ.get("JJ_세트_가짜일"): return True
    if B.blender_exe(): return True
    log("블렌더 없음(D:\\art_train\\blender\\blender.exe) — 여럿 동시는 블렌더 전용, 안 돌림"); return False


def cmd_many(a, jobs=None, kind="여럿"):
    if not _need_blender(): return 1
    if not _lock(): log("다른 세트 찍기 묶음이 도는 중 — 건너뜀"); return 0
    try:
        o = _opt(a); cap = _cap(a)
        jobs = jobs if jobs is not None else jobs_for(o["화"], _list(_arg(a, "--장소")), _list(_arg(a, "--시간")))
        if not jobs: log("찍을 세트 없음"); return 2
        bid = time.strftime("%Y%m%d_%H%M%S") + "_" + kind
        log(f"묶음 {bid}: 장소 {len(jobs)} · 장면 {sum(len(j['시간']) for j in jobs)} · 동시 {cap}")
        r = run_many(jobs, cap, bid, o)
        B._dump(P()["상태"], dict(r, 화=o["화"], 끝난때=time.strftime("%Y-%m-%d %H:%M:%S"), 그리기끔=o["그리기끔"]))
        _time_row(r, kind)
        log(f"묶음 {bid} 끝: 총 {r['총초']}초 · 장면 {r['장면']} · 실패 {r['실패']} · 멈춤 {r['멈춤']}" + (f" ({r['멈춘까닭']})" if r["멈춘까닭"] else ""))
        return 0 if not r["실패"] and not r["멈춤"] else 1
    finally: _unlock()


def cmd_again(a):
    s = B._load(P()["상태"], {}) or {}
    jobs = [{"장소": pl, "시간": [t for t, v in ts.items() if v != "끝"]} for pl, ts in (s.get("상태") or {}).items()]
    jobs = [j for j in jobs if j["시간"]]
    if not jobs: log("다시 찍을 장소 없음(지난 묶음 모두 끝)"); return 0
    jobs.sort(key=lambda j: -len(j["시간"]))
    log("다시: " + ", ".join(f"{j['장소']} {j['시간']}" for j in jobs))
    a = list(a) + (["--화", s["화"]] if s.get("화") and "--화" not in a else []) + (["--그리기끔"] if s.get("그리기끔") else [])
    return cmd_many(a, jobs, "다시")


# ───────────────────────── 동시시험(권장값 정하기) ─────────────────────────
def cmd_bench(a):
    """같은 장소들을 동시 1·2·3 개로 찍어 걸린 초·메모리를 재고 권장값을 정함. 주문·요청은 안 만듦, 출력은 입체\세트_동시시험\n<개수>."""
    if not _need_blender(): return 1
    if not _lock(): log("다른 세트 찍기 묶음이 도는 중 — 동시시험 건너뜀"); return 0
    try:
        o = _opt(a); ns = [max(1, min(MAX_N, int(x))) for x in (_list(_arg(a, "--개수")) or ["1", "2", "3"])]
        pl = _list(_arg(a, "--장소"))
        jobs = jobs_for(o["화"], pl, _list(_arg(a, "--시간")))
        if not pl:   # 기본: 장소마다 첫 시간대 하나씩(최대 6곳) — 장소 단위 나눔이 고르게 재지게
            jobs = [dict(j, 시간=j["시간"][:1]) for j in jobs][:6]
        rows = []
        for n in ns:
            outd = os.path.join(B.ART, "입체", "세트_동시시험", f"n{n}"); shutil.rmtree(outd, ignore_errors=True)
            oo = dict(o, 그리기끔=True, 주문끔=True, 출력=outd, 첫장=False, 재시도=0)
            bid = time.strftime("%Y%m%d_%H%M%S") + f"_시험{n}"
            log(f"동시시험 {n}개: 장소 {[j['장소'] for j in jobs]}")
            r = run_many(jobs, n, bid, oo); _time_row(r, f"시험{n}"); rows.append(r)
            log(f"동시시험 {n}개: {r['총초']}초 · 실패 {r['실패']} · 최저 남은 메모리 {r['최저램']}MB · 그래픽 최대 {r['그래픽최대'] or '-'}MB")
            if r["멈춘까닭"]: log("시험 멈춤 — 권장값 안 바꿈"); return 1
            if n == ns[0] and r["실패"]: log("동시 1개에서 실패 — 세트·블렌더부터 고칠 것, 시험 그만"); return 1
            time.sleep(10 if POLL >= 1 else 0.5)   # 블렌더가 메모리를 다 내놓을 틈
        rec = recommend(rows)
        B._dump(P()["권장"], rec); _bench_files(rows, rec)
        log(f"권장 동시 개수 {rec['권장']} — {rec['근거']}")
        return 0
    finally: _unlock()


def recommend(rows):
    """안전(실패 0·최저 남은 메모리 ≥ 3GB·그래픽 카드 여유 ≥ 300MB·실제로 그 개수가 돌았음) 중, 하나 늘릴 때 10% 넘게 빨라진 데까지."""
    ok = []
    for r in sorted(rows, key=lambda r: r["동시"]):
        why = []
        if r["실패"]: why.append("실패")
        if r["최저램"] is not None and r["최저램"] < MIN_RAM_MB: why.append(f"최저 남은 메모리 {r['최저램']}MB")
        if r.get("_카드전체") and r["그래픽최대"] and r["_카드전체"] - r["그래픽최대"] < GPU_MARGIN_MB: why.append("그래픽 메모리 바닥")
        if r["최대동시"] < r["동시"]: why.append(f"실제 동시 {r['최대동시']}개만 돎(자원 막힘)")
        r["_탈락"] = why
        if not why: ok.append(r)
    if not ok: return {"권장": 1, "근거": "모든 동시 개수가 안전선 넘음 — 하나씩", "날짜": time.strftime("%Y-%m-%d")}
    best = ok[0]
    for r in ok[1:]:
        if r["총초"] <= best["총초"] * (1 - SPEEDUP_MIN): best = r
    base = next((r for r in rows if r["동시"] == 1), rows[0])
    return {"권장": best["동시"], "날짜": time.strftime("%Y-%m-%d"),
            "근거": f"동시 {best['동시']}개 {best['총초']}초(1개 {base['총초']}초 대비 {round(base['총초'] / max(1, best['총초']), 2)}배), "
                    f"하나 더 늘려 {int(SPEEDUP_MIN * 100)}% 넘게 빨라지지 않으면 멈춤",
            "표": [{k: r[k] for k in ("동시", "총초", "장면", "실패", "최대동시", "최저램", "블렌더하나램", "그래픽바탕", "그래픽최대")} | {"탈락": r["_탈락"]} for r in rows]}


def _bench_files(rows, rec):
    p = P()
    new = not os.path.exists(p["시험csv"])
    with open(p["시험csv"], "a", encoding="utf-8-sig" if new else "utf-8", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["날짜", "동시", "장면", "총초", "장면당초", "1개대비배", "실패", "실제최대동시", "최저남은메모리MB", "블렌더하나메모리MB", "그래픽최대MB", "탈락까닭", "권장"])
        b = rows[0]["총초"]
        for r in rows:
            w.writerow([rec["날짜"], r["동시"], r["장면"], r["총초"], round(r["총초"] / max(1, r["장면"]), 1), round(b / max(1, r["총초"]), 2), r["실패"],
                        r["최대동시"], r["최저램"] or "", r["블렌더하나램"] or "", r["그래픽최대"] or "", " · ".join(r["_탈락"]), "권장" if r["동시"] == rec["권장"] else ""])
    ln = [f"# 세트 찍기 동시 개수 시험 {time.strftime('%Y-%m-%d %H:%M')}", "",
          "| 동시 | 장면 | 걸린 초 | 장면당 초 | 1개 대비 | 실패 | 최저 남은 메모리(MB) | 블렌더 하나 메모리(MB) | 그래픽 최대(MB) | 탈락 까닭 |",
          "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    b = rows[0]["총초"]
    for r in rows:
        ln.append(f"| {r['동시']} | {r['장면']} | {r['총초']} | {round(r['총초'] / max(1, r['장면']), 1)} | {round(b / max(1, r['총초']), 2)}배 | {r['실패']} | "
                  f"{r['최저램'] or '-'} | {r['블렌더하나램'] or '-'} | {r['그래픽최대'] or '-'} | {' · '.join(r['_탈락']) or '-'} |")
    ln += ["", f"권장: 동시 {rec['권장']}개 — {rec['근거']}", ""]
    with open(p["시험md"], "w", encoding="utf-8") as f: f.write("\n".join(ln))


# ───────────────────────── 자체검사(가짜 일, 블렌더 없이) ─────────────────────────
def selftest():
    global probe
    d = tempfile.mkdtemp(prefix="세트찍기_"); B.ART = d
    os.environ["JJ_ART"] = d; os.environ["JJ_세트_가짜일"] = "1.2"
    global POLL, GAME_POLL; POLL = 0.2; GAME_POLL = 0.2
    os.makedirs(os.path.join(d, "세트"))
    for pl, ts in (("식탁", ["밤", "일출", "새벽"]), ("방", ["밤"]), ("현관", ["오후"]), ("거실", ["아침"]), ("아파트앞", ["새벽", "오후"])):
        B._dump(os.path.join(d, "세트", f"s01L_{pl}.json"), {"화": "s01L", "장소": pl, "방": {}, "시간대": ts})
    bad = []; real = probe

    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    state = {"게임": False, "램": 16000, "카드": {"이름": "RTX 3060", "전체MB": 12288, "쓰는MB": 2000}}
    seen = {"최대": 0}

    def fake():
        return {"게임": state["게임"], "램": state["램"], "카드": dict(state["카드"]), "블렌더": (0, 0)}
    probe = fake
    try:
        jobs = jobs_for("s01L")
        must(jobs[0]["장소"] == "식탁" and len(jobs) == 5, f"일감 {len(jobs)}곳, 시간대 많은 식탁 먼저")
        # 가: 동시 2, 방이 한 번 실패 → 묶음 안에서 다시
        os.environ["JJ_세트_가짜실패"] = "방"
        t0 = time.time(); code = cmd_many(["--동시", "2"]); dt = time.time() - t0
        s = B._load(P()["상태"])
        must(code == 0 and s["실패"] == 0 and s["상태"]["방"]["밤"] == "끝", f"방 한 번 실패 → 묶음 끝에 다시 찍어 끝 (코드 {code})")
        must(s["최대동시"] == 2, f"동시 최대 {s['최대동시']}개(상한 2)")
        must(dt < 9 * 1.2, f"장면 8+1개 × 1.2초를 2개로 {round(dt, 1)}초(하나씩이면 10.8초 넘음)")
        rows = list(csv.reader(open(P()["시간"], encoding="utf-8-sig")))
        must(rows[0] == TIME_HEAD and rows[1][2] == "여럿" and float(rows[1][6]) > 0, f"시간 기록 한 줄 총 {rows[1][6]}초")
        # 나: 계속 실패(재시도 0) → 상태에 남김 → 「다시」는 그 장소·시간대만
        os.environ["JJ_세트_가짜실패"] = "현관"
        for f in _glob(os.path.join(P()["묶음"], "*", "실패한번_*")): os.remove(f)
        cmd_many(["--동시", "3", "--재시도", "0"]); s = B._load(P()["상태"])
        must(s["상태"]["현관"]["오후"] == "실패" and s["실패"] == 1, "재시도 0 이면 현관 실패로 남음")
        os.environ["JJ_세트_가짜실패"] = ""
        t0 = time.time(); cmd_again([]); s = B._load(P()["상태"])
        must(list(s["상태"]) == ["현관"] and s["실패"] == 0, f"다시: 현관 오후만 찍음 {s['상태']}")
        # 다: 메모리 바닥 → 하나 끝내고 줄임
        state["램"] = 16000

        k = {"n": 0}

        def low():   # 첫 장(1.2초) 뒤 둘이 도는 때(약 3초째) 한 번 바닥
            r = fake(); k["n"] += 1
            if k["n"] == 15: r["램"] = 1000
            return r
        probe = low; cmd_many(["--동시", "2", "--첫장끔"]); s = B._load(P()["상태"]); probe = fake
        must(s["실패"] == 0 and s["멈춤"] == 0, "메모리 바닥에서 하나 끝냈다가 남은 시간대를 다시 찍어 모두 끝")
        must("메모리" in open(P()["글"], encoding="utf-8").read(), "메모리 줄임 기록")
        # 라: 게임 → 모두 멈춤, 기다림 한도 지나면 멈춤으로 남기고 「다시」로 이어 함
        cnt = {"n": 0}

        def gaming():
            r = fake(); cnt["n"] += 1
            if cnt["n"] > 8: r["게임"] = True
            return r
        probe = gaming; cmd_many(["--동시", "2", "--기다림분", "0.01"]); s = B._load(P()["상태"]); probe = fake
        must(s["멈춘까닭"] == "게임이 길어 멈춤" and s["멈춤"] > 0, f"게임 중 멈춤 {s['멈춤']}장면 남김")
        cmd_again([]); s = B._load(P()["상태"])
        must(s["실패"] == 0 and s["멈춤"] == 0, "게임 끝난 뒤 「다시」로 남은 장면 마침")
        # 마: 메모리가 처음부터 모자라면 하나만
        state["램"] = MIN_RAM_MB + 500; cmd_many(["--동시", "3"]); s = B._load(P()["상태"]); state["램"] = 16000
        must(s["최대동시"] == 1, f"남은 메모리 {MIN_RAM_MB + 500}MB 면 하나만 돎(최대 {s['최대동시']})")
        # 바: 그래픽 메모리가 모자라면 하나만
        state["카드"]["쓰는MB"] = 12288 - 1500; cmd_many(["--동시", "3"]); s = B._load(P()["상태"]); state["카드"]["쓰는MB"] = 2000
        must(s["최대동시"] == 1, f"3060 남은 1500MB 면 하나만(최대 {s['최대동시']})")
        # 사: 잠금
        open(P()["잠금"], "w").write(str(os.getpid()))
        must(cmd_many(["--동시", "2"]) == 0 and "다른 세트 찍기" in open(P()["글"], encoding="utf-8").read(), "잠금이 있으면 건너뜀")
        os.remove(P()["잠금"])
        # 아: 동시시험 → 권장값·표
        os.environ["JJ_세트_가짜일"] = "1.0"
        cmd_bench(["--개수", "1-2-3"]); rec = B._load(P()["권장"])
        must(rec and rec["권장"] in (2, 3) and os.path.exists(P()["시험md"]), f"동시시험 권장 {rec and rec['권장']} · {rec and rec['근거']}")
        print(open(P()["시험md"], encoding="utf-8").read())
        # 차: 결과를 못 쓰고 죽은 일꾼도 실패로 셈
        os.environ["JJ_세트_가짜죽음"] = "거실"
        cmd_many(["--동시", "2", "--재시도", "0"]); s = B._load(P()["상태"]); os.environ["JJ_세트_가짜죽음"] = ""
        must(s["상태"]["거실"]["아침"] == "실패" and s["실패"] == 1, f"죽은 일꾼의 장면은 실패 {s['상태']['거실']}")
        # 자: 첫 장 탈락 → 나머지 안 띄움
        os.environ["JJ_세트_가짜일"] = "0.5"; os.environ["JJ_세트_가짜실패"] = "식탁"
        for f in _glob(os.path.join(P()["묶음"], "*", "실패한번_*")): os.remove(f)
        code = cmd_many(["--동시", "3"]); s = B._load(P()["상태"]); os.environ["JJ_세트_가짜실패"] = ""
        must(s["멈춘까닭"] == "첫 장 탈락" and s["최대동시"] == 1 and code == 1, f"첫 장 탈락이면 나머지 안 띄움(최대 {s['최대동시']})")
        src = open(os.path.abspath(__file__), encoding="utf-8").read()
        must('"creationflags": NOWIN | BELOW' in src and "stdout=f" in src, "일꾼은 창 없이(CREATE_NO_WINDOW)·보통 아래·출력은 파일로")
    finally:
        probe = real; print("임시 폴더", d); shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    c = a[0] if a else "점검"
    if c == "여럿": return cmd_many(a[1:])
    if c == "다시": return cmd_again(a[1:])
    if c == "동시시험": return cmd_bench(a[1:])
    if c == "한장소": return worker(a[1:])
    if c == "자체검사": return selftest()
    return main_single(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
