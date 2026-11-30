r"""화그림 주문 + 대표 컴퓨터 배포 묶음 만들기(이 저장소 쪽에서 돌림 — 대표 컴퓨터에는 묶음만 옮긴다).

입력: 배치 폴더(장소별 하위 폴더에 <id>_배치.png · _검수.json · _깊이.png · _뼈대.png, scene3d.py 결과)
      + 화그림 json(「그림」 목록, 항목 「입체」가 배치를 가리킴).
출력: <묶음>/주문/<회차>.json · <묶음>/열쇠그림_<화>_배치/ · <묶음>/요청_맨마지막/<이름>.json · <묶음>/옮길곳.json(있으면 덧붙임).

규칙
- 배치캔버스 방식(배치 그림 = 캔버스). 주문 머리 기본값: 읽기크기 0 · 인물축소 512 · 걸음 4 · 따름재시도 1 · 변형끔 · 화면 1152×864.
- 배치 없는 항목(그래픽 카드 등)과 배치 파일이 빠진 항목은 빼고 까닭을 찍는다.
- 검수 「검사.통과」가 아니면 뺀다(--억지 로 넣을 수 있음). 화면 크기가 주문 화면과 다르면 뺀다.
- 「눈검수」 문서(| id | 통과 | … 표)를 주면 통과 장만 넣는다.
- 경고만: 얼굴 장 머리 폭이 기준(0.55 안팎, 2026-11-30 결정)보다 작음 · 쇼츠 안전 아님.
- 순서: 같은 인물 구성(인물 + 함께)끼리 묶음 — 같은 기준 그림·줄인 사본·불러오기 노드를 이어서 씀. 구성 안에서는 원래 순서.

예)
python order_pack.py --배치 /mnt/user-data/outputs/입체_s01L --화그림 /mnt/user-data/outputs/입체_s01L/s01L_화그림_배치맞춤.json \
  --회차 s01L본편_화그림 --묶음 /mnt/user-data/outputs/배포_XXXX --눈검수 /home/claude/work/s01L_배치_눈검수.md --순서 3
"""
import argparse, glob, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ART_D = "D:\\art_train"
CODE_D = "D:\\croll\\코드"
FACE_MIN = 0.50   # 얼굴 장 머리 폭 비율 경고 문턱(목표 0.55 안팎)
HEAD = {"기준만": False, "기준다시": [], "변형끔": True, "따름재시도": 1, "읽기크기": 0, "인물축소": 512, "걸음": 4, "장수": 2, "프레임율": 30}
KEEP = ("id", "인물", "함께", "지시문", "구도", "입벌림변형", "비고", "장면", "시선예외", "입체", "배치맞춤", "씨앗")
PARTS = ("배치.png", "검수.json", "깊이.png", "뼈대.png")


def find_layouts(root):
    """id → {장소, 파일들}. 장소별 하위 폴더를 훑는다(같은 id 가 둘이면 경고)."""
    out = {}
    for p in sorted(glob.glob(os.path.join(root, "*", "*_배치.png"))):
        gid = os.path.basename(p)[:-len("_배치.png")]; place = os.path.basename(os.path.dirname(p))
        if gid in out: print(f"  경고: {gid} 배치가 두 곳에 있음 — {out[gid]['장소']} 를 씀", flush=True); continue
        out[gid] = {"장소": place, "파일": {k: os.path.join(os.path.dirname(p), f"{gid}_{k}") for k in PARTS}}
    return out


def eye_pass(md):
    """눈검수 문서의 장별 판정 표에서 「통과」 id 목록."""
    ok = set()
    for line in open(md, encoding="utf-8"):
        m = re.match(r"\|\s*(k\w+)\s*\|\s*통과\s*\|", line)
        if m: ok.add(m.group(1))
    return ok


def with_list(g):
    f = g.get("함께"); return [f] if isinstance(f, str) else list(f or [])


def group_key(g):
    return (g.get("인물") or "", tuple(sorted(with_list(g))))


