# -*- coding: utf-8 -*-
r"""줄 진행기 — 컷마다 씨앗 한 장씩 그리고 바로 판정, 요청 넣기·줄 감시는 프로그램이 (2026-12-03 SDK작업 줄진행기, 대표 「2~5 어서 적용」).

모델(에이전트)이 줄을 보고 요청을 넣지 않는다. 이 프로그램이:
  ① 컷 목록을 읽어 컷마다 씨앗 1장짜리 주문을 만들고(여러 컷을 한 요청에 묶음 — 모델 올리기 한 번에 여러 장)
  ② 내 요청을 늘 1~2건 줄에 채워 둔다(판정을 기다리는 동안 3060 이 놀지 않게 컷을 두 요청에 엇갈려 넣음)
  ③ 요청이 끝나면 그림마다 판정을 부른다: 1단 등신선별(도구\등신선별.py — 있으면) → 2단 오퍼스 눈검수(에이전트호출, 그림·인형층·눈금 사본·기준 문단만)
  ④ 쓸 것 → 기록\컷그리기\눈검수_쓸것.jsonl 에 더하고 그 컷 끝 · 못 쓸 것 → 보류\못씀_1203\<원래 경로> 로 옮기고 다음 씨앗(최대 3장, 다 탈락이면 「막힘」)
  ⑤ 모든 일은 진행 기록(jsonl)에 한 줄씩. 멈췄다 다시 켜도 기록에서 이어 감(끝난 컷 건너뜀, 넣어 둔 요청은 끝날 때까지 지켜봄).
  ⑥ 내 요청을 남(감독 등)이 줄에서 치우면(15분 동안 줄·진행·끝난 기록 어디에도 없음) 그 컷은 「치워짐」으로 끝내고 다시 넣지 않음.

쓰기 (창 없이: pythonw)
  pythonw 줄진행기.py <컷목록.json> [--기록 <진행.jsonl>] [--모의] [--가짜판정] [--한번]
  멈추기: 진행 기록 옆에 <진행 기록 이름>.멈춤 파일을 만들면 다음 바퀴에 물러남(넣어 둔 요청은 그대로 — 다시 켜면 이어 지켜봄)
  --모의      그림 서버·요청\ 를 쓰지 않음. 진행 기록 폴더\모의\ 아래에 가짜 줄(요청·주문·결과·보류)을 두고 가짜 3060 이 견본 그림을 베껴 「그림」.
  --가짜판정  오퍼스를 부르지 않고 컷의 「모의판정」 목록(없으면 못 쓸 것 → 쓸 것)대로 판정.
  --한번      한 바퀴만 돌고 끝(점검용).

컷 목록 파일
  {"이름": "시험2",                    # 요청·주문 이름에 붙는 짧은 꼬리(글자·숫자)
   "실행": "깊이제어시험",              # (꼭) 주문을 돌릴 도구(코드\도구\<이름>.py — 덧칠 0). null 이면 {"작업": "큐원"} 요청(주문서점검 거침)
   "요청칸": {"먼저": true},             # (선택) 요청에 붙일 줄 칸(먼저·새치기·공정·끼어들기만)
   "묶음최대": 4, "줄최대": 2, "씨앗최대": 3,   # 묶음최대: 요청 하나에 넣는 컷 수(시험은 5장 이내 — 대표 19:37)
   "컷": [{"컷": "k08b", "층": "배우",                       # 층: 배우 | 배경
           "틀주문": "<주문\ 안 이름>", "틀id": "<그 주문의 그림 id>",   # 주문 틀(읽기만 — 틀 주문은 고치지 않음)
           "씨앗": [91001, 91002, 91003],
           "인형층": "입체/D배우층/k08b_인형층.png",          # (선택) 판정용. 없으면 틀의 「인형층」
           "지도": "입체/...셀.png",                          # (선택) 배경 판정용. 없으면 틀의 「3D배경」·「배치」
           "고침": {…}, "머리고침": {…},                      # (선택) 틀 항목·주문 머리에 덮어쓸 칸
           "모의견본": "<png>", "모의판정": ["못 쓸 것", "쓸 것"]}]}
"""
import argparse, copy, glob, io, json, math, os, re, shutil, subprocess, sys, threading, time, traceback

ART = r"D:\art_train"
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PY313 = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python313\python.exe")
TICK = 5
JUDGE_MAX = 3          # 동시에 부르는 판정 수
LOST_SEC = 900         # 줄에도 없고 돌지도 않고 끝난 기록도 없는 채 이만큼 지나면 「사라짐」
JUDGE_SIDE = 1600      # 판정 사본 긴 변

