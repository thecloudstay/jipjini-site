# -*- coding: utf-8 -*-
r"""공정 우선순위표 — 상비 줄(D:\art_train\상비요청\)을 「1화 컷 순서」대로 먹이기 위한 점수표를 계산한다.

  python 공정우선순위.py 구성          ← 저장소에서만. 그림(k03a 등)마다 장소·얼굴 보이는 인물·소품·검수 대상을 모아
                                         도구\공정우선순위_구성.json 에 씀(배치·소품 대장·검수표는 대표 컴퓨터에 안 옮겨지므로)
  python 공정우선순위.py 계산 [컷표]   ← 대표 컴퓨터·저장소 어디서나. 컷표 + 구성 → D:\art_train\상비요청\우선순위.json
  python 공정우선순위.py 상태          ← 지금 상비 줄이 어떤 차례로 나갈지와 점수·근거
  python 공정우선순위.py 자체검사

standby_feed.py 가 5분마다 「컷표나 구성의 지문이 우선순위표를 만들 때와 다르면」 계산() 을 저절로 다시 부른다(컷표가 바뀌면 순서도 바뀜).

점수(낮을수록 먼저)
  1화 공정 층  1000 + 컷차례 × 100 + 갈래(세트 0 · 인물 설정 10 · 표정 20 · 눈입 30 · 1화 소품 40)
     컷차례: 갈고리·오프닝 다음 첫 컷(03-1)이 0. 갈고리·오프닝 컷은 본편·엔딩·예고 뒤에 이어 붙임.
     그 컷이 「필요로 하는」 것만 센다:
       - 세트 뼈대·깊이·윤곽, 1화 소품 → 컷 등급이 「다시 그리기」·「교체 예정」이고 검수 대상이 배경만·둘 다일 때
       - 표정 판 → 등급이 「다시 그리기」·「교체 예정」이고 검수 대상이 인물만·둘 다이며 그 인물 얼굴이 보일 때
       - 눈입 판 → 등급과 상관없이(통과·조정 컷도 입층을 만듦) 그 컷에 걸친 「대사」의 화자 얼굴이 보일 때(속말·해설 제외)
  보조 층      50000~ : 1화 물건과 겹치는 소품 학습 묶음(첫 필요 컷 차례) · 60000~ : 평가·채점·빠른그리기시험
  곁가지 층    90000~ : 1화 컷에 안 나오는 인물 설정(2화·3화에 나오는 차례로) · 1화 물건이 없는 소품 묶음
  표에 없는 요청은 standby_feed 가 맨 뒤로 보냄.

모르는 것은 추정하지 않는다: 구성에 없는 그림, 검수 대상이 없는 「다시 그리기」 컷은 「모름」 칸에 적고 둘 다 필요한 것으로 셈(일을 빼먹지 않는 쪽).
"""
import glob, hashlib, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))           # 저장소 뿌리(대표 컴퓨터에서는 의미 없음)
ART = os.environ.get("JJ_ART", r"D:\art_train")
GUSEONG = os.path.join(HERE, "공정우선순위_구성.json")
PROPLIST = os.path.join(HERE, "..", "소품목록.json")                     # tools/art/소품목록.json = 대표 D:\croll\코드\소품목록.json
EP = "s01L"
FORMAT = "상비 우선순위표 1"

# ── 사람 판단 표(근거는 요약.md·각 줄 주석) ────────────────────────────────
# 배치 파일의 「누구」 → 인물 설정 파일 이름. 배역표 「sin(설정 rang)」「eomma(그림id 엄마)」, 인물/tongjang.json 「통장(말하는 통장, 물건 인물)」
WHO = {"sae": "sae", "sin": "rang", "rang": "rang", "엄마": "eomma", "eomma": "eomma", "통장": "tongjang", "tongjang": "tongjang"}
# 각본 「누가」 → 인물 설정 파일 이름(해설은 얼굴 없음)
SPEAKER = {"sae": "sae", "sin": "rang", "엄마": "eomma", "통장": "tongjang"}
# 설명 글에서 그 인물을 가리키는 말
NAMEWORD = {"sae": ("새댁",), "rang": ("새신랑",), "eomma": ("엄마",), "tongjang": ("통장",)}
HUMAN = ("sae", "rang", "eomma")
# 상비 소품 학습 묶음(tools/art/소품목록.json 키) → 1화 소품 대장 물건 번호. 이름·모양이 같은 것만 이음.
#   빼는 것: notebook(공책과 연필 ≠ 노트북 P07), calculator(k02d 계산기는 휴대전화 화면 인쇄물 P06),
#           stamp(04-4 도장은 화면 글 효과 screen_text_stamps), phone(유선 전화기 ≠ 공중전화 부스 S32), najeon_wardrobe(F10 은 천 옷장)
PROPMAP = {"sofa": ["F02"], "dining_table": ["F06"], "wood_chair": ["F06"], "drawers": ["F10"], "crt_tv": ["F03"],
           "fridge": ["F08"], "tape_measure": ["P09"], "mug": ["P14"], "envelope": ["P03"], "rubber_plant": ["F05"],
           "box": ["F01"], "box_stack": ["F01"], "bedding": ["F10"], "wall_clock": ["P12"]}