def check_layout(gid, files, screen):
    """(넣어도 되는가, 까닭 목록, 경고 목록)."""
    why, warn = [], []
    try:
        with open(files["검수.json"], encoding="utf-8") as f: c = json.load(f)
    except Exception as e:
        return False, [f"검수 파일을 못 읽음 {str(e)[:80]}"], warn
    if not (c.get("검사") or {}).get("통과"): why.append("검수 통과 아님: " + "; ".join(map(str, (c.get("검사") or {}).get("걸림") or []))[:200])
    if screen and list(c.get("화면") or []) != list(screen): why.append(f"화면 {c.get('화면')} ≠ 주문 화면 {screen}")
    try:
        from PIL import Image
        sz = list(Image.open(files["배치.png"]).size)
        if screen and sz != list(screen): why.append(f"배치 그림 크기 {sz} ≠ {screen}")
    except Exception: pass
    if c.get("크기") == "얼굴":
        ppl = c.get("인물") or {}
        main = max(ppl.items(), key=lambda kv: kv[1].get("화면점유") or 0)[1] if ppl else {}
        hw = main.get("머리폭비율") or 0
        if hw < FACE_MIN: warn.append(f"얼굴 장 머리 폭 {hw:.2f} < {FACE_MIN}(목표 0.55 안팎)")
    if c.get("쇼츠안전") is False: warn.append("쇼츠 안전 아님(경고만)")
    return not why, why, warn


def build(layout_root, hwa_path, rn, only=None, eye=None, force=False, note=""):
    """주문 dict 와 (id, 장소, 파일) 목록, 뺀 것 목록을 돌려준다. 파일은 쓰지 않는다."""
    with open(hwa_path, encoding="utf-8") as f: src = json.load(f)
    hwa = src.get("화") or "s01"
    screen = src.get("화면") or [1152, 864]
    lays = find_layouts(layout_root)
    passed = eye_pass(eye) if eye else None
    items, picked, dropped, warns = [], [], [], []
    for g in src.get("그림") or []:
        gid = g.get("id")
        if only and gid not in only: continue
        if g.get("카드") or not g.get("입체"): dropped.append((gid, "배치 없는 그래픽 카드")); continue
        if passed is not None and gid not in passed: dropped.append((gid, "눈검수 통과 아님")); continue
        L = lays.get(gid)
        if not L: dropped.append((gid, "배치 파일 없음")); continue
        miss = [k for k in ("배치.png", "검수.json") if not os.path.exists(L["파일"][k])]
        if miss: dropped.append((gid, "빠진 파일 " + ",".join(miss))); continue
        good, why, warn = check_layout(gid, L["파일"], screen)
        for w in warn: warns.append((gid, w))
        if not good and not force: dropped.append((gid, "; ".join(why))); continue
        it = {k: g[k] for k in KEEP if k in g}
        it["배치"] = f"열쇠그림/{hwa}/배치/{gid}_배치.png"; it["배치캔버스"] = True; it["배치검수"] = f"열쇠그림/{hwa}/배치/{gid}_검수.json"
        it["장소"] = L["장소"]
        items.append(it); picked.append((gid, L))
    first = {}
    for i, it in enumerate(items): first.setdefault(group_key(it), i)
    items.sort(key=lambda it: first[group_key(it)])   # 같은 인물 구성끼리(구성은 처음 나온 순서, 안에서는 원래 순서 — 정렬은 안정)
    groups = []
    for it in items:
        k = group_key(it); lab = "+".join([k[0]] + list(k[1]))
        if not groups or groups[-1][0] != lab: groups.append([lab, 0])
        groups[-1][1] += 1
    order = dict(HEAD, 화=hwa, 화면=list(screen), 장수=HEAD["장수"])
    order["비고"] = (note + " " if note else "") + (f"{rn}: 배치캔버스 {len(items)}장({screen[0]}×{screen[1]}). 같은 인물 구성끼리 묶은 순서: "
                     + ", ".join(f"{a} {b}장" for a, b in groups) + ". 걸음 4 = 4걸음 학습 파일 필수(없으면 멈춤).")
    if src.get("입체_설명"): order["입체_설명"] = src["입체_설명"]
    order["그림"] = items
    return order, picked, dropped, warns


def _merge_moves(bundle, files, desc, results, checks):
    p = os.path.join(bundle, "옮길곳.json")
    cur = {"설명": [], "옮긴뒤확인": [], "결과자리": [], "파일": []}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f: old = json.load(f)
        for k in cur:
            v = old.get(k)
            cur[k] = v if isinstance(v, list) else ([v] if v else [])
    have = {x["목적지"] for x in cur["파일"]}
    for x in files:
        if x["목적지"] in have: continue
        cur["파일"].append(x); have.add(x["목적지"])
    for k, v in (("설명", desc), ("결과자리", results), ("옮긴뒤확인", checks)):
        for s in v or []:
            if s and s not in cur[k]: cur[k].append(s)
    cur["파일"].sort(key=lambda x: x["순서"])
    with open(p, "w", encoding="utf-8") as f: json.dump(cur, f, ensure_ascii=False, indent=1)
    return p


