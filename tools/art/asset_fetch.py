# -*- coding: utf-8 -*-
r"""자산 수집기 — 열쇠 없이 되는 공개 자산 창고에서 낱말로 찾아 받아 자산창고에 두고 자산 대장에 적는다(2026-12-01 대표 「소품·배경·동물·식물 아카이브, 우리가 덧칠만」).

창고(이용 조건은 각 창고 공식 쪽에서 확인, 대장 「조건주소」에 적음)
  polyhaven  입체(glTF). 자산은 CC0(상업 사용·변형 자유, 출처 표기 의무 없음) https://polyhaven.com/license
             연결 창구 https://api.polyhaven.com (열쇠 없음, 고유한 이름표(User-Agent) 필수) — 이용약관 2.5 의 「Powered by Poly Haven」 표기는
             살아 있는 연결 창구를 남(사용자)에게 보여 줄 때의 조건이고, 받아 둔 CC0 자산에는 해당 없음(Public-API ToS.md)
  openverse  그림(2D) 검색. 기본은 CC0·공공영역(pdm)·CC BY(표기 의무) 받음(2026-12-01 대표 결정 「표기 필요한 것도 쓴다」). 열쇠 없이 한 쪽 20건까지(넘으면 401). 창고 목록 통째 긁기는 약관 위반이라 낱말 검색만.
             이용 조건은 원 출처(위키미디어 등) 표시를 그대로 옮겨 적고 「원출처확인」 칸을 둔다(오픈버스가 조건을 보증하지 않음).
  polypizza  입체(glb). 자산마다 CC0 또는 CC BY — 열쇠 파일 D:\art_train\열쇠\polypizza.txt 가 있을 때만 켜짐(없으면 건너뜀, 코드·기록에 열쇠를 남기지 않음).
             연결 창구 https://api.poly.pizza/v1 (머리글 X-Auth-Token). 열쇠는 대표가 poly.pizza 가입 → 설정의 연결 창구(API) 쪽에서 직접 발급.
  sketchfab·objaverse 는 쓰지 않음(생성 모델 쪽 쓰임 제한).

이용 조건 문지기(2026-12-01 대표 결정, judge_license)
  허용: CC0 · 공공영역(PDM) · QAL(Quaternius, 상업 가능·표기 불필요) · CC BY(표기 의무 — 대장 「표기필요」=참, 쓴 화의 크레딧에 자동으로 쌓임)
        · 공공누리 제1유형(출처 표시만 하면 상업·변경 가능 — 표기 의무) · 오픈 글꼴 사용권(SIL OFL — 글꼴로 만든 그림·영상은 자유, 글꼴 파일 단독 판매만 금지)
  거절: 비상업(NC) · 변경금지(ND) · 동일조건(SA) · 공공누리 제2유형(상업 금지)·제3유형(변경 금지)·제4유형(둘 다 금지) · 조건 불명 — 거절 사유는 자산창고\거절기록.jsonl 에 남김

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
  python asset_fetch.py 받기 polypizza dragon 3           (열쇠 파일이 있을 때만)
  python asset_fetch.py 쓰임 <창고> <자산id> <화> <컷> [방식]   (실제로 쓴 화·컷 기록 → 표기 의무면 크레딧에 쌓임)
  python asset_fetch.py 크레딧 <화>                        (그 화 엔딩 크레딧용 출처 표기 목록 → 자산창고\크레딧\<화>_출처표기.txt·.json)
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

class FormatMissing(RuntimeError):
    """창고에 우리가 읽는 형식(glTF)이 없는 자산(블렌더·FBX 만 있는 것 등). 다시 받아도 같으므로 건너뛰고 기록만 한다(2026-12-01)."""

def ph_fetch(aid, info, dst, res="1k", textures=False, get=http_get):
    files = get(f"{PH}/files/{urllib.parse.quote(aid)}")
    g = (files.get("gltf") or {}) if isinstance(files, dict) else {}
    r = g.get(res) or g.get("1k") or (g[sorted(g)[0]] if g else None)
    if not r or "gltf" not in r:
        have = sorted(k for k in (files or {}) if isinstance(files, dict)) if isinstance(files, dict) else []
        raise FormatMissing("glTF 파일 없음" + (f"(있는 형식: {', '.join(have)[:80]})" if have else ""))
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


# ── 이용 조건 문지기(2026-12-01 대표 결정) ─────────────────────────────────────────────
def judge_license(name):
    """이용 조건 글자 → (허용?, 표기필요?, 사유). CC0·공공영역·QAL 은 표기 없이, CC BY 는 표기 의무로 허용.
    비상업(NC)·변경금지(ND)·동일조건(SA)·조건 불명은 거절(SA 는 우리 결과물까지 같은 조건으로 풀어야 해서 뺌)."""
    t = re.sub(r"[\s_]+", "-", str(name or "").strip().lower())
    if not t or t in ("-", "none", "unknown", "미상", "?"): return False, None, "조건 불명"
    # 2026-12-01 공공누리(공공저작물 자유이용허락, 문화체육관광부) — 유형 번호로 가름. 1유형 = 출처 표시만, 2 = +상업 금지, 3 = +변경 금지, 4 = 둘 다.
    if "공공누리" in t or "kogl" in t or "koreaopengovernmentlicense" in t.replace("-", ""):
        m = re.search(r"(?:제|type|유형|-)?-?([1-4])-?(?:유형|형)?", re.sub(r"kogl|공공누리", "", t))
        n = int(m.group(1)) if m else None
        if n == 1: return True, True, "공공누리 제1유형(출처 표시 — 상업·변경 가능)"
        why = {2: "상업적 이용 금지", 3: "변경 금지", 4: "상업적 이용 금지·변경 금지"}.get(n)
        return False, None, (f"공공누리 제{n}유형({why})" if why else "공공누리 유형 불명")
    # 오픈 글꼴 사용권(SIL Open Font License 1.1): 글꼴을 써서 만든 그림·영상·인쇄물은 상업 사용 자유, 표기 의무 없음. 글꼴 파일 단독 판매·예약 글꼴 이름으로 고친 글꼴 배포만 금지
    if re.match(r"^(sil-?)?ofl(-?[0-9.]+)?$", t) or "open-font-license" in t or "openfontlicense" in t.replace("-", "") or "오픈-글꼴" in t or "오픈글꼴" in t:
        return True, False, "오픈 글꼴 사용권(SIL OFL — 결과물 상업 사용 가능, 글꼴 단독 판매 금지)"
    if "nc" in re.split(r"[^a-z]+", t) or "noncommercial" in t or "non-commercial" in t: return False, None, "비상업(NC)"
    if "nd" in re.split(r"[^a-z]+", t) or "noderiv" in t: return False, None, "변경금지(ND)"
    if "sa" in re.split(r"[^a-z]+", t) or "sharealike" in t or "share-alike" in t: return False, None, "동일조건(SA)"
    if t.startswith(("cc0", "cc-0", "cczero")) or "publicdomain-zero" in t or t in ("pdm", "public-domain", "publicdomain", "공공영역") or "공공영역" in t:
        return True, False, "CC0·공공영역"
    if t.startswith("qal") or "quaternius" in t: return True, False, "QAL(상업 가능·표기 불필요)"
    if re.match(r"^(cc-?)?by(-?[0-9.]+)?$", t) or t.startswith("cc-by") or t.startswith("attribution"):
        return True, True, "CC BY(표기 의무)"
    return False, None, f"조건 불명({str(name)[:40]})"

def reject_log(store, aid, lic, why, root=None, extra=None):
    """거절한 자산을 기록(왜 안 받았는지 나중에 볼 수 있게)."""
    d = root or ROOT
    if os.name != "nt" and d == ROOT: return
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "거절기록.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "창고": store, "id": aid, "이용조건": lic, "사유": why}, **(extra or {})), ensure_ascii=False) + "\n")
    except Exception: pass

# ── 창고: Openverse(그림 2D) ─────────────────────────────────────────────────────
OV = "https://api.openverse.org/v1/images/"
OV_LIC = {"cc0": ("CC0 1.0", False), "pdm": ("공공영역 표시(PDM)", False), "by": ("CC BY", True), "by-sa": ("CC BY-SA", True)}
OV_DEFAULT = "cc0,pdm,by"   # 2026-12-01 대표 결정: 표기 의무(CC BY)도 받음. by-sa·nc·nd 는 넣지 않음

def ov_search(q, n=5, lic=OV_DEFAULT, get=http_get, category="illustration"):
    ps = {"q": q, "license": lic, "page_size": min(20, max(n * 3, 5)), "mature": "false"}
    if category: ps["category"] = category
    rs = (get(OV + "?" + urllib.parse.urlencode(ps)) or {}).get("results") or []
    if len(rs) < n and category:   # 그림(삽화)이 모자라면 사진까지
        ps.pop("category"); rs += [r for r in ((get(OV + "?" + urllib.parse.urlencode(ps)) or {}).get("results") or []) if r.get("id") not in {x.get("id") for x in rs}]
    want = [x.strip() for x in lic.split(",")]
    ok = [r for r in rs if str(r.get("license", "")).lower() in want]   # 창구가 준 조건을 다시 한 번 거름(문지기는 fetch 에서 한 번 더)
    return [(r["id"], r) for r in ok[:n]]

def ov_fetch(aid, r, dst, get=http_get, **_):
    url = r.get("url"); ext = os.path.splitext(urllib.parse.urlparse(url or "").path)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"): ext = "." + str(r.get("filetype") or "jpg").lower()
    if ext == ".svg" or ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"): raise RuntimeError(f"그림 형식 아님 {ext}")
    p = os.path.join(dst, "원본" + ext); open(p, "wb").write(get(url, binary=True))
    lic = str(r.get("license", "")).lower(); name, need = OV_LIC.get(lic, (lic, True))
    if r.get("license_version") and lic not in ("cc0", "pdm"): name += " " + str(r["license_version"])
    rec = {"종류": "그림", "이름": r.get("title") or aid, "지은이": r.get("creator") or "", "이용조건": name,
           "조건주소": r.get("license_url") or "", "상업": lic in ("cc0", "pdm", "by"), "변형": True, "표기필요": need,
           "표기문": r.get("attribution") or "", "조건원문": lic, "출처주소": r.get("foreign_landing_url") or url, "원래창고": r.get("source") or r.get("provider"),
           "원래꼬리표": [t.get("name") for t in (r.get("tags") or []) if isinstance(t, dict)][:30], "크기": [r.get("width"), r.get("height")],
           "원출처확인": "필요(오픈버스는 원 출처의 조건 표시를 옮겨 줄 뿐 보증하지 않음)", "학습금지조항": "원 출처마다 다름 — 미확인"}
    return rec, [p]


# ── 창고: Poly Pizza(입체 glb, 자산마다 CC0 또는 CC BY) — 열쇠 파일이 있을 때만 ─────────────────
PP = "https://api.poly.pizza/v1"

def pp_key():
    return read_key("polypizza")

def pp_search(q, n=5, get=http_get, **_):
    k = pp_key()
    if not k: log("  polypizza 열쇠 파일 없음 → 건너뜀", os.path.join(KEYDIR, "polypizza.txt")); return []
    rs = (get(f"{PP}/search/{urllib.parse.quote(q)}?" + urllib.parse.urlencode({"limit": min(32, max(n * 3, 6))}), headers={"X-Auth-Token": k}) or {}).get("results") or []
    out = []
    for r in rs:
        r = dict(r); r["license"] = r.get("Licence") or r.get("License") or ""
        r["name"] = r.get("Title"); r["tags"] = r.get("Tags") or []; r["categories"] = [r.get("Category")] if r.get("Category") else []
        out.append((str(r.get("ID")), r))
    return out[:n * 3]

def pp_fetch(aid, r, dst, get=http_get, **_):
    url = r.get("Download")
    if not url: raise RuntimeError("내려받기 주소 없음")
    p = os.path.join(dst, safe_name(aid) + ".glb"); open(p, "wb").write(get(url, binary=True)); got = [p]
    if r.get("Thumbnail"):
        try: tp = os.path.join(dst, "미리보기.jpg"); open(tp, "wb").write(get(r["Thumbnail"], binary=True)); got.append(tp)
        except Exception as e: log("  미리보기 못 받음", str(e)[:80])
    lic = str(r.get("license") or ""); okk, need, why = judge_license(lic)
    cr = r.get("Creator") or {}
    who = cr.get("Username") if isinstance(cr, dict) else str(cr)
    rec = {"종류": "입체", "이름": r.get("Title") or aid, "지은이": who or "", "이용조건": lic, "조건원문": lic,
           "조건주소": "https://creativecommons.org/licenses/by/4.0/" if need else "https://creativecommons.org/publicdomain/zero/1.0/",
           "상업": bool(okk), "변형": bool(okk), "표기필요": bool(need), "출처주소": f"https://poly.pizza/m/{aid}",
           "지은이주소": cr.get("PURL") if isinstance(cr, dict) else "", "형식": "glb", "면수": r.get("TriangleCount"), "움직임": r.get("Animated"),
           "원래꼬리표": r.get("Tags") or [], "학습금지조항": "미확인(창구 약관 확인 필요)"}
    if need: rec["표기문"] = f"\"{rec['이름']}\" by {who or '지은이 미상'} ({lic}) — poly.pizza/m/{aid}"
    return rec, got

STORES = {"polyhaven": (ph_search, ph_fetch), "openverse": (ov_search, ov_fetch), "polypizza": (pp_search, pp_fetch)}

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

def mark_used(store, aid, round_name, how, root=None, 화=None, 컷=None, 부품=None):
    """자산을 실제로 쓴 회차·방식(그리고 화·컷)을 대장에 더하고, 표기 의무가 있으면 출처표기 목록을 다시 만든다.
    round_name: 옛 부름(회차 이름) 그대로 둠. 화·컷: 본편에서 쓸 때 — 엔딩 크레딧을 화별로 뽑는 근거.
    부품: 묶음(asset_packs.py) 안의 낱개 파일(상대 경로)을 썼을 때."""
    root = root or ROOT; L = load_ledger(root); r = find_rec(L, store, aid)
    if not r: log("  대장에 없는 자산", store, aid); return None
    use = r.setdefault("쓰임", [])
    u = {"회차": round_name, "방식": how}
    if 화: u["화"] = str(화)
    if 컷: u["컷"] = str(컷)
    if 부품: u["부품"] = str(부품)
    if not any(all(x.get(k) == v for k, v in u.items()) for x in use):
        use.append(dict(u, 때=time.strftime("%Y-%m-%d %H:%M")))
    save_ledger(L, root); write_credits(L, root); return r

def record_use(store, aid, 화, 컷, how="장면", root=None, 부품=None):
    """본편용 쓰임 기록(화·컷). 장면 조립·덧칠 쪽이 자산을 실제 컷에 넣을 때 부른다. 잠금 없이 대장만 고침(짧음)."""
    return mark_used(store, aid, str(화), how, root=root, 화=화, 컷=컷, 부품=부품)

def _credit_line(r):
    t = r.get("표기문") or f"\"{r.get('이름')}\" — {r.get('지은이') or '지은이 미상'}, {r.get('이용조건')}"
    return t

def write_credits(L, root=None):
    rows = [r for r in L["자산"] if r.get("표기필요") and r.get("쓰임")]
    lines = ["# 출처 표기 목록 — 표기 의무가 있는 자산 중 실제로 쓴 것(자동 생성, 손으로 고치지 말 것)", ""]
    for r in sorted(rows, key=lambda x: (x.get("창고", ""), x.get("이름", ""))):
        hw = sorted({u["화"] for u in r["쓰임"] if u.get("화")}) or sorted({u["회차"] for u in r["쓰임"]})
        lines.append(f"{_credit_line(r)} · {r.get('출처주소', '')} · 쓴 화: {', '.join(hw)}")
    if not rows: lines.append("(없음 — 지금까지 쓴 자산은 모두 표기 의무 없음)")
    with open(os.path.join(root or ROOT, CREDITS), "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")

def credits_for(화, root=None, write=True):
    r"""그 화에 실제로 쓴 표기 의무 자산 → 엔딩 크레딧용 목록 [{이름, 지은이, 조건, 조건주소, 출처주소, 컷, 문구}].
    write=True 면 자산창고\크레딧\<화>_출처표기.txt(크레딧에 그대로 붙일 줄) · .json(편집 도구용) 을 쓴다."""
    root = root or ROOT; L = load_ledger(root); 화 = str(화); out = []
    for r in L["자산"]:
        if not r.get("표기필요"): continue
        cuts = sorted({u.get("컷") for u in (r.get("쓰임") or []) if u.get("화") == 화 and u.get("컷")})
        if not any(u.get("화") == 화 for u in (r.get("쓰임") or [])): continue
        out.append({"이름": r.get("이름"), "지은이": r.get("지은이") or "지은이 미상", "조건": r.get("이용조건"), "조건주소": r.get("조건주소", ""),
                    "출처주소": r.get("출처주소", ""), "창고": r.get("창고"), "id": r.get("id"), "컷": cuts,
                    "문구": f"{r.get('이름')} — {r.get('지은이') or '지은이 미상'} · {r.get('이용조건')} · {r.get('출처주소', '')}"})
    out.sort(key=lambda x: (str(x["지은이"]).lower(), str(x["이름"]).lower()))
    if write:
        d = os.path.join(root, "크레딧"); os.makedirs(d, exist_ok=True)
        head = [f"# {화} 엔딩 크레딧 — 출처 표기(자산창고 대장에서 자동 생성 {time.strftime('%Y-%m-%d %H:%M')})", ""]
        body = [x["문구"] for x in out] or ["(이 화에 쓴 표기 의무 자산 없음)"]
        with open(os.path.join(d, f"{safe_name(화)}_출처표기.txt"), "w", encoding="utf-8") as f: f.write("\n".join(head + body) + "\n")
        with open(os.path.join(d, f"{safe_name(화)}_출처표기.json"), "w", encoding="utf-8") as f: json.dump({"화": 화, "항목": out}, f, ensure_ascii=False, indent=1)
    return out

# ── 받기 ─────────────────────────────────────────────────────────────────────────
def fetch(store, q, n=1, group=None, works=("공통",), lic=None, res="1k", textures=False, root=None, get=http_get, only_free_credit=True, max_faces=None):
    """찾아서 n 개 받기. 이미 대장에 있으면 건너뜀. max_faces: 면 수가 넘는 입체(나무 등 수십만 면)는 후보에서 뺌. 돌려줌: 대장 기록 목록."""
    root = root or ROOT; _LOGDIR[0] = root
    if store not in STORES: raise ValueError(f"모르는 창고 {store} — {', '.join(STORES)}")
    search, fetch_one = STORES[store]; out = []
    with Lock(root):
        L = load_ledger(root)
        kw = {"lic": lic} if (lic and store == "openverse") else {}
        if store == "polypizza" and not pp_key():
            log("  polypizza 열쇠 파일이 없어 건너뜀(대표가 발급해 D:\\art_train\\열쇠\\polypizza.txt 에 두면 켜짐)"); return out
        cands = search(q, n * 3 if max_faces else n, get=get, **kw)
        if max_faces:
            cands = [c for c in cands if not (c[1].get("polycount") and int(c[1]["polycount"]) > max_faces)][:n]
        log(f"[{store}] 「{q}」 후보 {len(cands)}건")
        for aid, info in cands:
            if len(out) >= n: break   # 거절로 모자랄 때를 대비해 후보를 넉넉히 받아 오므로, n 개 채우면 멈춤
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
            okk, need, why = judge_license(rec.get("조건원문") or rec.get("이용조건"))
            if only_free_credit and not okk:   # 2026-12-01 대표 결정: CC0·공공영역·QAL + CC BY 만. NC·ND·SA·불명은 거절하고 사유를 남김
                log("  이용 조건 거절", aid_s, rec.get("이용조건"), "—", why); reject_log(store, aid_s, rec.get("이용조건"), why, root, {"출처주소": rec.get("출처주소")})
                for f in files:
                    try: os.remove(f)
                    except Exception: pass
                try: os.rmdir(dst)
                except Exception: pass
                continue
            rec["표기필요"] = bool(need); rec["조건판정"] = why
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
            must(q.get("license")[0].startswith("cc0,pdm") and int(q["page_size"][0]) <= 20, "오픈버스: 조건 거름(cc0·pdm·by), 한 쪽 20건 넘지 않음(열쇠 없이)")
            return {"results": [{"id": "ov1", "title": "dog drawing", "url": "https://img/dog.png", "license": "cc0", "creator": "a", "tags": [{"name": "dog"}]},
                                {"id": "ov2", "title": "dog nc", "url": "https://img/d2.png", "license": "by-nc", "tags": []},
                                {"id": "ov3", "title": "dog by", "url": "https://img/d3.png", "license": "by", "license_version": "4.0", "creator": "김작가",
                                 "license_url": "https://creativecommons.org/licenses/by/4.0/", "attribution": "\"dog by\" by 김작가 is licensed under CC BY 4.0.", "tags": []},
                                {"id": "ov4", "title": "dog sa", "url": "https://img/d4.png", "license": "by-sa", "tags": []}]}
        if url.startswith(PP):
            return {"results": [{"ID": "pp1", "Title": "Dragon", "Licence": "CC-BY 4.0", "Creator": {"Username": "용장이", "PURL": "https://poly.pizza/u/x"},
                                 "Download": "https://static.poly.pizza/pp1.glb", "Tags": ["dragon"], "TriangleCount": 3000},
                                {"ID": "pp2", "Title": "Knight", "Licence": "CC0 1.0", "Creator": {"Username": "b"}, "Download": "https://static.poly.pizza/pp2.glb", "Tags": ["knight"]},
                                {"ID": "pp3", "Title": "Odd", "Licence": "", "Creator": {"Username": "c"}, "Download": "https://static.poly.pizza/pp3.glb", "Tags": []}]}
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
    must(len(r2) == 2 and r2[0]["종류"] == "그림" and r2[0]["갈래"] == "동물", "오픈버스: 비상업(by-nc)·동일조건(by-sa)은 창구가 보내도 다시 걸러 버림, CC0·CC BY 받음")
    rby = next((x for x in r2 if x["id"] == "ov3"), {})
    must(rby.get("표기필요") is True and "김작가" in rby.get("표기문", ""), "CC BY 는 표기 의무로 대장에 적힘(표기문 포함)")
    fetch("openverse", "dog", 4, root=root, get=get, group="동물", lic="cc0,pdm,by,by-sa")
    rj = [json.loads(x) for x in open(os.path.join(root, "거절기록.jsonl"), encoding="utf-8")]
    must(any(x["id"] == "ov4" and "SA" in x["사유"] for x in rj) and not os.path.exists(os.path.join(root, "openverse", "동물", "ov4")),
         "문지기: 동일조건(SA)은 받은 파일을 지우고 거절 사유를 기록")
    for nm, want in (("CC0 1.0", (True, False)), ("pdm", (True, False)), ("CC-BY 4.0", (True, True)), ("by", (True, True)), ("Attribution 4.0 International", (True, True)),
                     ("CC BY-NC 4.0", (False, None)), ("CC BY-ND 4.0", (False, None)), ("CC BY-SA 3.0", (False, None)), ("", (False, None)), ("Custom", (False, None)),
                     ("QAL 1.0", (True, False)),
                     ("공공누리 제1유형", (True, True)), ("KOGL Type 1", (True, True)), ("공공누리 1유형: 출처표시", (True, True)),
                     ("공공누리 제2유형", (False, None)), ("KOGL Type 3", (False, None)), ("공공누리 제4유형", (False, None)), ("공공누리", (False, None)),
                     ("SIL Open Font License 1.1", (True, False)), ("OFL-1.1", (True, False)), ("OFL", (True, False))):
        g = judge_license(nm)
        must(g[:2] == want, f"문지기 판정 「{nm or '빈칸'}」 → {g[2]}")
    # Poly Pizza: 열쇠 없으면 건너뜀, 있으면 CC0·CC BY 만
    old_kd = KEYDIR
    globals()["KEYDIR"] = os.path.join(root, "열쇠없음")
    must(fetch("polypizza", "dragon", 2, root=root, get=get) == [] and not any(c.startswith(PP) for c in calls), "폴리피자: 열쇠 파일이 없으면 창구를 부르지 않고 건너뜀")
    kd = os.path.join(root, "열쇠"); os.makedirs(kd, exist_ok=True); open(os.path.join(kd, "polypizza.txt"), "w").write("가짜열쇠")
    globals()["KEYDIR"] = kd
    r3 = fetch("polypizza", "dragon", 3, root=root, get=get)
    globals()["KEYDIR"] = old_kd
    must({x["id"] for x in r3} == {"pp1", "pp2"} and next(x for x in r3 if x["id"] == "pp1")["표기필요"] is True, "폴리피자: CC BY(표기 의무)·CC0 받고 조건 빈칸은 거절")
    must(not any("가짜열쇠" in str(x) for x in r3) and "가짜열쇠" not in open(os.path.join(root, LEDGER), encoding="utf-8").read(), "열쇠는 대장에 남지 않음")
    mark_used("polyhaven", "WoodenChair_01", "자산시험", "깊이·윤곽", root=root)
    c = open(os.path.join(root, CREDITS), encoding="utf-8").read()
    must("없음" in c, "출처표기 목록: CC0 만 썼으면 「없음」")
    L = load_ledger(root); L["자산"].append({"창고": "x", "id": "by1", "이름": "벤치", "지은이": "홍", "이용조건": "CC BY 4.0", "표기필요": True, "출처주소": "https://e/1"})
    save_ledger(L, root); mark_used("x", "by1", "s02", "밑그림 0.7", root=root)
    c = open(os.path.join(root, CREDITS), encoding="utf-8").read()
    must("벤치" in c and "CC BY 4.0" in c and "s02" in c, "출처표기 목록: 표기 의무 자산을 쓰면 자동으로 쌓임")
    record_use("openverse", "ov3", "1화", "c012", "배경 밑그림", root=root)
    record_use("polypizza", "pp1", "1화", "c030", "용 형태", root=root); record_use("polypizza", "pp1", "1화", "c031", "용 형태", root=root)
    record_use("polypizza", "pp2", "1화", "c030", "기사 형태", root=root); record_use("polypizza", "pp1", "2화", "c101", "용 형태", root=root)
    cr = credits_for("1화", root=root)
    must(len(cr) == 2 and {x["id"] for x in cr} == {"ov3", "pp1"} and next(x for x in cr if x["id"] == "pp1")["컷"] == ["c030", "c031"],
         "화별 크레딧: 1화에 쓴 표기 의무 자산만(CC0 기사는 빠짐), 컷 목록 포함")
    t = open(os.path.join(root, "크레딧", "1화_출처표기.txt"), encoding="utf-8").read()
    must("용장이" in t and "CC-BY 4.0" in t and "poly.pizza/m/pp1" in t, "크레딧 문구: 자산 이름·제작자·조건·주소")
    must(len(credits_for("3화", root=root)) == 0, "쓰지 않은 화는 빈 목록")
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
    if a[0] == "쓰임" and len(a) >= 5:
        r = record_use(a[1], a[2], a[3], a[4], a[5] if len(a) > 5 else "장면")
        print("기록함" if r else "대장에 없는 자산", flush=True); sys.exit(0 if r else 1)
    if a[0] == "크레딧" and len(a) >= 2:
        rows = credits_for(a[1])
        print(f"{a[1]} 출처 표기 {len(rows)}건 → {os.path.join(ROOT, '크레딧')}", flush=True)
        for x in rows: print(" ", x["문구"], "· 컷", ",".join(x["컷"]), flush=True)
        sys.exit(0)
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