# 설명 글로 가린 얼굴 판정이 틀린 그림만 손으로 고침 {그림: (얼굴 인물 목록, 까닭)}
FACEFIX = {}
SETWORDS = ("세트", "뼈대", "깊이", "윤곽", "깊이윤곽", "입체")
REDRAW = ("다시 그리기", "교체 예정")
LAYER = {"세트": 0, "설정": 10, "표정": 20, "눈입": 30, "소품": 40}


def _jload(p, d=None):
    try:
        with open(p, encoding="utf-8-sig") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _md5(p):
    try:
        with open(p, "rb") as f: return hashlib.md5(f.read()).hexdigest()[:12]
    except OSError: return None


def _norm(s): return re.sub(r"[\s…\.,!?~∼—\-「」'\"]+", "", s or "")


# ───────────────────────── 1단계: 구성(저장소) ─────────────────────────
def faces_of(desc, people):
    """배치 설명 글 → (얼굴 보이는 인물 목록, 근거). people = 배치에 선 인물."""
    body = re.sub(r"\[[^\]]*\]", "", desc or "")                     # [날짜 고침 메모] 는 뺌(카메라·손 자리 이야기)
    if any(w in body for w in ("원경", "끼워 넣기", "끼워넣기")):
        keep = [p for p in people if p == "tongjang" and "통장" in body and "끼워" not in body]
        return keep, "원경·끼워 넣기 — 얼굴을 읽을 수 없음"
    seen, why = [], []
    for p in people:
        words = NAMEWORD.get(p, ())
        hit = any(w in body for w in words)
        if not hit and p in HUMAN and ("두 사람" in body or (p in ("sae", "rang") and "부부" in body)):
            hit = True
        if not hit: continue
        w = "|".join(words) if words else p
        if words and re.search(rf"({w})(\([^)]*\))?\s*(을|를)\s*(흘겨|내려다|올려다|바라)?\s*(봄|보|꾸짖|가리키)", body):
            why.append(f"{p}: 보거나 꾸짖는 상대(화면에 없을 수 있음)"); continue
        if words and re.search(rf"({w})\S*\s*어깨 너머", body):
            why.append(f"{p}: 어깨 너머(뒤통수)"); continue
        if p in HUMAN and "뒷모습" in body:
            why.append(f"{p}: 뒷모습"); continue
        seen.append(p)
    return seen, "; ".join(why) or "설명에 이름이 나옴"


def build_guseong(root=ROOT):
    """저장소 자료 → 구성 사전."""
    A = lambda *x: os.path.join(root, "art", *x)
    src = {}
    pics = {}
    for p in sorted(glob.glob(A("배치_동작", f"{EP}_*.json"))):
        place = os.path.basename(p)[len(EP) + 1:-5]
        d = _jload(p, {}) or {}; src[os.path.relpath(p, root)] = _md5(p)
        for c in d.get("장") or []:
            people = []
            for m in c.get("인물") or []:
                pid = WHO.get(str(m.get("누구")))
                if pid and pid not in people: people.append(pid)
            fs, why = faces_of(c.get("설명"), people)
            if c["id"] in FACEFIX: fs, why = FACEFIX[c["id"]]
            pics[c["id"]] = {"장소": place, "배치인물": people, "얼굴": fs, "얼굴근거": why, "설명": re.sub(r"\[[^\]]*\]", "", c.get("설명") or "").strip()}
    led_p = A("소품", f"{EP}_소품대장.json"); led = _jload(led_p, {}) or {}; src[os.path.relpath(led_p, root)] = _md5(led_p)
    objs = {o["id"]: {"이름": o.get("이름"), "방법": o.get("방법"), "주문": o.get("주문")} for o in led.get("물건") or []}
    for k, ids in (led.get("컷별") or {}).items():
        pics.setdefault(k, {"장소": None, "배치인물": [], "얼굴": [], "얼굴근거": "배치 파일에 없음", "설명": ""})["소품"] = ids
    ks_p = A("점검", f"검수_{EP}_컷별.json"); ks = _jload(ks_p, {}) or {}; src[os.path.relpath(ks_p, root)] = _md5(ks_p)
    for k, v in (ks.get("컷") or {}).items():
        if k in pics: pics[k]["검수"] = {"등급": v.get("등급"), "대상": v.get("대상"), "다시그리기": v.get("다시그리기")}
    for v in pics.values(): v.setdefault("소품", []); v.setdefault("검수", None)
    sc_p = os.path.join(root, "tools", "art", "애니1화", f"{EP}_각본.json"); sc = _jload(sc_p, {}) or {}; src[os.path.relpath(sc_p, root)] = _md5(sc_p)
    lines = {}
    for s in sc.get("장면") or []:
        for z in s.get("줄") or []:
            if z.get("종류") == "대사" and SPEAKER.get(z.get("누가")): lines[_norm(z.get("글"))] = SPEAKER[z["누가"]]
    po_p = A("주문", f"소품_{EP}.json"); po = _jload(po_p, {}) or {}; src[os.path.relpath(po_p, root)] = _md5(po_p)
    porders = {"회차": po.get("회차"), "id": {o["id"]: o.get("장면") for o in po.get("주문") or []}}
    cast_p = A("작품", "배역표.json"); cast = _jload(cast_p, {}) or {}; src[os.path.relpath(cast_p, root)] = _md5(cast_p)
    ep_of = {}
    for b in cast.get("배역") or []:
        eps = [x.get("화") for x in b.get("나오는곳") or [] if isinstance(x.get("화"), int)]
        for tok in re.findall(r"[a-z][a-z_]*", b.get("id") or ""):
            if eps and tok != "id": ep_of[tok] = min(eps + [ep_of.get(tok, 99)])
    for x in cast.get("1~3화에_필요없음") or []:
        for tok in re.findall(r"[a-z][a-z_]*", x.get("이름") or ""): ep_of.setdefault(tok, 99)
    persons = sorted(os.path.basename(p)[:-5] for p in glob.glob(A("인물", "*.json")) if re.match(r"^[a-z_]+\.json$", os.path.basename(p)))
    return {"형식": "공정우선순위 구성 1", "화": EP, "만든때": time.strftime("%Y-%m-%d %H:%M:%S"),
            "원본지문": src, "그림": pics, "물건": objs, "대사": lines, "소품주문": porders,
            "배역화": ep_of, "인물설정": persons,
            "읽는법": "그림.얼굴 = 배치 설명 글에서 얼굴이 보이는 인물(공정우선순위.py faces_of 규칙, 틀리면 FACEFIX). 검수.대상 = 다시 그리기 때 바꿀 층."}


