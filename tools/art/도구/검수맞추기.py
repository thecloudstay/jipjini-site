# -*- coding: utf-8 -*-
r"""검수맞추기 — 노하우 장부(검수기\장부.jsonl) 전체를 배경지도대조 항목 + 그림결함검사.check_bg 수치로 재서,
항목마다 Claude 눈검수의 합격/탈락을 얼마나 가르는지(분류별 적중·헛걸림) 표로 내고 문턱을 제안한다.
(2026-12-03 검수기 1단계, SDK 에이전트 B. 모델·그래픽 장치 안 씀. 합격선.json 은 건드리지 않음 — 제안만.)

원칙(대표 뜻): 합격 기준을 낮추지 않는다 — 기계는 사람 눈과 같은 기준으로 본다.
  · 걸림선 = 합격본(서로 다른 그림)이 한 장도 넘지 않는 값의 바깥 → 장부 위 헛걸림 0. 걸림은 그 선을 넘을 때만.
  · 통과선 = 그 항목이 겨냥한 탈락 분류가 한 장도 들어오지 않은 값의 안쪽.
  · 한 장씩 빼고 다시 잡는 검증(빼고맞추기)으로 「새 그림에서의」 헛걸림·놓침을 어림.
  · 걸림선에는 여유(MARGIN)를 둠: 합격본 최악값 + 0.25 × (최악값 − 합격 중앙값).
  · 항목은 「걸림쓰기」(빼고맞추기 헛걸림 0 · 적중 2장 이상) / 「통과쓰기」(합격본의 20% 이상이 통과선 안 · AUC 0.7 이상)로 고름.
  · 통과 판정은 필수 분류(지어넣음·붉은도장·구도어긋남·덩어리그대로·사람들어감)마다 통과쓰기 항목이 하나 이상 있고 모두 통과선 안일 때만.
    그렇지 않으면 「모름」(Claude 눈검수 몫).

장부가 늘면 다시 돌리면 문턱이 다시 잡힌다(잰 값은 그림 해시·지도·코드판으로 캐시 — 새 그림만 잼).

쓰는 법:  python 검수맞추기.py [--장부 <장부.jsonl>] [--일꾼 4]
결과:     D:\art_train\검수기\맞추기_결과.json(문턱·항목별 표·빼고맞추기 판정표) · 맞추기_결과.md · 재기_캐시.jsonl
"""
import hashlib, json, math, os, sys, time
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import 배경지도대조 as B

ART = B.ART
KB = os.path.join(ART, "검수기")
LEDGER = os.path.join(KB, "장부.jsonl")
CACHE = os.path.join(KB, "재기_캐시.jsonl")
OUTJ = os.path.join(KB, "맞추기_결과.json")
OUTM = os.path.join(KB, "맞추기_결과.md")

STRICT_FROM = 40   # 이 이슈 번호부터의 합격 = 원본 크기·확대판으로 본 합격(이슈 32: 썸네일로는 도장·작은 지어넣음이 안 보임)
MUST = ["지어넣음", "붉은도장", "구도어긋남", "덩어리그대로", "사람들어감"]
CATS = MUST + ["질감얼룩", "지도깨짐"]
# 항목 → (방향, 겨냥 분류)
ITEMS = {
    "빈면_새면적_25": ("큰게나쁨", ["지어넣음"]), "빈면_최대덩어리_25": ("큰게나쁨", ["지어넣음"]),
    "빈면_새면적_40": ("큰게나쁨", ["지어넣음"]), "빈면_최대덩어리_40": ("큰게나쁨", ["지어넣음"]),
    "빈면_새면적_60": ("큰게나쁨", ["지어넣음"]), "빈면_최대덩어리_60": ("큰게나쁨", ["지어넣음"]),
    "빈면색_새면적_8": ("큰게나쁨", ["지어넣음"]), "빈면색_최대덩어리_8": ("큰게나쁨", ["지어넣음"]),
    "빈면색_새면적_14": ("큰게나쁨", ["지어넣음"]), "빈면색_최대덩어리_14": ("큰게나쁨", ["지어넣음"]),
    "빈면색_새면적_22": ("큰게나쁨", ["지어넣음"]), "빈면색_최대덩어리_22": ("큰게나쁨", ["지어넣음"]),
    "빈면_새선밀도": ("큰게나쁨", ["지어넣음"]),
    "도장_수_강": ("큰게나쁨", ["붉은도장"]), "도장_최대_강": ("큰게나쁨", ["붉은도장"]),
    "도장_수_약": ("큰게나쁨", ["붉은도장"]), "도장_최대_약": ("큰게나쁨", ["붉은도장"]),
    "구도_명암상관": ("작은게나쁨", ["구도어긋남"]), "구도_윤곽상관": ("작은게나쁨", ["구도어긋남"]),
    "구도_윤곽따름": ("작은게나쁨", ["구도어긋남"]), "비율어긋남": ("큰게나쁨", ["구도어긋남", "사람들어감"]),
    "셀그대로비": ("큰게나쁨", ["덩어리그대로"]), "셀그대로_최대덩어리": ("큰게나쁨", ["덩어리그대로"]),
    "결거칠기": ("큰게나쁨", ["질감얼룩"]), "사람후보_최대": ("큰게나쁨", ["사람들어감"]),
    "기존_뭉갬면적": ("큰게나쁨", ["덩어리그대로"]), "기존_뭉갬_최대덩어리": ("큰게나쁨", ["덩어리그대로"]),
    "기존_엄격선따름": ("작은게나쁨", ["구도어긋남"]), "기존_새선비": ("큰게나쁨", ["지어넣음", "구도어긋남"]),
}