# ── 판정 기준(눈검수전수와 같음 — 대표 15:39 · 16:05) ─────────────────────────────
CRIT_ACTOR = """배우 층(흰 바탕 인물) 판정 기준 — 하나라도 어기면 「못 쓸 것」:
1. 등신: 온몸이 보이면 키 ÷ 머리 높이(머리카락 꼭대기~턱)가 4.0~5.0. 허리 위만 보이면 턱~허리가 머리 높이의 1.8배 이하. 눈금 사본(빨간 눈금 20px, 숫자는 원본 y)으로 직접 재어 숫자로 적는다. 잴 수 없으면 못 쓸 것.
2. 어깨 너비 ≤ 머리 너비.
3. 인형층과 같은 방향(몸·얼굴이 향한 쪽)·같은 크기(키 차이 15% 안)·같은 자리(발·몸 중심이 인형 자리). 다르면 「크기 다름」 등으로 못 쓸 것(크기 맞춤으로 살리지 않음).
4. 옷·머리·눈 색이 아래 인물 규칙과 같다. 인물 수가 인형 수와 같다.
5. 그림자·바닥·배경·글자가 없고(흰 바탕), 손·발·머리가 화면 끝에서 잘리지 않았다(인형도 잘린 컷이면 같은 만큼은 됨)."""
CRIT_BG = """배경 층 판정 기준 — 하나라도 어기면 「못 쓸 것」:
1. 지도(3D 셀 지도)에 없는 물건을 지어 넣지 않았다(문·창·가구·외투·냉장고·부스·전봇대 등).
2. 지도의 구도(카메라 높이·방향, 벽·바닥 선, 물건 자리)를 따랐다.
3. 지도에 차가 있으면 차로 그렸다(다른 물건·찌그러진 덩어리 아님).
4. 글자·간판 글씨·도장·긁힘·사람이 없다."""
ANSWER = '답은 맨 끝에 한 줄 JSON 만: {"판정": "쓸 것" 또는 "못 쓸 것", "까닭": "한 줄", "등신": {"인물": 숫자, ...}} (배경이면 등신은 {}). 다른 파일을 만들거나 고치지 않는다.'


def now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def _jl(p):
    try: return json.load(io.open(p, encoding="utf-8"))
    except Exception: return None


def _alive(pid):
    try:
        import ctypes
        k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        c = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(c)); k.CloseHandle(h)
        return bool(ok) and c.value == 259
    except Exception: return False


def ap(p, root=ART):
    if not p: return None
    return p if os.path.isabs(p) else os.path.join(root, p.replace("/", os.sep))


def shrink(src, dst, side=JUDGE_SIDE):
    from PIL import Image
    im = Image.open(src); k = min(1.0, side / max(im.size))
    if im.mode not in ("RGB", "RGBA"): im = im.convert("RGBA")
    if im.mode == "RGBA":
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg.convert("RGB")
    if k < 1: im = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS)
    os.makedirs(os.path.dirname(dst), exist_ok=True); im.save(dst); return dst