# ───────────────────────── 2단계: 계산(대표 컴퓨터) ─────────────────────────
def cut_order(cuts):
    """컷표 컷 → 공정 차례. 마지막 오프닝 컷 다음부터, 갈고리·오프닝은 맨 뒤. 그림 없는 카드는 뺌."""
    cs = [c for c in cuts if c.get("그림")]
    last_op = max([i for i, c in enumerate(cs) if c.get("갈래") == "오프닝"], default=-1)
    return cs[last_op + 1:] + cs[:last_op + 1]


def _overlap(a0, a1, b0, b1): return max(0.0, min(a1, b1) - max(a0, b0))


def prop_chunks(path=PROPLIST, per=20):
    """상비주문.py prop_sheets 와 같은 나눔 → [[키,…], …] (소품_1 이 0번)."""
    L = (_jload(path, {}) or {}).get("대상") or []
    allo = [it["키"] for it in L for _ in (it.get("각도") or ["front view"])]
    out = []
    for i in range(0, len(allo), per):
        seen = []
        for k in allo[i:i + per]:
            if k not in seen: seen.append(k)
        out.append(seen)
    return out


def _state_files(folder, pic):
    """입체 폴더 안 그림별 깊이·윤곽 파일이 있나 → 「있음」「일부(…)」「없음」「모름(폴더 없음)」."""
    if not folder or not os.path.isdir(folder): return "모름(폴더 없음)"
    fs = [os.path.basename(p) for p in glob.glob(os.path.join(folder, pic + "_*"))]
    have = [w for w in ("깊이", "윤곽") if any(w in f for f in fs)]
    return "있음" if len(have) == 2 else (f"일부({'·'.join(have)})" if have else "없음")


def _result_state(art, rn, oid):
    d = os.path.join(art, "결과", rn or "", "완성")
    if not rn or not os.path.isdir(d): return "모름(결과 폴더 없음)"
    return "있음" if glob.glob(os.path.join(d, oid + "*")) else "없음"