def code_ver():
    h = hashlib.md5()
    for f in ("배경지도대조.py", "그림결함검사.py"):
        try:
            with open(os.path.join(HERE, f), "rb") as fh: h.update(fh.read())
        except Exception: pass
    h.update(json.dumps(B.P, sort_keys=True, ensure_ascii=False).encode()); return h.hexdigest()[:10]


def _one(job):
    key, png, mp, ol, hole = job
    t = time.time()
    try:
        r = B.measure(png, mp, ol); r = B.with_check_bg(png, mp, ol, hole, r)
        return {"키": key, "수치": r["수치"], "상자": r.get("상자"), "메모": r.get("메모"), "초": round(time.time() - t, 2)}
    except Exception as e:
        return {"키": key, "수치": {}, "메모": [f"못 잼 {type(e).__name__} {e}"], "초": round(time.time() - t, 2)}


def load_cache():
    c = {}
    if os.path.exists(CACHE):
        for l in open(CACHE, encoding="utf-8"):
            try: d = json.loads(l); c[d["키"]] = d
            except Exception: pass
    return c


def measure_all(rows, workers):
    ver = code_ver(); cache = load_cache(); jobs, seen = [], set()
    for r in rows:
        r["_키"] = f"{r['해시']}|{os.path.normcase(r['지도'])}|{ver}"
        if r["_키"] in cache or r["_키"] in seen: continue
        seen.add(r["_키"]); jobs.append((r["_키"], r["그림"], r["지도"], r["윤곽"], r.get("가림")))
    print(f"잴 그림 {len(jobs)}장 (캐시 {len(rows) - len(jobs)})", flush=True)
    if jobs:
        out = []
        if workers > 1:
            from multiprocessing import Pool
            with Pool(workers) as pool:
                for i, d in enumerate(pool.imap_unordered(_one, jobs, chunksize=4), 1):
                    out.append(d)
                    if i % 50 == 0: print(f"  {i}/{len(jobs)}", flush=True)
        else:
            out = [_one(j) for j in jobs]
        with open(CACHE, "a", encoding="utf-8") as f:
            for d in out: f.write(json.dumps(d, ensure_ascii=False) + "\n"); cache[d["키"]] = d
    for r in rows: r["수치"] = (cache.get(r["_키"]) or {}).get("수치") or {}
    return ver


def samples(R):
    """서로 다른 그림(해시) 하나에 한 표본: 판정 · 분류 합 · 수치 · 대표 줄."""
    g = defaultdict(list)
    for r in R:
        if r.get("있음") and r.get("지도있음") and r.get("해시"): g[r["해시"]].append(r)
    S = []
    for h, rs in g.items():
        v = "탈락" if any(x["판정"] == "탈락" for x in rs) else "합격"
        cs = sorted({c for x in rs for c in x["분류"] if not c.startswith("그밖")}) if v == "탈락" else []
        rep = next((x for x in rs if x.get("대표")), rs[0])
        iss = [int(m) for x in rs for m in __import__("re").findall(r"이슈 (\d+)", x["출처"])]
        S.append({"해시": h, "판정": v, "엄격": bool(v == "합격" and iss and min(iss) >= STRICT_FROM), "분류": cs, "수치": rep["수치"], "그림": rep["그림"], "엔진": rep.get("엔진"), "줄수": len(rs), "출처": rep["출처"]})
    return S


