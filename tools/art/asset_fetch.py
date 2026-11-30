# -*- coding: utf-8 -*-
r"""자산 수집기 — 열쇠 없이 되는 공개 자산 창고에서 낱말로 찾아 받아 자산창고에 두고 자산 대장에 적는다(2026-12-01 대표 「소품·배경·동물·식물 아카이브, 우리가 덧칠만」).

창고(이용 조건은 각 창고 공식 쪽에서 확인, 대장 「조건주소」에 적음)
  polyhaven  입체(glTF). 자산은 CC0(상업 사용·변형 자유, 출처 표기 의무 없음) https://polyhaven.com/license
             연결 창구 https://api.polyhaven.com (열쇠 없음, 고유한 이름표(User-Agent) 필수) — 이용약관 2.5 의 「Powered by Poly Haven」 표기는
             살아 있는 연결 창구를 남(사용자)에게 보여 줄 때의 조건이고, 받아 둔 CC0 자산에는 해당 없음(Public-API ToS.md)
  openverse  그림(2D) 검색. 기본은 CC0·공공영역(pdm)만 받음. 열쇠 없이 한 쪽 20건까지(넘으면 401). 창고 목록 통째 긁기는 약관 위반이라 낱말 검색만.
             이용 조건은 원 출처(위키미디어 등) 표시를 그대로 옮겨 적고 「원출처확인」 칸을 둔다(오픈버스가 조건을 보증하지 않음).
  열쇠가 필요한 창고(poly.pizza·sketchfab·스미스소니언)는 코드에 열쇠를 넣지 않는다 — D:\art_train\열쇠\<창고>.txt 에서 읽게만 해 둠(지금은 쓰지 않음).

자산창고 구조(작품·갈래로 나누어 쌓기)
  D:\art_train\자산창고\<창고>\<갈래>\<자산id>\   원본 파일 + 정보.json(창고가 준 원래 정보) + 미리보기
  갈래: 생활 · 자연 · 동물 · 건물 · 탈것 · 판타지 · 인물 · 질감 · 기타 (창고 분류·꼬리표·이름 낱말로 자동, --갈래 로 덮어씀)
  D:\art_train\자산창고\자산창고_대장.json   자산마다: 창고·id·이름·갈래·꼬리표·작품·종류(입체/그림)·이용조건·조건주소·출처주소·지은이·
                                            표기필요·표기문·받은때·파일·크기·쓰임(어느 회차에 어떤 방식으로 썼나 — asset3d.py 가 더함)
  D:\art_train\자산창고\출처표기_목록.txt     표기 의무가 있는 자산 중 실제로 쓴 것만 자동으로 모음(크레딧에 그대로 붙임)
  기록: D:\art_train\자산창고\수집기록.txt · 잠금: D:\art_train\자산창고\.수집.lock (동시에 두 번 돌지 않음)

  python asset_fetch.py 찾기 polyhaven chair [개수]          (받지 않고 후보만 보여 줌)
  python asset_fetch.py 받기 polyhaven chair 2 [--갈래 생활] [--작품 분투기] [--해상도 1k] [--질감]
  python asset_fetch.py 받기 openverse dog 3 [--조건 cc0,pdm]
  python asset_fetch.py 대장
  python asset_fetch.py 자체검사
창 없이 뒤에서 도는 작업 줄(art_jobs 「실행」 → 도구\자산시험.py)이 부르는 것을 전제로 한다. 인증 키·비밀값은 기록·화면에 남기지 않는다.
"""
import json, os, re, sys, time, urllib.parse, urllib.request

ART = os.environ.get("JJ_ART") or r"D:\art_train"
ROOT = os.path.join(ART, "자산창고")
LEDGER = "자산창고_대장.json"
CREDITS = "출처표기_목록.txt"
UA = "jj-art-asset-fetch/1.0"        # 창고 약관: 프로그램 이름을 밝힌 고유한 이름표(개인 정보는 넣지 않음)
KEYDIR = os.path.join(ART, "열쇠")    # 열쇠가 필요한 창고는 여기 파일에서만 읽음(코드·기록에 남기지 않음)
SAFE = re.compile(r"[^0-9A-Za-z가-힣_.\-]")