def compute(cuts_path=None, art=ART, guseong=GUSEONG, proplist=PROPLIST, sbdir=None, out=None, geo=None):
    """컷표 + 구성 → 우선순위표 사전(out 이 있으면 파일로도 씀)."""
    cuts_path = cuts_path or default_cuts(art)
    ct = _jload(cuts_path); G = _jload(guseong)
    if not isinstance(ct, dict) or not ct.get("컷"): raise RuntimeError(f"컷표를 읽을 수 없음: {cuts_path}")
    if not isinstance(G, dict) or not G.get("그림"): raise RuntimeError(f"구성을 읽을 수 없음: {guseong} — 저장소에서 「구성」 먼저")
    geo = geo or os.path.join(art, "입체", f"{EP}본편3")
    order = cut_order(ct["컷"]); pics = G["그림"]; objs = G.get("물건") or {}
    subs = [s for s in ct.get("자막") or [] if s.get("종류") == "대사"]
    need = {}            # 열쇠(종류, 대상) → (차례, 컷, 근거)
    rows, unknown = [], []

    def mark(kind, who, i, c, why):
        k = (kind, who)
        if k not in need: need[k] = (i, c["컷"], why)

    for i, c in enumerate(order):
        pic = c["그림"]; g = pics.get(pic); grade = c.get("등급")
        row = {"차례": i, "컷": c["컷"], "갈래": c.get("갈래"), "그림": pic, "등급": grade, "필요": []}
        if g is None:
            unknown.append(f"{c['컷']}({pic}): 구성에 없는 그림 — 장소·인물·소품 모름(저장소에서 「구성」 다시)")
            rows.append(row); continue
        tgt = (g.get("검수") or {}).get("대상")
        if grade in REDRAW and tgt is None:
            if grade == "다시 그리기": unknown.append(f"{c['컷']}({pic}): 「다시 그리기」인데 검수 대상(배경·인물) 기록 없음 — 둘 다로 셈")
            tgt = "둘 다"
        bg = grade in REDRAW and tgt in ("배경만", "둘 다")
        fig = grade in REDRAW and tgt in ("인물만", "둘 다")
        if bg and g.get("장소"):
            mark("세트", g["장소"], i, c, f"{c['컷']}({pic}) {grade}·{tgt} — 장소 {g['장소']} 배경판 다시")
            row["필요"].append(f"세트 {g['장소']}")
            for oid in g.get("소품") or []:
                mark("물건", oid, i, c, f"{c['컷']}({pic}) 배경 다시 — {objs.get(oid, {}).get('이름', oid)}")
            if g.get("소품"): row["필요"].append("소품 " + "·".join(g["소품"]))
        elif bg: unknown.append(f"{c['컷']}({pic}): 배경을 다시 그려야 하나 장소 모름")
        if fig:
            for p in g.get("얼굴") or []:
                mark("표정", p, i, c, f"{c['컷']}({pic}) {grade}·{tgt} — 얼굴 보임({g.get('얼굴근거')})"); row["필요"].append(f"표정 {p}")
        for s in subs:
            if _overlap(c["시작초"], c["시작초"] + c["길이초"], s["시작초"], s["끝초"]) < 0.25: continue
            who = (G.get("대사") or {}).get(_norm("".join(s.get("행") or [])))
            if who is None:
                unknown.append(f"{c['컷']}: 대사 「{' '.join(s.get('행') or [])}」 화자를 각본에서 못 찾음"); continue
            if who in (g.get("얼굴") or []):
                mark("눈입", who, i, c, f"{c['컷']}({pic}) 대사 「{' '.join(s['행'])[:20]}」 화자 {who}, 얼굴 보임")
                if f"눈입 {who}" not in row["필요"]: row["필요"].append(f"눈입 {who}")
        rows.append(row)

    rules = []
    def add(score, kind, why, name=None, prefix=None, layer="1화 공정"):
        r = {"점수": score, "층": layer, "종류": kind, "근거": why}
        if name: r["이름"] = name
        if prefix: r["접두"] = prefix
        rules.append(r)
    base = lambda i, kind: 1000 + i * 100 + LAYER[kind]
    # 세트(뼈대·깊이·윤곽) — 지금 상비 줄에는 없지만 들어오면 이 점수
    for (kind, who), (i, cut, why) in need.items():
        if kind == "세트":
            for w in SETWORDS: add(base(i, "세트"), "세트", why, name=f"{w}_{who}", prefix=f"{w}_{who}_")
        elif kind in ("표정", "눈입"):
            add(base(i, kind), kind, why, name=f"{kind}_{who}")
    # 1화 인물 설정표: 1화 컷에 얼굴로 나오고 표정·눈입이 필요한 인물(설정이 이미 있으면 그 요청이 안 들어올 뿐)
    cast1 = sorted({w for (k, w) in need if k in ("표정", "눈입")})
    for p in cast1:
        i = min(need[(k, p)][0] for k in ("표정", "눈입") if (k, p) in need)
        add(base(i, "설정"), "설정", f"1화 인물 — 첫 필요 컷 차례 {i}", name=f"설정_{p}")
    # 1화 소품 전용 주문(소품_s01L): 들어오면 첫 필요 컷 점수
    for (kind, oid), (i, cut, why) in need.items():
        if kind == "물건" and (objs.get(oid) or {}).get("주문"):
            add(base(i, "소품"), "1화 소품", why, name=f"1화소품_{objs[oid]['주문']}")
    # 소품 학습 묶음
    first_obj = {}
    for (kind, oid), (i, cut, why) in need.items():
        if kind == "물건": first_obj[oid] = (i, cut)
    appear = {}
    for i, c in enumerate(order):
        for oid in (pics.get(c["그림"]) or {}).get("소품") or []: appear.setdefault(oid, (i, c["컷"]))
    for n, keys in enumerate(prop_chunks(proplist), 1):
        hits = [(first_obj[o][0], k, o, first_obj[o][1]) for k in keys for o in PROPMAP.get(k, []) if o in first_obj]
        seen1 = [(appear[o][0], k, o) for k in keys for o in PROPMAP.get(k, []) if o in appear]
        if hits:
            i, k, o, cut = min(hits)
            add(50000 + i * 100, "소품 학습 묶음", f"1화 물건과 겹침: {k}→{o}({objs.get(o, {}).get('이름')}) 첫 필요 {cut}. 1화 전용 설정은 소품_{EP} 주문이 따로 있음 — 학습 자료",
                name=f"소품_{n}", layer="보조")
        elif seen1:
            i, k, o = min(seen1)
            add(59000 + i * 10, "소품 학습 묶음", f"1화에 나오나({k}→{o}) 다시 그릴 컷이 없음 — 학습 자료", name=f"소품_{n}", layer="보조")
        else:
            add(98000 + n, "소품 학습 묶음", "1화 컷에 나오는 물건 없음: " + "·".join(keys), name=f"소품_{n}", layer="곁가지")
    for j, t in enumerate("가나다라마바"):
        add(60000 + j, "평가", "화풍 기준선(고정 시험 50건) — 1화 컷에 직접 쓰지 않음", name=f"평가_{t}", layer="보조")
        add(60010 + j, "채점", "평가 그림 채점 — 같은 글자 평가 뒤", name=f"채점_{t}", layer="보조")
    add(60100, "시험", "그리기 속도 시험 — 1화 컷에 직접 쓰지 않음", prefix="빠른그리기시험", layer="보조")
    # 곁가지 인물 설정: 1화 인물이 아닌 모든 설정 파일
    ep_of = G.get("배역화") or {}
    for p in G.get("인물설정") or []:
        if p in cast1: continue
        e = ep_of.get(p, 99)
        add(90000 + min(e, 99) * 10, "설정", f"1화 컷에 안 나옴 — 배역표 첫 출연 {('%d화' % e) if e < 99 else '1~3화 없음·배역표에 없음'}", name=f"설정_{p}", layer="곁가지")
        for kind in ("표정", "눈입"): add(91000 + min(e, 99) * 10, kind, "1화 컷에 얼굴로 안 나옴", name=f"{kind}_{p}", layer="곁가지")
    # 같은 이름이 두 번 나오면 낮은 점수만
    best = {}
    for r in rules:
        key = ("이름", r["이름"]) if "이름" in r else ("접두", r["접두"])
        if key not in best or r["점수"] < best[key]["점수"]: best[key] = r
    rules = sorted(best.values(), key=lambda r: (r["점수"], r.get("이름") or r.get("접두")))

    short = shortages(need, rows, order, objs, G, sbdir or os.path.join(art, "상비요청"), art, geo, rules)
    res = {"형식": FORMAT, "만든때": time.strftime("%Y-%m-%d %H:%M:%S"), "만든것": "tools/art/도구/공정우선순위.py",
           "설명": "낮을수록 먼저. 「이름」은 상비 요청 핵심 이름(앞 0_·P<우선>_<번호>_ 를 뗀 것)과 같을 때, 「접두」는 앞부분이 같을 때. 표에 없는 요청은 맨 뒤.",
           "컷표": {"경로": cuts_path, "지문": _md5(cuts_path)}, "구성": {"경로": guseong, "지문": _md5(guseong), "만든때": G.get("만든때")},
           "첫컷": order[0]["컷"] if order else None, "점수": rules, "컷차례": rows, "모름": unknown, "부족": short}
    if out: _dump(out, res)
    return res