def auc(pos, neg):
    """pos(탈락)가 neg(합격)보다 「나쁜 쪽」에 있을 확률(같으면 반)."""
    if not pos or not neg: return None
    a = np.array(pos)[:, None]; b = np.array(neg)[None, :]
    return float(((a > b).sum() + 0.5 * (a == b).sum()) / (len(pos) * len(neg)))


def thresholds(S, items=ITEMS):
    """표본 → 항목별 문턱·표. 값은 모두 「클수록 나쁨」으로 바꿔 셈(작은게나쁨은 부호 뒤집음)."""
    TH = {}
    for k, (way, tgt) in items.items():
        sg = -1.0 if way == "작은게나쁨" else 1.0
        P = [sg * s["수치"][k] for s in S if s["판정"] == "합격" and s["수치"].get(k) is not None]
        F = [sg * s["수치"][k] for s in S if s["판정"] == "탈락" and s["수치"].get(k) is not None]
        FT = [sg * s["수치"][k] for s in S if s["판정"] == "탈락" and set(tgt) & set(s["분류"]) and s["수치"].get(k) is not None]
        if not P or not FT: TH[k] = {"방향": way, "겨냥": tgt, "걸림선": None, "통과선": None, "표본": [len(P), len(F)]}; continue
        fail_line = fline(P)                     # 합격본 최악값 + 여유 — 넘으면 걸림
        pass_line = min(FT)                      # 겨냥 분류 탈락 최선값 — 이보다 좋으면 통과
        TH[k] = {"방향": way, "겨냥": tgt, "걸림선": round(sg * fail_line, 5), "통과선": round(sg * pass_line, 5),
                 "_fl": fail_line, "_pl": pass_line, "표본": [len(P), len(F)],
                 "AUC_겨냥": auc(FT, P), "AUC_모든탈락": auc(F, P),
                 "적중_겨냥": sum(1 for x in FT if x > fail_line), "겨냥수": len(FT),
                 "적중_모든탈락": sum(1 for x in F if x > fail_line),
                 "합격_통과선안": sum(1 for x in P if x < pass_line), "합격수": len(P)}
    return TH


PER_CAT = 2     # 분류마다 걸림에 쓰는 항목 수 상한
MARGIN = 0.25   # 걸림선 여유: 합격본 최악값에서 (최악값 − 합격 중앙값)의 이만큼 더 바깥 — 새 합격본이 최악값을 조금 넘어도 안 걸리게