GROUPS = ("생활", "자연", "동물", "건물", "탈것", "판타지", "인물", "질감", "기타")
# 갈래 자동 판정: 앞 갈래가 먼저(판타지 낱말이 있으면 생활 낱말보다 앞섬)
GROUP_WORDS = [
    ("판타지", "medieval castle sword shield armor armour helmet knight dragon goblin orc skeleton skull potion torch treasure dungeon mace dagger "
              "axe halberd spear bow arrow crossbow wizard witch staff wand ruin catapult anvil gothic katana estoc saber sabre scroll throne"),
    ("인물", "person human man woman character people figure mannequin soldier"),
    ("동물", "animal dog puppy cat kitten horse cow pig bird chicken duck fish rat mouse rabbit deer sheep goat bull creature insect"),
    ("탈것", "vehicle car bicycle bike motorbike scooter truck bus boat ship cart wagon carriage train tram"),
    ("건물", "building house structure wall fence gate door window roof bridge tower shed barn kiosk stall street lamp streetlight bench hydrant"),
    ("자연", "nature plant plants tree trees flower flowers grass rock rocks stone ground cover bush shrub leaf leaves log stump moss succulent potted"),
    ("생활", "furniture chair table seating sofa couch bed shelf shelves cabinet drawer lamp lighting appliance appliances electronics television tv radio "
            "phone kettle teapot pot pan dish dishes cup bowl bottle jar container containers vase clock fan food kitchen office book books tool tools decorative prop props"),
]

_LOGDIR = [None]   # fetch(root=...) 가 정함 — 자체 검사 때 대표 컴퓨터 경로에 기록하지 않게

def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    try:
        d = _LOGDIR[0] or ROOT
        if os.name != "nt" and d == ROOT: return   # 대표 컴퓨터가 아니면 D:\ 경로에 쓰지 않음
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "수집기록.txt"), "a", encoding="utf-8") as f: f.write(s + "\n")
    except Exception: pass

class Lock:
    """자산창고 하나에 수집기 하나만. 죽은 잠금(30분 넘게 갱신 없음)은 치움."""
    def __init__(self, root, stale=1800): self.p = os.path.join(root, ".수집.lock"); self.stale = stale
    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > self.stale: os.remove(self.p)
        fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
        return self
    def __exit__(self, *a):
        try: os.remove(self.p)
        except Exception: pass

# ── 망 ───────────────────────────────────────────────────────────────────────────
def http_get(url, binary=False, timeout=60, headers=None):
    h = {"User-Agent": UA, "Accept": "*/*"}; h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        data = r.read()
    return data if binary else json.loads(data.decode("utf-8"))

def read_key(store):
    """열쇠가 필요한 창고용 — 대표 컴퓨터의 파일에서만 읽음. 없으면 None(그 창고는 건너뜀)."""
    p = os.path.join(KEYDIR, store + ".txt")
    try: return open(p, encoding="utf-8").read().strip() or None
    except Exception: return None

# ── 갈래·꼬리표 ──────────────────────────────────────────────────────────────────
def classify(words):
    toks = set()
    for w in words:
        for t in re.split(r"[^a-z0-9]+", str(w).lower().replace("_", " ")):
            if t: toks.add(t)
    for g, ws in GROUP_WORDS:
        if toks & set(ws.split()): return g
    return "기타"

def safe_name(s, n=80):
    s = SAFE.sub("_", str(s)).strip("._")[:n]
    return s or "자산"

def safe_rel(p):
    """창고가 준 상대 경로(textures/a.jpg)를 자산 폴더 안으로만. 위로 올라가거나 절대 경로면 None."""
    p = str(p).replace("\\", "/")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p): return None
    parts = [x for x in p.split("/") if x not in ("", ".")]
    if not parts or any(x == ".." for x in parts): return None
    return os.path.join(*[safe_name(x) for x in parts])

# ── 창고: Poly Haven(입체, CC0) ────────────────────────────────────────────────────
PH = "https://api.polyhaven.com"
PH_LICENSE = {"이용조건": "CC0 1.0", "조건주소": "https://polyhaven.com/license", "상업": True, "변형": True, "표기필요": False,
              "학습금지조항": "없음(확인 2026-12-01)", "창구조건": "https://github.com/Poly-Haven/Public-API/blob/master/ToS.md"}