def _covered(files, name):
    """상비 요청 파일 목록 가운데 그 이름의 요청이 있나."""
    return any(core_name(f) == name for f in files)


def shortages(need, rows, order, objs, G, sbdir, art, geo, rules):
    """상비 줄에 없는데 필요한 일감 — 목록과 까닭만(요청 파일은 만들지 않음).
    세트·소품은 1화 다음 조각(필요가 있는 첫 두 장면)만, 인물 표정·눈입 판은 1화 전체."""
    try: files = [f for f in os.listdir(sbdir) if f.endswith(".json")]
    except OSError: files = []
    scenes = []
    for r in rows:
        if r["필요"] and r["컷"][:2] not in scenes: scenes.append(r["컷"][:2])
    scenes = scenes[:2]
    out = []
    for (kind, who), (i, cut, why) in sorted(need.items(), key=lambda kv: kv[1][0]):
        if cut[:2] not in scenes and kind not in ("표정", "눈입"): continue     # 인물 판은 몇 개 안 되므로 1화 전체를 봄
        if kind in ("표정", "눈입"):
            if not _covered(files, f"{kind}_{who}"):
                out.append({"컷": cut, "일감": f"{kind} 판 {who}", "까닭": why + " — 상비 줄에 이 요청이 없음"})
        elif kind == "세트":
            pcs = [r["그림"] for r in rows if r["컷"][:2] in scenes and f"세트 {who}" in r["필요"]]
            st = {p: _state_files(os.path.join(geo, who), p) for p in pcs}
            if any(v != "있음" for v in st.values()):
                out.append({"컷": cut, "일감": f"세트 {who} 뼈대·깊이·윤곽(그림 {', '.join(pcs)})", "입체상태": st,
                            "까닭": why + " — 상비 줄에 세트 일감이 없음(상비주문.py 에 세트 종류가 없음)"})
        elif kind == "물건":
            o = objs.get(who) or {}
            m = o.get("방법") or ""
            if o.get("주문"):
                st = _result_state(art, (G.get("소품주문") or {}).get("회차"), o["주문"])
                if st != "있음": out.append({"컷": cut, "일감": f"1화 소품 설정 {o['주문']} {o.get('이름')}", "결과상태": st, "까닭": why})
            elif m.startswith("3D"):
                out.append({"컷": cut, "일감": f"3D 자산 놓기 {who} {o.get('이름')}", "까닭": why + " — 그리기 일이 아니라 세트 배치 일(방법: " + m + ")"})
    return out