def fline(P):
    P = sorted(P); return P[-1] + MARGIN * (P[-1] - P[len(P) // 2])


def hits(S, k, line, sg):
    return [s for s in S if s["수치"].get(k) is not None and sg * s["수치"][k] > line]


def loo(S, k, way, tgt):
    """한 장씩 빼고 걸림선을 다시 잡아 그 장을 판정 → (합격본 헛걸림 수, 겨냥 탈락 적중 수)."""
    sg = -1.0 if way == "작은게나쁨" else 1.0
    vals = [(sg * s["수치"][k], s) for s in S if s["수치"].get(k) is not None]
    P = [v for v, s in vals if s["판정"] == "합격"]
    if len(P) < 3: return None, None
    fa = 0
    for i, v in enumerate(P):
        if v > fline(P[:i] + P[i + 1:]): fa += 1
    line = fline(P)
    ht = sum(1 for v, s in vals if s["판정"] == "탈락" and set(tgt) & set(s["분류"]) and v > line)
    return fa, ht


def choose(S, TH):
    for k, t in TH.items():
        if t.get("걸림선") is None: t["걸림쓰기"] = t["통과쓰기"] = t["쓰기"] = False; continue
        fa, ht = loo(S, k, t["방향"], t["겨냥"]); t["빼고_헛걸림"] = fa; t["빼고_적중"] = ht
        t["걸림쓰기"] = bool(fa == 0 and t["적중_겨냥"] >= 2)
        t["통과쓰기"] = bool(t["합격_통과선안"] >= 0.2 * t["합격수"] and (t.get("AUC_겨냥") or 0) >= 0.7)
    # 겨냥 분류마다 걸림쓰기 항목은 적중이 큰 것 둘까지만(항목이 많을수록 헛걸림이 쌓임 — 빼고맞추기로 확인)
    for c in CATS:
        cand = sorted([k for k, t in TH.items() if t.get("걸림쓰기") and t["겨냥"][0] == c], key=lambda k: (-TH[k]["적중_겨냥"], -(TH[k].get("AUC_겨냥") or 0)))
        for k in cand[PER_CAT:]: TH[k]["걸림쓰기"] = False; TH[k]["걸림쓰기_뺀까닭"] = f"{c} 겨냥 항목이 {PER_CAT}개 넘음"
    for t in TH.values(): t["쓰기"] = bool(t.get("걸림쓰기") or t.get("통과쓰기"))


def judge(v, TH):
    """배경지도대조.judge 와 같은 뜻이나 걸림쓰기·통과쓰기·필수 분류를 따짐 → (판정, 근거)."""
    hit, unsure, cover = [], [], set()
    for k, t in TH.items():
        x = v.get(k); sg = -1.0 if t["방향"] == "작은게나쁨" else 1.0
        if t.get("걸림쓰기") and x is not None and sg * x > t["_fl"]:
            hit.append(f"{k} {x} (걸림선 {t['걸림선']} 바깥 · 겨냥 {'/'.join(t['겨냥'])})")
        if t.get("통과쓰기"):
            if x is None: unsure.append(f"{k} 못 잼"); continue
            if sg * x < t["_pl"]: cover |= set(t["겨냥"])
            else: unsure.append(f"{k} {x} (통과선 {t['통과선']} 밖)")
    if hit: return "걸림", hit
    miss = [c for c in MUST if c not in cover]
    if not unsure and not miss: return "통과", ["필수 분류 모두 통과선 안"]
    return "모름", unsure + ([f"확인 못 한 분류: {'·'.join(miss)}"] if miss else [])


def loo_judge(S, workers_items=ITEMS):
    """판정 전체를 한 장씩 빼고 다시 맞춰 평가(문턱이 그 장을 못 본 채)."""
    tab = Counter(); wrong = []
    for i, s in enumerate(S):
        rest = S[:i] + S[i + 1:]
        TH = thresholds(rest); choose(rest, TH)
        j, why = judge(s["수치"], TH)
        tab[(s["판정"], j)] += 1
        if (s["판정"] == "합격" and j == "걸림") or (s["판정"] == "탈락" and j == "통과"): wrong.append({"그림": s["그림"], "정답": s["판정"], "판정": j, "근거": why, "분류": s["분류"]})
    return tab, wrong


def main(a):
    led = a[a.index("--장부") + 1] if "--장부" in a else LEDGER
    workers = int(a[a.index("--일꾼") + 1]) if "--일꾼" in a else 4
    R = [json.loads(l) for l in open(led, encoding="utf-8") if l.strip()]
    rows = [r for r in R if r.get("있음") and r.get("지도있음") and r.get("해시")]
    ver = measure_all(rows, workers)
    S = samples(rows)
    TH = thresholds(S); choose(S, TH)
    tab, wrong = loo_judge(S)
    # 엄격 갈래: 앞 시기(썸네일·반 크기) 합격을 빼고 잡은 문턱 — 앞 시기 합격 가운데 이 문턱에 걸리는 것 = Claude 다시 볼 후보
    SS = [s for s in S if s["판정"] == "탈락" or s["엄격"]]
    THS = thresholds(SS); choose(SS, THS)
    early = [s for s in S if s["판정"] == "합격" and not s["엄격"]]
    recheck = []
    for s in early:
        j, why = judge(s["수치"], THS)
        if j == "걸림": recheck.append({"그림": s["그림"], "출처": s["출처"], "근거": why})
    strict = {"합격수": len(SS) - sum(1 for s in SS if s["판정"] == "탈락"), "문턱": {k: {kk: vv for kk, vv in t.items() if not kk.startswith("_")} for k, t in THS.items() if t.get("쓰기")},
              "분류별판정": {c: dict(Counter(judge(s["수치"], THS)[0] for s in SS if c in s["분류"])) for c in CATS},
              "앞시기합격_걸림": recheck}
    # 분류별 적중(걸림쓰기 항목 모두 합쳐, 장부 위)
    by_cat = {}
    for c in CATS + ["합격"]:
        ss = [s for s in S if (c in s["분류"]) or (c == "합격" and s["판정"] == "합격")]
        res = Counter(judge(s["수치"], TH)[0] for s in ss)
        by_cat[c] = {"장수": len(ss), **res}
    # 항목별 분류 적중표(걸림선 기준)
    item_cat = {}
    for k, t in TH.items():
        if t.get("걸림선") is None: continue
        sg = -1.0 if t["방향"] == "작은게나쁨" else 1.0; hs = hits(S, k, t["_fl"], sg)
        item_cat[k] = {c: f"{sum(1 for s in hs if c in s['분류'])}/{sum(1 for s in S if c in s['분류'] and s['수치'].get(k) is not None)}" for c in CATS}
    out = {"잰날": time.strftime("%Y-%m-%d %H:%M:%S"), "코드판": ver, "장부": led, "장부줄": len(R), "잰줄": len(rows),
           "표본": {"서로다른그림": len(S), "합격": sum(1 for s in S if s["판정"] == "합격"), "탈락": sum(1 for s in S if s["판정"] == "탈락"),
                    "탈락분류": dict(Counter(c for s in S for c in s["분류"]))},
           "문턱": {k: {kk: vv for kk, vv in t.items() if not kk.startswith("_")} | {"_fl": t.get("_fl"), "_pl": t.get("_pl")} for k, t in TH.items()},
           "항목별분류적중": item_cat, "분류별판정_장부위": by_cat,
           "빼고맞추기_판정표": {f"{a}→{b}": n for (a, b), n in sorted(tab.items())}, "빼고맞추기_틀림": wrong[:60],
           "엄격": strict,
           "원칙": "걸림선 = 합격본 최악값 바깥(헛걸림 0) · 통과선 = 겨냥 탈락 최선값 안 · 필수 분류 모두 통과선 안일 때만 통과, 그 밖은 모름"}
    with open(OUTJ + ".tmp", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    os.replace(OUTJ + ".tmp", OUTJ)
    write_md(out, TH)
    print(f"맞추기: 그림 {len(S)}장(합격 {out['표본']['합격']} · 탈락 {out['표본']['탈락']}) → {OUTM}")
    print("빼고맞추기", out["빼고맞추기_판정표"])
    return 0


def f4(x): return "-" if x is None else (f"{x:.3f}" if isinstance(x, float) else str(x))


def write_md(o, TH):
    L = [f"# 검수 맞추기 결과 ({o['잰날']}, 코드판 {o['코드판']})", "",
         f"장부 {o['장부줄']}줄 → 그림·지도 있는 {o['잰줄']}줄 → 서로 다른 그림 {o['표본']['서로다른그림']}장 (합격 {o['표본']['합격']} · 탈락 {o['표본']['탈락']})", "",
         f"탈락 분류(한 장에 여럿): {json.dumps(o['표본']['탈락분류'], ensure_ascii=False)}", "",
         "원칙: " + o["원칙"], "",
         "## 항목별 가름표", "",
         "AUC = 탈락이 합격보다 나쁜 쪽에 있을 확률(0.5 = 못 가름, 1 = 완전히 가름). 적중 = 걸림선(합격본 최악값) 바깥에 든 탈락 수. 빼고 = 한 장씩 빼고 다시 잡았을 때.", "",
         "| 항목 | 방향 | 겨냥 | AUC 겨냥 | AUC 전체 | 걸림선 | 적중(겨냥) | 적중(전체 탈락) | 빼고 헛걸림 | 빼고 적중 | 통과선 | 합격 중 통과선 안 | 걸림쓰기 | 통과쓰기 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, t in sorted(TH.items(), key=lambda kv: -(kv[1].get("AUC_겨냥") or 0)):
        L.append(f"| {k} | {t['방향']} | {'/'.join(t['겨냥'])} | {f4(t.get('AUC_겨냥'))} | {f4(t.get('AUC_모든탈락'))} | {f4(t.get('걸림선'))} | "
                 f"{t.get('적중_겨냥', '-')}/{t.get('겨냥수', '-')} | {t.get('적중_모든탈락', '-')} | {f4(t.get('빼고_헛걸림'))} | {f4(t.get('빼고_적중'))} | "
                 f"{f4(t.get('통과선'))} | {t.get('합격_통과선안', '-')}/{t.get('합격수', '-')} | {'예' if t.get('걸림쓰기') else ''} | {'예' if t.get('통과쓰기') else ''} |")
    L += ["", "## 항목별 · 분류별 적중(걸림선 바깥 / 그 분류 장수)", "", "| 항목 | " + " | ".join(CATS) + " |", "|---|" + "---|" * len(CATS)]
    for k, d in o["항목별분류적중"].items(): L.append(f"| {k} | " + " | ".join(d[c] for c in CATS) + " |")
    L += ["", "## 판정(걸림쓰기·통과쓰기 항목을 합쳐) — 장부 위", "", "| 분류 | 장수 | 걸림 | 모름 | 통과 |", "|---|---|---|---|---|"]
    for c, d in o["분류별판정_장부위"].items(): L.append(f"| {c} | {d['장수']} | {d.get('걸림', 0)} | {d.get('모름', 0)} | {d.get('통과', 0)} |")
    L += ["", "## 한 장씩 빼고 맞춘 판정(새 그림에 쓸 때의 어림)", "", "| 정답→판정 | 장수 |", "|---|---|"]
    for k, n in o["빼고맞추기_판정표"].items(): L.append(f"| {k} | {n} |")
    if o["빼고맞추기_틀림"]:
        L += ["", "### 틀린 것(합격본을 걸림 · 탈락을 통과)", ""]
        for w in o["빼고맞추기_틀림"][:30]: L.append(f"- {w['정답']}→{w['판정']} {os.path.basename(os.path.dirname(os.path.dirname(w['그림'])))}\\{os.path.basename(w['그림'])} {w['분류']} — {'; '.join(w['근거'])[:200]}")
    st = o["엄격"]
    L += ["", f"## 엄격 갈래 — 이슈 {STRICT_FROM} 이후(원본 크기·확대판) 합격 {st['합격수']}장만으로 잡은 문턱", "",
          "앞 시기(썸네일·반 크기 검수) 합격은 지금 기준이면 떨어졌을 수 있어(같은 그림이 뒤에 탈락한 판정충돌 3건) 빼고 잡아 본 것. 제안 문턱은 기본 갈래(헛걸림 0)이고, 엄격 갈래는 대표 결정용.", "",
          "| 항목 | 걸림선 | 통과선 | 걸림쓰기 | 통과쓰기 | 적중(겨냥) |", "|---|---|---|---|---|---|"]
    for k, t in st["문턱"].items(): L.append(f"| {k} | {f4(t.get('걸림선'))} | {f4(t.get('통과선'))} | {'예' if t.get('걸림쓰기') else ''} | {'예' if t.get('통과쓰기') else ''} | {t.get('적중_겨냥')}/{t.get('겨냥수')} |")
    L += ["", "| 분류 | 판정 |", "|---|---|"] + [f"| {c} | {json.dumps(d, ensure_ascii=False)} |" for c, d in st["분류별판정"].items()]
    L += ["", f"앞 시기 합격 가운데 엄격 문턱에 걸리는 것 {len(st['앞시기합격_걸림'])}장(Claude 다시 볼 후보):", ""]
    for w in st["앞시기합격_걸림"][:30]: L.append(f"- {os.path.basename(os.path.dirname(os.path.dirname(w['그림'])))}/{os.path.basename(w['그림'])} ({w['출처']}) — {'; '.join(w['근거'])[:160]}")
    L += ["", "## 제안 문턱(합격선.json 은 고치지 않음 — 감독·대표 승인 뒤 「결함.배경지도」 칸으로)", "", "```json",
          json.dumps({k: {"방향": t["방향"], "걸림": t["걸림선"], "통과": t["통과선"], "겨냥": t["겨냥"]} for k, t in TH.items() if t.get("쓰기")}, ensure_ascii=False, indent=1), "```"]
    with open(OUTM, "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