def write_order(bundle, order, rn, step, first=False, desc="", results=(), checks=()):
    """주문·요청을 묶음에 쓰고 옮길곳.json 에 덧붙임. step: 요청 파일의 순서(주문 파일은 1)."""
    os.makedirs(os.path.join(bundle, "주문"), exist_ok=True); os.makedirs(os.path.join(bundle, "요청_맨마지막"), exist_ok=True)
    with open(os.path.join(bundle, "주문", rn + ".json"), "w", encoding="utf-8") as f: json.dump(order, f, ensure_ascii=False, indent=1)
    req = rn[:-len("_화그림")] if rn.endswith("_화그림") else rn
    body = {"작업": "큐원", "회차": rn}
    if first: body["먼저"] = True
    with open(os.path.join(bundle, "요청_맨마지막", req + ".json"), "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
    files = [{"파일": f"주문/{rn}.json", "목적지": f"{ART_D}\\주문\\{rn}.json", "순서": 1},
             {"파일": f"요청_맨마지막/{req}.json", "목적지": f"{ART_D}\\요청\\{req}.json", "순서": step}]
    return _merge_moves(bundle, files, [desc], list(results), list(checks))


def write_layouts(bundle, hwa, picked):
    sub = f"열쇠그림_{hwa}_배치"; d = os.path.join(bundle, sub); os.makedirs(d, exist_ok=True); files = []
    for gid, L in picked:
        for k, src in L["파일"].items():
            if not os.path.exists(src): continue
            shutil.copyfile(src, os.path.join(d, os.path.basename(src)))
            files.append({"파일": f"{sub}/{os.path.basename(src)}", "목적지": f"{ART_D}\\열쇠그림\\{hwa}\\배치\\{os.path.basename(src)}", "순서": 1})
    return _merge_moves(bundle, files, [], [], [])


def write_code(bundle, names):
    d = os.path.join(bundle, "코드"); os.makedirs(d, exist_ok=True); files = []
    for n in names:
        shutil.copyfile(os.path.join(HERE, n), os.path.join(d, n))
        files.append({"파일": f"코드/{n}", "목적지": f"{CODE_D}\\{n}", "순서": 1})
    return _merge_moves(bundle, files, [], [], [])


def main(argv=None):
    ap = argparse.ArgumentParser(description="화그림 주문 + 배포 묶음")
    ap.add_argument("--배치", required=True); ap.add_argument("--화그림", required=True); ap.add_argument("--회차", required=True)
    ap.add_argument("--묶음", required=True); ap.add_argument("--만", default=""); ap.add_argument("--눈검수", default="")
    ap.add_argument("--순서", type=int, default=2); ap.add_argument("--먼저", action="store_true"); ap.add_argument("--억지", action="store_true")
    ap.add_argument("--코드", nargs="*", default=[]); ap.add_argument("--비고", default=""); ap.add_argument("--설명", default="")
    a = ap.parse_args(argv)
    only = [x for x in re.split(r"[,\s]+", a.만) if x] or None
    order, picked, dropped, warns = build(a.배치, a.화그림, a.회차, only, a.눈검수 or None, a.억지, a.비고)
    if only:
        miss = [x for x in only if x not in [g for g, _ in picked]]
        if miss: print("  --만 에서 빠진 것:", miss, flush=True)
    if not order["그림"]: print("  넣을 그림이 없음 — 묶음을 쓰지 않음", flush=True); return 1
    hwa = order["화"]
    write_layouts(a.묶음, hwa, picked)
    if a.코드: write_code(a.묶음, a.코드)
    res = f"{ART_D}\\결과\\{a.회차}_평가용\\완성\\ ({', '.join(it['id'] for it in order['그림'])} — {order['화면'][0]}×{order['화면'][1]}; 시간기록.jsonl · 따름검사_요약.json)"
    write_order(a.묶음, order, a.회차, a.순서, a.먼저, a.설명, [res], [f"python {CODE_D}\\qwen_edit.py 자체검사 → 「자체 검사 통과」"])
    print(f"  {a.회차}: {len(order['그림'])}장 → {a.묶음}", flush=True)
    for gid, why in dropped: print(f"  뺌 {gid}: {why}", flush=True)
    for gid, w in warns: print(f"  경고 {gid}: {w}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