# ───────────────────────── 이름 맞추기(standby_feed 와 같은 규칙) ─────────────────────────
def core_name(fname):
    s = os.path.basename(fname)
    s = s[:-5] if s.endswith(".json") else s
    for pre in ("상비_", "0_"):
        while s.startswith(pre): s = s[len(pre):]
    return re.sub(r"^P\d+_\d+_", "", s)


def lookup(table, fname, req=None):
    """우선순위표에서 요청 하나의 (점수, 규칙) — 없으면 (None, None)."""
    if not isinstance(table, dict): return None, None
    names = [core_name(fname)]
    rn = str((req or {}).get("회차") or "")
    if rn: names.append(re.sub(r"^상비[0-9A-Za-z]*_", "", rn))
    rules = table.get("점수") or []
    for n in names:
        for r in rules:
            if r.get("이름") == n: return r["점수"], r
    for n in names:
        best = None
        for r in rules:
            p = r.get("접두")
            if p and n.startswith(p) and (best is None or len(p) > len(best["접두"])): best = r
        if best: return best["점수"], best
    return None, None


def default_cuts(art=ART):
    p = os.path.join(art, "시사", f"{EP}_시사_컷표.json")
    return p if os.path.exists(p) else os.path.join(ROOT, "art", "편집", f"{EP}_시사_컷표.json")


def stale(table_path, cuts_path=None, art=ART, guseong=GUSEONG):
    """우선순위표를 다시 계산해야 하나 → 까닭(없으면 빈 글)."""
    if not os.path.exists(table_path): return "우선순위표 없음"
    t = _jload(table_path)
    if not isinstance(t, dict) or t.get("형식") != FORMAT: return "우선순위표를 읽을 수 없음"
    cp = cuts_path or default_cuts(art)
    if _md5(cp) and _md5(cp) != (t.get("컷표") or {}).get("지문"): return "컷표가 바뀜"
    if _md5(guseong) and _md5(guseong) != (t.get("구성") or {}).get("지문"): return "구성이 바뀜"
    return ""


def status(art=ART):
    sb = os.path.join(art, "상비요청"); tp = os.path.join(sb, "우선순위.json"); t = _jload(tp)
    try: files = sorted(f for f in os.listdir(sb) if f.endswith(".json") and f not in ("상태.json", "우선순위.json"))
    except OSError: files = []
    rows = []
    for f in files:
        s, r = lookup(t, f, _jload(os.path.join(sb, f), {}) or {})
        rows.append((s if s is not None else 10 ** 9, f, (r or {}).get("근거", "표에 없음 — 맨 뒤")))
    for s, f, why in sorted(rows): print(f"{s:>10} {f:34s} {why}")