class Runner:
    def __init__(self, listfile, log=None, mock=False, fake_judge=False):
        self.listfile = os.path.abspath(listfile)
        self.L = json.load(io.open(self.listfile, encoding="utf-8"))
        self.tag = str(self.L.get("이름") or "x")
        assert re.match(r"^[0-9A-Za-z가-힣]{1,12}$", self.tag), "「이름」은 글자·숫자 12자 안"
        self.log = os.path.abspath(log or os.path.splitext(self.listfile)[0] + "_진행.jsonl")
        self.dir = os.path.dirname(self.log)
        self.mock, self.fake = mock, fake_judge
        assert "실행" in self.L, "컷 목록에 「실행」(주문을 돌릴 도구 이름, 예: 깊이제어시험 — null 이면 큐원 요청)을 적을 것"
        self.driver = self.L["실행"]
        self.req_extra = {k: v for k, v in (self.L.get("요청칸") or {}).items() if k in ("먼저", "새치기", "공정", "끼어들기")}
        self.batch_max = int(self.L.get("묶음최대") or 4)
        self.line_max = int(self.L.get("줄최대") or 2)
        self.seed_max = int(self.L.get("씨앗최대") or 3)
        self.lost = float(self.L.get("사라짐초") or LOST_SEC)   # 시험용으로 줄일 수 있음
        if mock:
            b = os.path.join(self.dir, "모의")
            self.root = b; self.req = os.path.join(b, "요청"); self.orders = os.path.join(b, "주문")
            self.result = os.path.join(b, "결과"); self.hold = os.path.join(b, "보류", "못씀_1203"); self.use = os.path.join(b, "눈검수_쓸것.jsonl")
        else:
            self.root = ART; self.req = os.path.join(ART, "요청"); self.orders = os.path.join(ART, "주문")
            self.result = os.path.join(ART, "결과"); self.hold = os.path.join(ART, "보류", "못씀_1203")
            self.use = os.path.join(ART, "기록", "컷그리기", "눈검수_쓸것.jsonl")
        for d in (self.req, os.path.join(self.req, "기록"), self.orders, self.result, self.hold, os.path.dirname(self.use)): os.makedirs(d, exist_ok=True)
        self.lk = threading.Lock()
        self.cuts = {}
        for i, c in enumerate(self.L.get("컷") or []):
            k = f"{c['컷']}_{c.get('층', '배우')}"
            if k in self.cuts: k += f"_{i}"
            self.cuts[k] = dict(c, 키=k, 층=c.get("층", "배우"))
        self.judging = {}       # (키, 씨앗) → 스레드
        self.fin_off = 0; self.finished = {}   # 끝난작업.jsonl 이름 → 마지막 기록
        self.seen_run = {}      # 요청 → 처음 「도는 중」을 본 때
        self.unknown_since = {}

    # ── 기록 ──
    def ev(self, **kw):
        kw = dict({"때": now()}, **kw)
        with self.lk:
            with io.open(self.log, "a", encoding="utf-8") as f: f.write(json.dumps(kw, ensure_ascii=False) + "\n")
        return kw

    def say(self, msg):
        try:
            with io.open(self.log[:-6] + ".log", "a", encoding="utf-8") as f: f.write(now() + " " + msg + "\n")
        except Exception: pass
        try:
            if sys.stdout: print(now()[11:], msg, flush=True)
        except Exception: pass

    def events(self):
        out = []
        try:
            for l in io.open(self.log, encoding="utf-8"):
                try: out.append(json.loads(l))
                except Exception: pass
        except FileNotFoundError: pass
        return out

    def state(self):
        """진행 기록 → 요청·컷 상태(다시 켜도 이어 가는 바탕)."""
        R, C = {}, {k: {"시도": {}, "판정": {}, "끝": None, "다시": {}} for k in self.cuts}
        nreq = 0
        for e in self.events():
            w = e.get("일")
            if w == "요청넣음":
                nreq = max(nreq, int(e.get("번호") or 0))
                R[e["요청"]] = {"회차": e["회차"], "컷들": list(e["컷들"]), "끝": False, "넣은때": e["때"], "머리": e.get("머리")}
            elif w == "요청더함" and e["요청"] in R: R[e["요청"]]["컷들"] += e["컷들"]
            elif w == "요청끝" and e["요청"] in R:
                r = R[e["요청"]]; r["끝"] = True; r["결과"] = e.get("결과")
                for x in r["컷들"]:
                    if x["키"] not in C: continue
                    g = (e.get("그림") or {}).get(x["키"])
                    if g: C[x["키"]]["시도"][x["씨앗"]] = g
                    else: C[x["키"]]["다시"][x["씨앗"]] = C[x["키"]]["다시"].get(x["씨앗"], 0) + 1   # 안 그려짐 — 같은 씨앗을 한 번 더(두 번 안 되면 버림)
            elif w == "판정" and e.get("키") in C:
                C[e["키"]]["판정"][e["씨앗"]] = e
            elif w == "컷끝" and e.get("키") in C: C[e["키"]]["끝"] = e.get("상태")
        for k, c in C.items():
            fl = {x["씨앗"] for r in R.values() if not r["끝"] for x in r["컷들"] if x["키"] == k}
            c["도는씨앗"] = fl
            used = set(c["판정"]) | set(c["시도"]) | fl | set(c["다시"])
            seeds = list(self.cuts[k].get("씨앗") or [])[:self.seed_max]
            c["다음씨앗"] = next((s for s in seeds if s not in used), None)
            c["판정대기"] = [s for s in c["시도"] if s not in c["판정"]]
            c["다시할씨앗"] = sorted(s for s, n in c["다시"].items() if n < 2 and s not in c["시도"] and s not in c["판정"] and s not in fl)
            c["버린씨앗"] = sorted(s for s, n in c["다시"].items() if n >= 2 and s not in c["시도"])
        return R, C, nreq

    # ── 주문·요청 ──
    def template(self, cut):
        o = _jl(os.path.join(ART, "주문", cut["틀주문"] + ".json"))
        assert o, f"틀 주문 없음: {cut['틀주문']}"
        item = next((g for g in o.get("그림") or [] if g.get("id") == cut["틀id"]), None)
        assert item, f"틀 id 없음: {cut['틀주문']} · {cut['틀id']}"
        head = {k: v for k, v in o.items() if k != "그림"}
        head.update(cut.get("머리고침") or {}); head["변형끔"] = True
        item = dict(copy.deepcopy(item), **(cut.get("고침") or {}))
        return head, item

    def sig(self, cut):
        head, _ = self.template(cut)
        h = {k: v for k, v in head.items() if k not in ("설명",)}
        return json.dumps([cut.get("실행", self.driver), h], ensure_ascii=False, sort_keys=True)

    def item_for(self, cut, seed):
        head, item = self.template(cut)
        stem = re.sub(r"-씨\d+$", "", item["id"])
        item["id"] = f"{stem}-줄{seed}"; item["씨앗"] = int(seed)
        item["비고"] = f"줄진행기 {self.tag} · {cut['키']} · 씨앗 {seed}"
        return head, item

    def write_order(self, rn, cuts_seeds):
        head = None; items = []
        for k, s in cuts_seeds:
            h, it = self.item_for(self.cuts[k], s); head = head or h; items.append(it)
        o = dict(head, 그림=items)
        o["설명"] = f"줄진행기({self.tag}) 자동 주문 — 컷마다 씨앗 1장, 덧칠 0(도구 {self.driver}). 틀: " + ", ".join(sorted({self.cuts[k]['틀주문'] for k, _ in cuts_seeds}))
        p = os.path.join(self.orders, rn + ".json")
        with io.open(p + ".쓰는중", "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, indent=1)
        os.replace(p + ".쓰는중", p)
        return [{"키": k, "씨앗": s, "id": it["id"]} for (k, s), it in zip(cuts_seeds, items)]

    def put_request(self, nreq, cuts_seeds):
        n = nreq + 1
        rn = f"줄{self.tag}_{n:02d}"; name = "9_" + rn
        assert SAFE.match(rn) and SAFE.match(name)
        drv = self.cuts[cuts_seeds[0][0]].get("실행", self.driver)
        lst = self.write_order(rn, cuts_seeds)
        j = {"작업": "실행", "파일": drv, "인자": [rn]} if drv else {"작업": "큐원", "회차": rn, "단계": "완성"}
        j.update(self.req_extra)
        p = os.path.join(self.req, name + ".json")
        with io.open(p + ".쓰는중", "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False)
        os.replace(p + ".쓰는중", p)
        self.ev(일="요청넣음", 요청=name, 회차=rn, 번호=n, 컷들=lst, 요청본문=j)
        self.say(f"요청 넣음 {name}: " + ", ".join(f"{k}/{s}" for k, s in cuts_seeds))
        return name

    def add_to_request(self, name, rn, old, cuts_seeds):
        """아직 줄에서 기다리는 내 요청의 주문에 컷을 더함(요청 파일은 그대로 — 줄 순서 유지)."""
        if not os.path.exists(os.path.join(self.req, name + ".json")): return False
        allp = [(x["키"], x["씨앗"]) for x in old] + list(cuts_seeds)
        lst = self.write_order(rn, allp)
        if not os.path.exists(os.path.join(self.req, name + ".json")):
            self.say(f"{name}: 더하는 사이 시작됨 — 더한 컷은 안 그려졌으면 같은 씨앗으로 다시")
        new = lst[len(old):]
        self.ev(일="요청더함", 요청=name, 컷들=new)
        self.say(f"요청 더함 {name}: " + ", ".join(f"{k}/{s}" for k, s in cuts_seeds))
        return True

    # ── 요청 상태 ──
    def read_finished(self):
        p = os.path.join(self.req, "기록", "끝난작업.jsonl")
        try:
            with open(p, "rb") as f:
                if self.fin_off == 0:   # 처음엔 끝 2MB 만
                    f.seek(0, 2); z = f.tell(); self.fin_off = max(0, z - 2_000_000)
                f.seek(self.fin_off); b = f.read()
        except FileNotFoundError: return
        k = b.rfind(b"\n")
        if k < 0: return
        self.fin_off += k + 1
        for l in b[:k].decode("utf-8", "replace").splitlines():
            try: j = json.loads(l)
            except Exception: continue
            if j.get("이름"): self.finished[j["이름"]] = j

    def req_status(self, name, depth=0):
        """→ ("줄"|"도는중"|"끝"|"모름", 결과)."""
        if os.path.exists(os.path.join(self.req, name + ".json")): return "줄", None
        r = _jl(os.path.join(self.req, "진행중.json")) or {}
        if r.get("이름") == name: self.seen_run.setdefault(name, now()); return "도는중", None
        f = self.finished.get(name)
        if f:
            nxt = f.get("다시세움")   # 처리기가 실패 뒤 바로 한 번 다시 넣은 요청(<이름>_실패재시도) — 그것이 끝날 때까지 기다림
            if nxt and depth < 3:
                st, res = self.req_status(nxt, depth + 1)
                if st != "모름": return st, res
                if time.time() - self._t(f.get("끝난때")) < self.lost: return "도는중", None
            return "끝", f.get("결과") or "모름"
        return "모름", None

    @staticmethod
    def _t(s):
        try: return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
        except Exception: return time.time()

    def image_of(self, rn, rid, layer):
        d = os.path.join(self.result, rn + "_평가용", "완성")
        for p in ([os.path.join(d, rid + "_흰바탕.png")] if layer == "배우" else []) + [os.path.join(d, rid + ".png")]:
            if os.path.exists(p): return p
        return None

    # ── 판정 ──
    def judge_thread(self, k, seed, img, rn, rid):
        try: self._judge(k, seed, img, rn, rid)
        except Exception as e:
            self.say(f"판정 오류 {k}/{seed}: {type(e).__name__} {e}\n{traceback.format_exc()[-800:]}")
            self.ev(일="판정", 키=k, 씨앗=seed, 그림=img, 판정="못 쓸 것", 까닭=f"판정 오류({type(e).__name__}) — 옮기지 않음", 단=0, 옮김=False)

    def _stage1(self, img):
        """1단 등신선별(도구\\등신선별.py — 다른 일꾼이 만드는 중. 없거나 답을 못 읽으면 None)."""
        tool = os.path.join(TOOLS, "등신선별.py")
        if not os.path.exists(tool): return None
        try:
            r = subprocess.run([PY313, "-X", "utf8", tool, img], capture_output=True, timeout=300, creationflags=NOWIN, cwd=ART)
            for l in r.stdout.decode("utf-8", "replace").splitlines():
                l = l.strip()
                if not l.startswith("{"): continue
                try: j = json.loads(l)
                except Exception: continue
                v = str(j.get("판정") or "")
                if "탈락" in v and "확실" in v:
                    return {"판정": "못 쓸 것", "까닭": "등신선별 탈락 확실: " + str(j.get("까닭") or j.get("등신") or "")[:120], "등신": j.get("등신"), "단": 1}
            return None
        except Exception as e:
            self.say(f"1단 등신선별 못 부름: {type(e).__name__} {str(e)[:100]}"); return None

    def _rules(self):
        try:
            t = io.open(os.path.join(ART, "노하우", "인물_규칙.md"), encoding="utf-8").read()
            a = t.find("## 2."); b = t.find("## 3.")
            return t[a:b].strip() if a >= 0 else ""
        except Exception: return ""

    def _stage2(self, k, seed, img, rn, rid):
        cut = self.cuts[k]; head, item = self.template(cut)
        jd = os.path.join(self.dir, "판정사본", rn); os.makedirs(jd, exist_ok=True)
        pics = []
        if cut["층"] == "배우":
            import 눈금자_등신재기 as RU
            doll = ap(cut.get("인형층") or item.get("인형층"))
            r = RU.ruler(img, jd, doll if doll and os.path.exists(doll) else None, JUDGE_SIDE, stem=rid)
            pics.append(("그림(줄인 사본, 눈금·사람 상자 — 숫자는 원본 화소 y)", r["자사본"]))
            if r.get("인형자사본"): pics.append(("인형층(같은 눈금 — 인물 자리·크기·방향의 기준)", r["인형자사본"]))
            else: pics.append(("인형층 없음 — 방향·크기 대조는 못 함(그 밖의 기준으로만)", None))
            crit = CRIT_ACTOR + "\n\n인물 규칙(노하우\\인물_규칙.md 2절):\n" + self._rules()
            who = item.get("인물"); also = item.get("함께")
            note = f"이 컷의 인물: {who}" + (f" + 함께 {also}" if also else "")
        else:
            pics.append(("그림(줄인 사본)", shrink(img, os.path.join(jd, rid + "_그림.png"))))
            mp = ap(cut.get("지도") or item.get("3D배경") or item.get("배치"))
            if mp and os.path.exists(mp): pics.append(("지도(3D 셀 지도 — 물건·구도의 기준)", shrink(mp, os.path.join(jd, rid + "_지도.png"))))
            crit = CRIT_BG; note = f"이 컷: {cut['컷']} 배경"
        lines = "\n".join(f"- {d}: {p}" for d, p in pics if p) + "".join(f"\n- {d}" for d, p in pics if not p)
        prompt = (f"그림 한 장을 판정한다. Read 로 아래 그림만 열어 본다(다른 파일은 열지 않음).\n{lines}\n\n{note} · 컷 {cut['컷']} · 씨앗 {seed}\n\n{crit}\n\n"
                  f"짧게 보고 바로 답한다. {ANSWER}")
        import 에이전트호출 as AG
        cost = 0.0; text = ""
        for _ in range(2):
            text, c, rc = AG.run(prompt, model="opus", cwd=ART, add_dirs=(ART,), allowed=("Read",), disallowed=("Write", "Edit", "Bash", "NotebookEdit"),
                                 timeout=900, permission_mode="default", max_turns=8)
            cost += c
            v = self._parse(text)
            if v: return dict(v, 단=2, 비용=round(cost, 4), 답=text[-300:])
        return {"판정": "못 쓸 것", "까닭": "판정 답을 못 읽음 — 옮기지 않음", "단": 2, "비용": round(cost, 4), "옮김": False, "답": text[-300:]}

    @staticmethod
    def _parse(text):
        for m in reversed(list(re.finditer(r"\{[^{}]*(\{[^{}]*\}[^{}]*)?\}", text or ""))):
            try: j = json.loads(m.group(0))
            except Exception: continue
            v = str(j.get("판정") or "").replace(" ", "")
            if v in ("쓸것", "못쓸것"): return {"판정": "쓸 것" if v == "쓸것" else "못 쓸 것", "까닭": str(j.get("까닭") or "")[:200], "등신": j.get("등신")}
        return None

    def _fake(self, k, seed):
        cut = self.cuts[k]; seeds = list(cut.get("씨앗") or [])
        plan = cut.get("모의판정") or ["못 쓸 것", "쓸 것"]
        i = seeds.index(seed) if seed in seeds else 0
        time.sleep(float(self.L.get("모의판정초") or 3))
        return {"판정": plan[min(i, len(plan) - 1)], "까닭": "가짜 판정(모의)", "단": 9, "비용": 0.0}

    def _judge(self, k, seed, img, rn, rid):
        cut = self.cuts[k]; t0 = time.time()
        v = None
        if cut["층"] == "배우" and not self.fake: v = self._stage1(img)
        if not v: v = self._fake(k, seed) if self.fake else self._stage2(k, seed, img, rn, rid)
        moved = []
        if v["판정"] == "쓸 것":
            rec = {"때": now(), "컷": cut["컷"], "층": cut["층"], "그림id": rid, "본파일": img, "판정": "쓸 것", "까닭": v.get("까닭"), "등신": v.get("등신"),
                   "회차": rn, "씨앗": seed, "판정자": "줄진행기 " + ("가짜" if self.fake else "opus"), "단": v.get("단")}
            with self.lk:
                with io.open(self.use, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        elif v.get("옮김", True):
            moved = self.move_bad(img, rid, cut, v.get("까닭"))
        self.ev(일="판정", 키=k, 씨앗=seed, 그림=img, 판정=v["판정"], 까닭=v.get("까닭"), 등신=v.get("등신"), 단=v.get("단"), 비용=v.get("비용", 0.0),
                초=round(time.time() - t0, 1), 옮긴곳=moved, 답=v.get("답"))
        self.say(f"판정 {k}/{seed}: {v['판정']} — {v.get('까닭')}")

    def move_bad(self, img, rid, cut, why):
        """못 쓸 것: 같은 id 의 짝 파일까지 보류\\못씀_1203\\<원래 경로> 로(삭제 아님, 되돌리기 목록 남김)."""
        d = os.path.dirname(img); out = []
        for suf in (".png", ".json", "_흰바탕.png", "_인물자리.png", "_원본.png", "_자세.json", "_되돌리기전.png"):
            p = os.path.join(d, rid + suf)
            if not os.path.exists(p): continue
            q = os.path.join(self.hold, os.path.relpath(p, self.root))
            os.makedirs(os.path.dirname(q), exist_ok=True); shutil.move(p, q); out.append(q)
            with self.lk:
                with io.open(os.path.join(self.hold, "줄진행기_옮긴목록.jsonl"), "a", encoding="utf-8") as f:
                    f.write(json.dumps({"때": now(), "원래": p, "옮긴곳": q, "컷": cut["컷"], "층": cut["층"], "까닭": why}, ensure_ascii=False) + "\n")
        return out

    # ── 한 바퀴 ──
    def tick(self):
        self.read_finished()
        R, C, nreq = self.state()
        # ① 끝난 내 요청 → 그림 모으기
        for name, r in R.items():
            if r["끝"]: continue
            st, res = self.req_status(name)
            if st in ("줄", "도는중"): self.unknown_since.pop(name, None); continue
            if st == "모름":
                t = self.unknown_since.setdefault(name, time.time())
                if time.time() - t < self.lost: continue
                res = "사라짐"
            imgs = {x["키"]: self.image_of(r["회차"], x["id"], self.cuts[x["키"]]["층"]) for x in r["컷들"] if x["키"] in self.cuts}
            self.ev(일="요청끝", 요청=name, 결과=res, 그림=imgs, 시작본때=self.seen_run.get(name))
            self.say(f"요청 끝 {name}({res}): 그림 {sum(1 for v in imgs.values() if v)}/{len(imgs)}")
            if res == "사라짐":   # 남(감독 등)이 줄에서 치운 요청 — 그 뜻을 따라 그 컷은 다시 넣지 않음(12-03 19:55 옛 방식 요청 치움)
                for x in r["컷들"]:
                    if x["키"] in self.cuts and not imgs.get(x["키"]):
                        self.ev(일="컷끝", 키=x["키"], 상태="치워짐", 까닭=f"요청 {name} 이 줄에서 치워짐 — 다시 넣지 않음"); self.say(f"컷 치워짐 {x['키']}")
        R, C, nreq = self.state()
        # ② 판정 부르기
        for k, c in C.items():
            if c["끝"]: continue
            for s in c["판정대기"]:
                key = (k, s)
                if key in self.judging and self.judging[key].is_alive(): continue
                if key in self.judging: continue   # 끝난 스레드 — 다음 바퀴 기록에 판정이 보임
                if sum(t.is_alive() for t in self.judging.values()) >= JUDGE_MAX: break
                rn, rid = next(((r["회차"], x["id"]) for r in R.values() for x in r["컷들"] if x["키"] == k and x["씨앗"] == s), (None, None))
                th = threading.Thread(target=self.judge_thread, args=(k, s, c["시도"][s], rn, rid), daemon=True)
                self.judging[key] = th; th.start()
        # ③ 컷 끝 판단
        for k, c in C.items():
            if c["끝"]: continue
            ok = [s for s, v in c["판정"].items() if v.get("판정") == "쓸 것"]
            if ok:
                self.ev(일="컷끝", 키=k, 상태="통과", 씨앗=ok[0], 장수=len(c["판정"])); self.say(f"컷 통과 {k} ({len(c['판정'])}장째)"); c["끝"] = "통과"
            elif c["다음씨앗"] is None and not c["도는씨앗"] and not c["판정대기"] and not c["다시할씨앗"]:
                self.ev(일="컷끝", 키=k, 상태="막힘", 장수=len(c["판정"]), 버린씨앗=c["버린씨앗"]); self.say(f"컷 막힘 {k} ({len(c['판정'])}장 다 탈락)"); c["끝"] = "막힘"
        # ④ 줄 채우기 — 판단 없는 일(프로그램)
        ready = []
        for k, c in C.items():
            if c["끝"] or c["도는씨앗"] or c["판정대기"]: continue
            s = c["다시할씨앗"][0] if c["다시할씨앗"] else c["다음씨앗"]
            if s is not None: ready.append((k, s))
        if ready:
            open_r = [(n, r) for n, r in R.items() if not r["끝"]]
            active = sum(1 for c in C.values() if not c["끝"])
            by_sig = {}
            for k, s in ready: by_sig.setdefault(self.sig(self.cuts[k]), []).append((k, s))
            for sg, lst in by_sig.items():
                while lst and len(open_r) < self.line_max:
                    cap = self.batch_max if open_r else max(1, min(self.batch_max, math.ceil(active / 2)))
                    take, lst = lst[:cap], lst[cap:]
                    name = self.put_request(nreq, take); nreq += 1
                    open_r.append((name, {"회차": f"줄{self.tag}_{nreq:02d}", "컷들": [{"키": a, "씨앗": b} for a, b in take], "끝": False}))
                if lst:   # 줄이 찼으면 아직 기다리는 내 요청(같은 틀)에 더함
                    for n, r in open_r:
                        if len(lst) == 0: break
                        if not os.path.exists(os.path.join(self.req, n + ".json")): continue
                        if r.get("컷들") and self.sig(self.cuts[r["컷들"][0]["키"]]) != sg: continue
                        room = self.batch_max - len(r["컷들"])
                        if room <= 0: continue
                        take, lst = lst[:room], lst[room:]
                        if self.add_to_request(n, r["회차"], r["컷들"], take): r["컷들"] = r["컷들"] + [{"키": a, "씨앗": b} for a, b in take]
        R, C, _ = self.state()
        done = all(c["끝"] for c in C.values()) and not any(not r["끝"] for r in R.values()) and not any(t.is_alive() for t in self.judging.values())
        return done, R, C

    def summary(self, R, C, t0):
        ev = self.events()
        drawn = sum(len(c["시도"]) for c in C.values())
        cost = round(sum(float(e.get("비용") or 0) for e in ev if e.get("일") == "판정"), 4)
        s = {"컷": len(C), "통과": sum(1 for c in C.values() if c["끝"] == "통과"), "막힘": sum(1 for c in C.values() if c["끝"] == "막힘"),
             "치워짐": sum(1 for c in C.values() if c["끝"] == "치워짐"),
             "그린장": drawn, "컷당장": round(drawn / max(1, len(C)), 2), "요청수": len(R), "판정비용달러": cost,
             "1단탈락": sum(1 for e in ev if e.get("일") == "판정" and e.get("단") == 1)}
        if t0: s["걸린초"] = round(time.time() - t0)
        return s

    def run(self, once=False):
        pidf = self.log[:-6] + ".pid"
        old = _jl(pidf) or {}
        if old.get("pid") and old.get("pid") != os.getpid() and _alive(old["pid"]): self.say(f"이미 도는 중(pid {old['pid']}) — 물러남"); return 2
        json.dump({"pid": os.getpid(), "시작": now()}, open(pidf, "w", encoding="utf-8"))
        stop = self.log[:-6] + ".멈춤"
        self.ev(일="켜짐", pid=os.getpid(), 모의=self.mock, 가짜판정=self.fake, 컷목록=self.listfile)
        t0 = time.time(); mock = MockGPU(self) if self.mock else None
        if mock: mock.start()
        try:
            while True:
                if os.path.exists(stop): self.ev(일="멈춤", 까닭="멈춤 파일"); self.say("멈춤 파일 — 물러남(넣어 둔 요청은 그대로)"); return 0
                done, R, C = self.tick()
                if done:
                    s = self.summary(R, C, t0)
                    if mock: s.update(mock.report())
                    self.ev(일="끝", 요약=s); self.say("끝 " + json.dumps(s, ensure_ascii=False)); return 0
                if once: return 0
                time.sleep(TICK)
        except Exception as e:
            self.ev(일="오류", 글=f"{type(e).__name__} {e}", 자리=traceback.format_exc()[-1500:]); self.say(traceback.format_exc()); return 1
        finally:
            if mock: mock.stop = True
            try: os.remove(pidf)
            except OSError: pass


class MockGPU(threading.Thread):
    """가짜 3060(모의 모드): 모의\\요청\\ 의 요청을 수정 시각 순으로 하나씩 「그림」 — 주문을 읽어 견본 그림을 베끼고 끝난작업.jsonl 을 씀.
    줄이 빈 시간(진행기가 아직 안 끝났는데 할 요청이 없음)을 잼 → 미리 채워 두기가 되는지 시험."""
    def __init__(self, R):
        super().__init__(daemon=True); self.R = R; self.stop = False
        self.idle = 0.0; self.busy = 0.0; self.jobs = 0; self.images = 0
        self.load = float(R.L.get("모의올리기초") or 3); self.per = float(R.L.get("모의그리기초") or 2)

    def run(self):
        req = self.R.req
        while not self.stop:
            fs = sorted((p for p in glob.glob(os.path.join(req, "*.json")) if os.path.basename(p) not in ("진행중.json", "감시중.json")), key=os.path.getmtime)
            if not fs: time.sleep(0.5); self.idle += 0.5; continue
            p = fs[0]; name = os.path.basename(p)[:-5]; j = _jl(p) or {}
            if any(name.endswith(f"_{int(n):02d}") for n in self.R.L.get("모의치움") or []):   # 감독이 요청을 보류로 치우는 것 흉내
                os.makedirs(os.path.join(req, "보류"), exist_ok=True); shutil.move(p, os.path.join(req, "보류", os.path.basename(p))); continue
            os.makedirs(os.path.join(req, "끝"), exist_ok=True)
            shutil.move(p, os.path.join(req, "끝", os.path.basename(p)))
            t0 = time.time(); st = now()
            json.dump({"이름": name, "요청": j, "pid": os.getpid(), "시작": st}, open(os.path.join(req, "진행중.json"), "w", encoding="utf-8"), ensure_ascii=False)
            time.sleep(self.load)
            rn = (j.get("인자") or [j.get("회차")])[0]
            o = _jl(os.path.join(self.R.orders, rn + ".json")) or {}
            out = os.path.join(self.R.result, rn + "_평가용", "완성"); os.makedirs(out, exist_ok=True)
            for g in o.get("그림") or []:
                cut = next((c for c in self.R.cuts.values() if g.get("비고", "").find(" " + c["키"] + " ") >= 0), None)
                src = ap((cut or {}).get("모의견본")) or os.path.join(ART, "규격서", "인물", "sae_큐원기준.png")
                time.sleep(self.per)
                if cut and cut.get("모의안그림") and int(g["씨앗"]) in cut["모의안그림"]: continue   # 안 그려지는 장 흉내
                shutil.copyfile(src, os.path.join(out, g["id"] + ".png"))
                if (cut or {}).get("층", "배우") == "배우": shutil.copyfile(src, os.path.join(out, g["id"] + "_흰바탕.png"))
                json.dump({"씨앗": g["씨앗"], "모의": True}, open(os.path.join(out, g["id"] + ".json"), "w", encoding="utf-8"))
                self.images += 1
            try: os.remove(os.path.join(req, "진행중.json"))
            except OSError: pass
            with io.open(os.path.join(req, "기록", "끝난작업.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"이름": name, "요청": j, "줄": "그림", "시작": st, "끝난때": now(), "결과": "성공", "종료값": 0}, ensure_ascii=False) + "\n")
            self.busy += time.time() - t0; self.jobs += 1

    def report(self):
        return {"모의3060일한초": round(self.busy, 1), "모의3060빈초": round(self.idle, 1), "모의요청수": self.jobs, "모의그린장": self.images,
                "모의3060쓴비율": round(self.busy / max(0.1, self.busy + self.idle), 3)}


def main(argv=None):
    a = argparse.ArgumentParser(description="줄 진행기")
    a.add_argument("목록"); a.add_argument("--기록"); a.add_argument("--모의", action="store_true")
    a.add_argument("--가짜판정", action="store_true"); a.add_argument("--한번", action="store_true")
    x = a.parse_args(argv)
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    return Runner(x.목록, x.기록, x.모의, x.가짜판정).run(once=x.한번)


if __name__ == "__main__":
    sys.exit(main())