def ph_search(q, n=5, get=http_get):
    """낱말 검색 → [(id, 정보)]. /search 는 입체 외 종류도 섞여 오므로 /assets?type=models 목록과 겹치는 것만."""
    models = get(f"{PH}/assets?type=models")
    try: hits = get(f"{PH}/search?" + urllib.parse.urlencode({"q": q, "type": "models", "limit": max(10, n * 4)}))
    except Exception: hits = None
    ids = []
    if isinstance(hits, dict):
        rs = hits.get("results") or hits.get("hits") or hits
        if isinstance(rs, dict): rs = sorted(rs.items(), key=lambda kv: -float(kv[1] if not isinstance(kv[1], dict) else kv[1].get("score", 0)))
        for it in rs:
            k = it[0] if isinstance(it, (list, tuple)) else (it.get("id") if isinstance(it, dict) else it)
            if k in models and k not in ids: ids.append(k)
    if len(ids) < n:   # 검색 창구가 바뀌었거나 결과가 모자라면: 이름·꼬리표·분류에 낱말이 든 것
        ql = q.lower().split()
        for k, v in models.items():
            txt = " ".join([k, str(v.get("name", ""))] + list(v.get("tags") or []) + list(v.get("categories") or [])).lower()
            if all(w in txt for w in ql) and k not in ids: ids.append(k)
    return [(k, models[k]) for k in ids[:n]]

def ph_fetch(aid, info, dst, res="1k", textures=False, get=http_get):
    files = get(f"{PH}/files/{urllib.parse.quote(aid)}")
    g = (files.get("gltf") or {})
    r = g.get(res) or g.get("1k") or (g[sorted(g)[0]] if g else None)
    if not r or "gltf" not in r: raise RuntimeError("glTF 파일 없음")
    main = r["gltf"]; got = []
    p = os.path.join(dst, safe_name(os.path.basename(urllib.parse.urlparse(main["url"]).path)))
    open(p, "wb").write(get(main["url"], binary=True)); got.append(p)
    for rel, it in (main.get("include") or {}).items():
        if not textures and not rel.lower().endswith(".bin"): continue   # 깊이·윤곽만 쓸 때는 형상(.bin)만 — 용량 1/10 이하
        sp = safe_rel(rel)
        if not sp: log("  위험한 경로라 건너뜀", rel); continue
        fp = os.path.join(dst, sp); os.makedirs(os.path.dirname(fp), exist_ok=True)
        open(fp, "wb").write(get(it["url"], binary=True)); got.append(fp)
    thumb = info.get("thumbnail_url")
    if thumb:
        try: tp = os.path.join(dst, "미리보기" + (os.path.splitext(urllib.parse.urlparse(thumb).path)[1] or ".png")); open(tp, "wb").write(get(thumb, binary=True)); got.append(tp)
        except Exception as e: log("  미리보기 못 받음", str(e)[:80])
    rec = dict(PH_LICENSE, 종류="입체", 이름=info.get("name") or aid, 지은이=", ".join((info.get("authors") or {}).keys()),
               출처주소=f"https://polyhaven.com/a/{aid}", 원래분류=info.get("categories") or [], 원래꼬리표=info.get("tags") or [],
               형식="glTF", 해상도=res, 질감=bool(textures), 면수=info.get("polycount"))
    return rec, got

# ── 창고: Openverse(그림 2D) ─────────────────────────────────────────────────────
OV = "https://api.openverse.org/v1/images/"
OV_LIC = {"cc0": ("CC0 1.0", False), "pdm": ("공공영역 표시(PDM)", False), "by": ("CC BY", True), "by-sa": ("CC BY-SA", True)}

def ov_search(q, n=5, lic="cc0,pdm", get=http_get, category="illustration"):
    ps = {"q": q, "license": lic, "page_size": min(20, max(n * 3, 5)), "mature": "false"}
    if category: ps["category"] = category
    rs = (get(OV + "?" + urllib.parse.urlencode(ps)) or {}).get("results") or []
    if len(rs) < n and category:   # 그림(삽화)이 모자라면 사진까지
        ps.pop("category"); rs += [r for r in ((get(OV + "?" + urllib.parse.urlencode(ps)) or {}).get("results") or []) if r.get("id") not in {x.get("id") for x in rs}]
    ok = [r for r in rs if str(r.get("license", "")).lower() in [x.strip() for x in lic.split(",")]]   # 창구가 준 조건을 다시 한 번 거름
    return [(r["id"], r) for r in ok[:n]]