# ───────────────────────── 자체 검사 ─────────────────────────
def self_test():
    import tempfile, shutil
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    # 얼굴 판정 규칙
    f, _ = faces_of("눈물이 번지는 새댁 얼굴, 새신랑을 봄", ["sae", "rang"]); must(f == ["sae"], "「새신랑을 봄」은 시선이 가는 쪽 — 새댁만 얼굴")
    f, _ = faces_of("새댁 어깨 너머로 해맑은 새신랑 얼굴", ["rang", "sae"]); must(f == ["rang"], "「새댁 어깨 너머」는 새댁 얼굴 안 보임")
    f, _ = faces_of("원경: 간판 아래 부부", ["sae", "rang"]); must(f == [], "원경은 얼굴 없음")
    f, _ = faces_of("방 전체, 부부 뒷모습 너머로 책상 위 통장", ["sae", "rang", "tongjang"]); must(f == ["tongjang"], "뒷모습 부부는 빼고 통장은 얼굴")
    f, _ = faces_of("새신랑 어깨 으쓱, 새댁(허리손)을 보며 외침 [sae 오른손]", ["sae", "rang"]); must(f == ["rang"], "괄호 낀 「새댁(허리손)을 보며」도 시선 쪽, [메모] 는 안 읽음")
    # 묶음 나눔이 상비주문.py 와 같은지
    ch = prop_chunks()
    if ch: must(len(ch) == 9 and ch[0][0] == "sofa" and "tape_measure" in ch[2], "소품 묶음 9개, 상비주문.py 와 같은 나눔(소품_1 첫 키 sofa, 소품_3 에 줄자)")
    # 이름 맞추기
    T = {"형식": FORMAT, "점수": [{"이름": "표정_sae", "점수": 5}, {"접두": "빠른그리기시험", "점수": 7}, {"접두": "깊이_방_", "점수": 3}, {"이름": "깊이_방", "점수": 3}]}
    must(lookup(T, "P1_01_표정_sae.json")[0] == 5 and lookup(T, "0_P1_01_표정_sae.json")[0] == 5 and lookup(T, "상비_P1_01_표정_sae.json")[0] == 5, "앞 0_·상비_·P1_01_ 을 떼고 맞춤")
    must(lookup(T, "P6_01_빠른그리기시험.json")[0] == 7 and lookup(T, "x.json", {"회차": "빠른그리기시험"})[0] == 7, "접두·회차로도 맞춤")
    must(lookup(T, "깊이_방문앞.json")[0] is None and lookup(T, "깊이_방.json")[0] == 3, "「깊이_방」 접두가 「깊이_방문앞」에 잘못 걸리지 않음")
    must(lookup(T, "설정_mil.json")[0] is None, "표에 없으면 None(맨 뒤)")
    # 가짜 저장소·대표 폴더로 구성 → 계산 → 컷표 바꾸면 다시 계산
    d = tempfile.mkdtemp(prefix="gs_"); r = os.path.join(d, "repo"); a = os.path.join(d, "art_train")
    w = lambda p, j: (os.makedirs(os.path.dirname(p), exist_ok=True), json.dump(j, open(p, "w", encoding="utf-8"), ensure_ascii=False))
    w(os.path.join(r, "art", "배치_동작", f"{EP}_거리.json"), {"장": [
        {"id": "k1", "설명": "원경: 거리와 부부", "인물": [{"누구": "sae"}, {"누구": "sin"}]},
        {"id": "k2", "설명": "외치는 새신랑, 새댁을 봄", "인물": [{"누구": "sae"}, {"누구": "sin"}]},
        {"id": "k3", "설명": "우는 새댁 얼굴", "인물": [{"누구": "sae"}]}]})
    w(os.path.join(r, "art", "배치_동작", f"{EP}_거실.json"), {"장": [{"id": "k4", "설명": "엄마 삿대질, 움츠린 새댁", "인물": [{"누구": "엄마"}, {"누구": "sae"}]}]})
    w(os.path.join(r, "art", "소품", f"{EP}_소품대장.json"), {"물건": [{"id": "S01", "이름": "가로수", "방법": "3D"}, {"id": "F02", "이름": "소파", "방법": "3D + 그림", "주문": "s01L-소품-23"}],
                                                          "컷별": {"k1": ["S01"], "k4": ["F02"]}})
    w(os.path.join(r, "art", "점검", f"검수_{EP}_컷별.json"), {"컷": {"k1": {"등급": "다시 그리기", "대상": "배경만"}, "k2": {"등급": "다시 그리기", "대상": "인물만"},
                                                                 "k3": {"등급": "통과"}, "k4": {"등급": "교체 예정"}}})
    w(os.path.join(r, "tools", "art", "애니1화", f"{EP}_각본.json"), {"장면": [{"줄": [{"누가": "sin", "종류": "대사", "글": "집주인이다!"}, {"누가": "sae", "종류": "대사", "글": "울었어."},
                                                                                {"누가": "엄마", "종류": "대사", "글": "말도 안 돼!"}]}]})
    w(os.path.join(r, "art", "작품", "배역표.json"), {"배역": [{"id": "neighbor", "나오는곳": [{"화": 2}]}], "1~3화에_필요없음": [{"이름": "시어머니(mil)"}]})
    for p in ("sae", "rang", "eomma", "neighbor", "mil", "zz"): w(os.path.join(r, "art", "인물", p + ".json"), {})
    gp = os.path.join(d, "구성.json"); _dump(gp, build_guseong(r))
    G = _jload(gp); must(G["그림"]["k2"]["얼굴"] == ["rang"] and G["그림"]["k1"]["소품"] == ["S01"], "구성: 얼굴·소품을 그림별로 모음")
    cuts = {"컷": [{"컷": "01-1", "갈래": "개그터짐", "그림": "k3", "등급": "통과", "시작초": 0, "길이초": 2},
                  {"컷": "02-1", "갈래": "오프닝", "그림": "k3", "등급": "통과", "시작초": 2, "길이초": 2},
                  {"컷": "03-1", "갈래": "정경", "그림": "k1", "등급": "다시 그리기", "시작초": 4, "길이초": 3},
                  {"컷": "03-2", "갈래": "대사", "그림": "k2", "등급": "다시 그리기", "시작초": 7, "길이초": 3},
                  {"컷": "03-3", "갈래": "대사", "그림": "k3", "등급": "통과", "시작초": 10, "길이초": 3},
                  {"컷": "04-1", "갈래": "대사", "그림": "k4", "등급": "교체 예정", "시작초": 13, "길이초": 3},
                  {"컷": "04-2", "갈래": "대사", "그림": "k9", "등급": "다시 그리기", "시작초": 16, "길이초": 3},
                  {"컷": "05-1", "갈래": "카드", "그림": None, "시작초": 19, "길이초": 2}],
            "자막": [{"시작초": 7.2, "끝초": 9.5, "종류": "대사", "행": ["집주인이다!"]}, {"시작초": 10.2, "끝초": 12, "종류": "대사", "행": ["울었어."]},
                     {"시작초": 13.2, "끝초": 15, "종류": "대사", "행": ["말도 안 돼!"]}, {"시작초": 16.2, "끝초": 18, "종류": "속말", "행": ["…"]}]}
    cp = os.path.join(a, "시사", f"{EP}_시사_컷표.json"); w(cp, cuts)
    pl = os.path.join(d, "소품목록.json"); w(pl, {"대상": [{"키": "sofa", "각도": ["a"]}] + [{"키": f"cat{i}", "각도": ["a"]} for i in range(20)]})
    tp = os.path.join(a, "상비요청", "우선순위.json")
    T = compute(cp, a, gp, pl, out=tp)
    sc = lambda n: lookup(T, n + ".json")[0]
    must(T["첫컷"] == "03-1", "첫 컷은 오프닝 다음 03-1")
    must(sc("세트_거리") == 1000 and sc("깊이윤곽_거리") == 1000, "03-1 배경 다시 → 세트 거리 점수가 가장 앞(1000)")
    must(sc("눈입_rang") == 1130 and sc("표정_rang") == 1120, "03-2 인물 다시 → 새신랑 표정 1120, 대사 화자 → 눈입 1130")
    must(sc("표정_sae") == 1320, "새댁 표정은 「새댁을 봄」(03-2)이 아니라 교체 예정 04-1 에서")
    must(sc("눈입_sae") == 1230, "통과 컷(03-3)이라도 대사가 있으면 눈입은 필요")
    must(sc("눈입_eomma") == 1330 and sc("표정_eomma") == 1320, "교체 예정 컷은 인물·배경 둘 다로 셈(엄마)")
    must(sc("소품_1") == 50300 and sc("소품_2") == 98002, "소품 묶음: 1화 물건(소파) 있으면 보조, 없으면 곁가지")
    must(sc("설정_neighbor") < sc("설정_mil") and sc("설정_neighbor") >= 90000 and sc("설정_zz") >= sc("설정_mil"), "곁가지 설정: 2화 인물 → 1~3화 없음·배역표 없음 차례, 모두 90000 넘음")
    must(sc("평가_가") < sc("채점_가") < sc("빠른그리기시험") < sc("설정_neighbor"), "평가 → 채점 → 빠른그리기시험 → 곁가지")
    must(any("k9" in u for u in T["모름"]), "구성에 없는 그림(k9)은 모름에 적고 추정하지 않음")
    must(any(x["일감"].startswith("세트 거리") and x["입체상태"]["k1"].startswith("모름") for x in T["부족"]), "부족: 세트 일감이 상비 줄에 없고 입체 폴더가 없으면 모름")
    must(stale(tp, cp, a, gp) == "", "막 계산한 표는 새것")
    cuts["컷"][2], cuts["컷"][3] = cuts["컷"][3], cuts["컷"][2]; w(cp, cuts)
    must(stale(tp, cp, a, gp) == "컷표가 바뀜", "컷표가 바뀌면 다시 계산해야 함으로 봄")
    T2 = compute(cp, a, gp, pl, out=tp)
    must(lookup(T2, "표정_rang.json")[0] == 1020 and lookup(T2, "세트_거리.json")[0] == 1100, "컷 순서를 바꾸면 점수도 따라 바뀜")
    shutil.rmtree(d, ignore_errors=True)
    # 저장소에서 돌 때: 진짜 자료로 03-1 이 첫 컷인지
    if os.path.exists(os.path.join(ROOT, "art", "편집", f"{EP}_시사_컷표.json")) and os.path.exists(GUSEONG):
        t = compute(os.path.join(ROOT, "art", "편집", f"{EP}_시사_컷표.json"), art=os.path.join(tempfile.gettempdir(), "없는_art"))
        must(t["첫컷"] == "03-1", "저장소 1화 컷표: 첫 컷 03-1")
        must(lookup(t, "세트_부동산앞.json")[0] == 1000, "저장소 1화: 부동산앞 세트가 맨 앞(03-1 배경만 다시 그리기)")
        must(all((lookup(t, f"설정_{p}.json")[0] or 0) >= 90000 for p in ("mil", "siljang", "codi", "neighbor", "jini", "dokkaebi", "ajeossi", "youngmom", "delivery", "seller")),
             "저장소 1화: 곁가지 인물 설정 10명은 모두 90000 넘음")
    print("자체 검사", "통과" if ok else "실패")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:] or ["자체검사"]
    if a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    elif a[0] == "구성":
        g = build_guseong(); _dump(GUSEONG, g); print("구성", len(g["그림"]), "그림 →", GUSEONG)
    elif a[0] == "계산":
        out = a[2] if len(a) > 2 else os.path.join(ART, "상비요청", "우선순위.json")
        t = compute(a[1] if len(a) > 1 else None, out=out)
        print("점수", len(t["점수"]), "줄 · 첫 컷", t["첫컷"], "· 모름", len(t["모름"]), "· 부족", len(t["부족"]), "→", out)
    elif a[0] == "상태": status()
    else: print(__doc__)