def ov_fetch(aid, r, dst, get=http_get, **_):
    url = r.get("url"); ext = os.path.splitext(urllib.parse.urlparse(url or "").path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"): ext = "." + str(r.get("filetype") or "jpg").lower()
    if ext == ".svg" or ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"): raise RuntimeError(f"그림 형식 아님 {ext}")
    p = os.path.join(dst, "원본" + ext); open(p, "wb").write(get(url, binary=True))
    lic = str(r.get("license", "")).lower(); name, need = OV_LIC.get(lic, (lic, True))
    if r.get("license_version") and lic not in ("cc0", "pdm"): name += " " + str(r["license_version"])
    rec = {"종류": "그림", "이름": r.get("title") or aid, "지은이": r.get("creator") or "", "이용조건": name,
           "조건주소": r.get("license_url") or "", "상업": lic in ("cc0", "pdm", "by", "by-sa"), "변형": True, "표기필요": need,
           "표기문": r.get("attribution") or "", "출처주소": r.get("foreign_landing_url") or url, "원래창고": r.get("source") or r.get("provider"),
           "원래꼬리표": [t.get("name") for t in (r.get("tags") or []) if isinstance(t, dict)][:30], "크기": [r.get("width"), r.get("height")],
           "원출처확인": "필요(오픈버스는 원 출처의 조건 표시를 옮겨 줄 뿐 보증하지 않음)", "학습금지조항": "원 출처마다 다름 — 미확인"}
    return rec, [p]

STORES = {"polyhaven": (ph_search, ph_fetch), "openverse": (ov_search, ov_fetch)}

# ── 대장 ─────────────────────────────────────────────────────────────────────────
def ledger_path(root=None): return os.path.join(root or ROOT, LEDGER)

def load_ledger(root=None):
    try: return json.load(open(ledger_path(root), encoding="utf-8"))
    except Exception: return {"설명": "자산창고 대장 — asset_fetch.py 가 적고 asset3d.py 가 「쓰임」을 더함", "자산": []}

def save_ledger(L, root=None):
    p = ledger_path(root); os.makedirs(os.path.dirname(p), exist_ok=True); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(L, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)

def find_rec(L, store, aid):
    return next((r for r in L["자산"] if r.get("창고") == store and r.get("id") == aid), None)

def mark_used(store, aid, round_name, how, root=None):
    """자산을 실제로 쓴 회차·방식을 대장에 더하고, 표기 의무가 있으면 출처표기 목록을 다시 만든다."""
    root = root or ROOT; L = load_ledger(root); r = find_rec(L, store, aid)
    if not r: log("  대장에 없는 자산", store, aid); return None
    use = r.setdefault("쓰임", [])
    if not any(u.get("회차") == round_name and u.get("방식") == how for u in use):
        use.append({"회차": round_name, "방식": how, "때": time.strftime("%Y-%m-%d %H:%M")})
    save_ledger(L, root); write_credits(L, root); return r

def write_credits(L, root=None):
    rows = [r for r in L["자산"] if r.get("표기필요") and r.get("쓰임")]
    lines = ["# 출처 표기 목록 — 표기 의무가 있는 자산 중 실제로 쓴 것(자동 생성, 손으로 고치지 말 것)", ""]
    for r in sorted(rows, key=lambda x: (x.get("창고", ""), x.get("이름", ""))):
        t = r.get("표기문") or f"\"{r.get('이름')}\" — {r.get('지은이') or '지은이 미상'}, {r.get('이용조건')}"
        lines.append(f"{t} · {r.get('출처주소', '')} · 쓴 회차: {', '.join(sorted({u['회차'] for u in r['쓰임']}))}")
    if not rows: lines.append("(없음 — 지금까지 쓴 자산은 모두 표기 의무 없음)")
    with open(os.path.join(root or ROOT, CREDITS), "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")

# ── 받기 ─────────────────────────────────────────────────────────────────────────
def fetch(store, q, n=1, group=None, works=("공통",), lic=None, res="1k", textures=False, root=None, get=http_get, only_free_credit=True, max_faces=None):
    """찾아서 n 개 받기. 이미 대장에 있으면 건너뜀. max_faces: 면 수가 넘는 입체(나무 등 수십만 면)는 후보에서 뺌. 돌려줌: 대장 기록 목록."""
    root = root or ROOT; _LOGDIR[0] = root
    if store not in STORES: raise ValueError(f"모르는 창고 {store} — {', '.join(STORES)}")
    search, fetch_one = STORES[store]; out = []
    with Lock(root):
        L = load_ledger(root)
        kw = {"lic": lic} if (lic and store == "openverse") else {}
        cands = search(q, n * 3 if max_faces else n, get=get, **kw)
        if max_faces:
            cands = [c for c in cands if not (c[1].get("polycount") and int(c[1]["polycount"]) > max_faces)][:n]
        log(f"[{store}] 「{q}」 후보 {len(cands)}건")
        for aid, info in cands:
            aid_s = safe_name(aid)
            old = find_rec(L, store, aid_s)
            if old: log("  이미 있음", aid_s); out.append(old); continue
            words = [q, aid] + list(info.get("categories") or []) + list(info.get("tags") or []) + [info.get("name") or info.get("title") or ""]
            words += [t.get("name") for t in info.get("tags") or [] if isinstance(t, dict)]
            g = group if group in GROUPS else classify([w for w in words if isinstance(w, str)])
            dst = os.path.join(root, store, g, aid_s); os.makedirs(dst, exist_ok=True)
            try:
                rec, files = fetch_one(aid, info, dst, get=get, res=res, textures=textures)
            except Exception as e:
                log("  받기 실패", aid_s, repr(e)[:200]); continue
            if only_free_credit and not rec.get("상업"):
                log("  상업 사용 불가 조건이라 버림", aid_s, rec.get("이용조건")); continue
            json.dump(info, open(os.path.join(dst, "정보.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            rec = dict(rec, 창고=store, id=aid_s, 갈래=g, 작품=list(works), 찾은낱말=q,
                       꼬리표=sorted({w.lower() for w in words if isinstance(w, str) and w and len(w) < 40})[:40],
                       폴더=os.path.relpath(dst, root), 파일=[os.path.relpath(f, dst) for f in files],
                       크기바이트=sum(os.path.getsize(f) for f in files), 받은때=time.strftime("%Y-%m-%d %H:%M:%S"))
            L["자산"].append(rec); save_ledger(L, root)
            log(f"  받음 {aid_s} · 갈래 {g} · {rec['이용조건']} · 파일 {len(files)}개 {rec['크기바이트'] // 1024}KB")
            out.append(rec)
        write_credits(L, root)
    return out

def asset_dir(rec, root=None): return os.path.join(root or ROOT, rec["폴더"])

def main_file(rec, root=None):
    d = asset_dir(rec, root)
    for f in rec.get("파일") or []:
        if f.lower().endswith((".gltf", ".glb", ".obj", ".fbx", ".blend")) or (rec.get("종류") == "그림" and f.startswith("원본")): return os.path.join(d, f)
    return None

# ── 자체 검사(망 없이: 창고 응답을 흉내 냄) ─────────────────────────────────────────
def self_test():
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    root = tempfile.mkdtemp(prefix="자산창고_")
    calls = []
    FAKE = {
        f"{PH}/assets?type=models": {"WoodenChair_01": {"name": "Wooden Chair 01", "categories": ["furniture", "seating"], "tags": ["chair", "wood"],
                                                         "authors": {"누군가": "All"}, "thumbnail_url": "https://cdn/x.webp", "polycount": 1200},
                                     "kite_shield": {"name": "Kite Shield", "categories": ["props", "weapons"], "tags": ["medieval", "shield"], "authors": {}}},
        f"{PH}/files/WoodenChair_01": {"gltf": {"1k": {"gltf": {"url": "https://dl/WoodenChair_01_1k.gltf", "include": {
            "WoodenChair_01.bin": {"url": "https://dl/a.bin"}, "textures/diff_1k.jpg": {"url": "https://dl/d.jpg"}, "../../나쁜.bin": {"url": "https://dl/bad.bin"}}}}}},
        f"{PH}/files/kite_shield": {"gltf": {"1k": {"gltf": {"url": "https://dl/kite_shield_1k.gltf", "include": {"kite_shield.bin": {"url": "https://dl/k.bin"}}}}}},
    }
    def get(url, binary=False, **_):
        calls.append(url)
        if binary: return b"\x00" * 10
        if url.startswith(f"{PH}/search"): return {"results": {"WoodenChair_01": 0.7, "courtyard": 0.5, "kite_shield": 0.4}}
        if url.startswith(OV):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            must(q.get("license") == ["cc0,pdm"] and int(q["page_size"][0]) <= 20, "오픈버스: 조건 거름 cc0·pdm, 한 쪽 20건 넘지 않음(열쇠 없이)")
            return {"results": [{"id": "ov1", "title": "dog drawing", "url": "https://img/dog.png", "license": "cc0", "creator": "a", "tags": [{"name": "dog"}]},
                                {"id": "ov2", "title": "dog nc", "url": "https://img/d2.png", "license": "by-nc", "tags": []}]}
        return FAKE[url]
    r = fetch("polyhaven", "chair", 2, root=root, get=get)
    must(len(r) == 2 and r[0]["id"] == "WoodenChair_01" and r[0]["갈래"] == "생활", "폴리헤이븐: 검색 → 입체만, 의자는 「생활」 갈래")
    must(r[1]["갈래"] == "판타지", "중세 방패는 「판타지」 갈래(판타지 낱말이 먼저)")
    d = os.path.join(root, "polyhaven", "생활", "WoodenChair_01")
    must(os.path.exists(os.path.join(d, "WoodenChair_01_1k.gltf")) and os.path.exists(os.path.join(d, "WoodenChair_01.bin")), "glTF + 형상(.bin) 받음")
    must(not os.path.exists(os.path.join(d, "textures")), "질감은 기본으로 받지 않음(깊이·윤곽만 쓰므로)")
    must(not any("bad.bin" in c for c in calls), "위로 올라가는 경로(../)는 받지 않음")
    L = load_ledger(root); rec = find_rec(L, "polyhaven", "WoodenChair_01")
    must(rec and rec["이용조건"] == "CC0 1.0" and rec["표기필요"] is False and rec["조건주소"].startswith("https://polyhaven.com/license"), "대장: 이용 조건·조건 주소·표기 의무")
    must(rec["작품"] == ["공통"] and "chair" in rec["꼬리표"] and rec["출처주소"].endswith("/a/WoodenChair_01"), "대장: 작품·꼬리표·출처 주소")
    must(main_file(rec, root).endswith(".gltf"), "본 파일 찾기")
    n0 = len(calls); fetch("polyhaven", "chair", 1, root=root, get=get)
    must(not any("/files/" in c for c in calls[n0:]), "이미 받은 자산은 다시 받지 않음")
    r2 = fetch("openverse", "dog", 3, root=root, get=get, group="동물")
    must(len(r2) == 1 and r2[0]["종류"] == "그림" and r2[0]["갈래"] == "동물", "오픈버스: 비상업(by-nc)은 창구가 보내도 다시 걸러 버림")
    mark_used("polyhaven", "WoodenChair_01", "자산시험", "깊이·윤곽", root=root)
    c = open(os.path.join(root, CREDITS), encoding="utf-8").read()
    must("없음" in c, "출처표기 목록: CC0 만 썼으면 「없음」")
    L = load_ledger(root); L["자산"].append({"창고": "x", "id": "by1", "이름": "벤치", "지은이": "홍", "이용조건": "CC BY 4.0", "표기필요": True, "출처주소": "https://e/1"})
    save_ledger(L, root); mark_used("x", "by1", "s02", "밑그림 0.7", root=root)
    c = open(os.path.join(root, CREDITS), encoding="utf-8").read()
    must("벤치" in c and "CC BY 4.0" in c and "s02" in c, "출처표기 목록: 표기 의무 자산을 쓰면 자동으로 쌓임")
    with Lock(root):
        try: Lock(root).__enter__(); must(False, "잠금")
        except FileExistsError: must(True, "잠금: 동시에 두 번 돌지 않음")
    must(classify(["potted_plant_02"]) == "자연" and classify(["bicycle"]) == "탈것" and classify(["dragon"]) == "판타지", "갈래 자동 판정")
    must(safe_rel("textures/a.jpg") and safe_rel("/etc/x") is None and safe_rel("C:/x") is None, "경로 거르기")
    print("자체 검사 통과" if ok else "자체 검사 실패", flush=True)
    return ok

def _opt(args, k, d=None):
    if k in args:
        i = args.index(k); v = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith("--") else True
        return v
    return d

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    if a[0] == "대장":
        L = load_ledger(); from collections import Counter
        print(len(L["자산"]), "건", dict(Counter((r.get("창고"), r.get("갈래")) for r in L["자산"])))
    elif a[0] == "찾기":
        s, q = a[1], a[2]; n = int(a[3]) if len(a) > 3 and a[3].isdigit() else 5
        for k, v in STORES[s][0](q, n): print(k, (v.get("name") or v.get("title") or "")[:60], v.get("license", "CC0"))
    elif a[0] == "받기":
        s, q = a[1], a[2]; n = int(a[3]) if len(a) > 3 and a[3].isdigit() else 1
        fetch(s, q, n, group=_opt(a, "--갈래"), works=tuple(str(_opt(a, "--작품", "공통")).split(",")), lic=_opt(a, "--조건"),
              res=_opt(a, "--해상도", "1k"), textures=bool(_opt(a, "--질감", False)))
