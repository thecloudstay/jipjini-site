# -*- coding: utf-8 -*-
r"""미술팀 재료 모으기 판 2 (2026-11-29 대표 「방대한 자료일수록 퀄리티가 올라가니 많이 조사해서 체계적으로」).

공정: ① 수집 → ② 이용 조건 판별 → ③ 중복 제거(파일 지문 + 닮은 그림 지문) → ④ 품질 거르기 → ⑤ 안전 거르기(금지 낱말)
      → ⑦ 갈래 1차 배정(검색어 기준) → 목록 기록. ⑥ 꼬리표·⑧ 뼈대·⑨ 균형·⑩ 판 묶기는 그래픽카드 단계(art_sort.py)에서.
원본은 수집처 폴더 한 곳에만 두고, 갈래는 목록의 「갈래」 칸(여러 개, | 로 구분)으로 나눈다.
이용 조건: 저작권 만료 · 자유 이용(CC0) · 출처 표시(CC BY, CC BY-SA)만. 비상업·변경 금지는 버린다.
작가 사망 연도 기준(한국 1963년 전 사망, 일본 1967년 전 사망, 미국 1929년 전 발행)을 모두 넘는 옛 작가만 검색어로 쓴다.

  python art_collect.py [회차당 장수=200]
"""
import csv, hashlib, io, json, os, re, sys, time, urllib.parse, urllib.request

ROOT = r"D:\art_train\data"
IDX = os.path.join(ROOT, "목록.csv")
PROG = os.path.join(ROOT, "진행.json")      # 검색어별로 어디까지 넘겼는지(다음 회차는 그다음 쪽부터)
LOCK = os.path.join(ROOT, "수집중.txt")
UA = {"User-Agent": "jipjini-art-research/2.0 (style training, license-filtered)", "AIC-User-Agent": "jipjini-art-research"}
MINW = 512
COLS = ["키", "수집처", "파일", "제목", "작가", "연도", "이용조건", "출처", "지문", "닮음지문", "가로", "세로", "갈래", "상태", "제외사유", "판", "받은때"]
G = ("그림체", "구도", "장면", "배경", "움직임", "표정", "몸짓", "소품")

# 위키미디어 공용: (검색어, 제목·작가에 꼭 있어야 할 낱말, 갈래)
COMMONS = [
    ("Kitazawa Rakuten", ["rakuten", "楽天"], "그림체|장면"), ("Okamoto Ippei", ["ippei", "一平"], "그림체|장면"),
    ("Tokyo Puck", ["puck"], "그림체|구도"), ("Japan Punch", ["japan punch", "wirgman"], "장면"),
    ("Ponchi-e", ["ponchi"], "장면"), ("Hokusai Manga", ["hokusai", "北斎"], "몸짓|표정|장면"),
    ("Kawanabe Kyosai", ["kyosai", "kyōsai", "暁斎"], "장면|몸짓"), ("Choju-jinbutsu-giga", ["choju", "chōjū", "鳥獣"], "장면|움직임"),
    ("Toba-e", ["toba-e", "toba e ", "tobae", "鳥羽絵"], "장면|몸짓"), ("Utagawa Kuniyoshi cats", ["kuniyoshi", "国芳"], "장면"),
    ("Rijksmuseum Japanese cartoon", ["rp-p-"], "그림체"),
    # 옛 신문 만화(1929년 전, 칸 구도·개그 연출)
    ("Little Nemo in Slumberland", ["nemo", "mccay"], "구도|배경"), ("Yellow Kid Outcault", ["yellow kid", "outcault"], "구도|장면"),
    ("Buster Brown comic", ["buster brown", "outcault"], "구도|장면"), ("Katzenjammer Kids", ["katzenjammer"], "구도|장면"),
    ("Happy Hooligan Opper", ["hooligan", "opper"], "장면|표정"), ("Krazy Kat Herriman", ["krazy", "herriman"], "구도"),
    ("Max und Moritz Busch", ["busch", "max und moritz"], "장면|움직임"), ("Rodolphe Töpffer", ["töpffer", "topffer"], "표정|장면"),
    # 움직임·표정
    ("Muybridge Animal Locomotion", ["muybridge"], "움직임|몸짓"), ("Muybridge human figure in motion", ["muybridge"], "움직임|몸짓"),
    ("Charles Le Brun expressions passions", ["le brun", "lebrun"], "표정"), ("Duchenne de Boulogne expression", ["duchenne"], "표정"),
    # 배경·풍경
    ("Kuniyoshi warrior", ["kuniyoshi", "国芳"], "소품|몸짓|움직임"), ("Yoshitoshi warrior", ["yoshitoshi", "芳年"], "소품|몸짓|움직임"),
    ("Hiroshige landscape", ["hiroshige", "広重"], "배경|구도"), ("Hokusai Thirty-six Views", ["hokusai", "北斎"], "배경|구도"),
]
OPENVERSE = [("japanese cartoon", "그림체"), ("cartoon character expression", "표정"), ("figure drawing pose", "몸짓"),
             ("gesture drawing", "몸짓"), ("comic panel", "구도"), ("cartoon background interior", "배경"), ("people running jumping", "움직임")]
AIC = [("Hokusai manga", "몸짓|표정"), ("Kawanabe Kyosai", "장면"), ("Kuniyoshi", "장면"), ("Japanese caricature", "그림체|표정"),
       ("Japanese illustrated book", "그림체"), ("Hiroshige", "배경|구도")]
MET = [("Hokusai sketchbook", "몸짓|표정"), ("caricature", "표정|장면"), ("figure studies", "몸짓"), ("Hiroshige", "배경|구도"),
       ("Japanese illustrated book", "그림체"), ("Daumier", "표정|장면"), ("arms and armor", "소품"), ("Japanese sword", "소품"), ("samurai armor", "소품|몸짓")]
CMA = [("Hokusai", "몸짓|표정"), ("caricature", "표정|장면"), ("figure study", "몸짓"), ("Hiroshige", "배경|구도"), ("Daumier", "표정|장면"), ("armor", "소품"), ("sword", "소품")]

BAN = re.compile(r"cosplay|photo(graph)?\b|bookshop|book ?store|\bshop\b|statue|museum building|exhibition|\bdscn|\bimg_|panch|ticket|"
                 r"shunga|春画|erotic|nude|naked|danau|lake toba|poster for sale", re.I)
OK_LIC = re.compile(r"^(public domain|pd|cc0|cc[- ]?by(?:[- ]?sa)?)([- ][\d.]+)?\b", re.I)
BAD_LIC = re.compile(r"\bnc\b|\bnd\b|non.?commercial|no.?deriv", re.I)
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
try:
    from PIL import Image
except Exception:
    Image = None

def get(url, js=False):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
    return json.loads(b) if js else b

def lic_ok(s):
    s = (s or "").strip()
    return bool(s) and bool(OK_LIC.search(s)) and not BAD_LIC.search(s)

def strip(s): return re.sub(r"<[^>]+>", "", s or "").strip()[:200]

def dhash(data):
    """닮은 그림 지문(64비트). 해상도만 다르거나 살짝 잘린 같은 그림을 잡는다."""
    if Image is None: return "", 0, 0
    try:
        im = Image.open(io.BytesIO(data)); w, h = im.size
        g = im.convert("L").resize((9, 8))
        px = list(g.getdata())
        bits = "".join("1" if px[r * 9 + c] > px[r * 9 + c + 1] else "0" for r in range(8) for c in range(8))
        return "%016x" % int(bits, 2), w, h
    except Exception:
        return "", 0, 0

def near(a, hs, lim=6):
    if not a: return False
    x = int(a, 16)
    return any(bin(x ^ int(b, 16)).count("1") <= lim for b in hs)

def migrate():
    """판 1 목록(10칸)을 판 2 목록(17칸)으로 옮긴다. 판 1 그림은 갈래 「그림체」, 상태 「사용」."""
    if not os.path.exists(IDX): return
    with open(IDX, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f); rows = list(rd); head = rd.fieldnames or []
    if "갈래" in head: return
    for r in rows:
        r.setdefault("갈래", "그림체"); r.setdefault("상태", "사용")
    with open(IDX, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore", restval=""); w.writeheader(); w.writerows(rows)
    print(f"목록을 판 2 형식으로 옮김: {len(rows)}줄")

class Store:
    def __init__(self):
        os.makedirs(ROOT, exist_ok=True)
        self.keys, self.hashes, self.dh = set(), set(), []
        if os.path.exists(IDX):
            with open(IDX, encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    self.keys.add(r["키"]); self.hashes.add(r["지문"])
                    if r.get("닮음지문") and r.get("상태") == "사용": self.dh.append(r["닮음지문"])
        new = not os.path.exists(IDX)
        self.f = open(IDX, "a", newline="", encoding="utf-8-sig"); self.w = csv.writer(self.f)
        if new: self.w.writerow(COLS)
        self.n, self.drop = 0, {}
        self.prog = json.load(open(PROG, encoding="utf-8")) if os.path.exists(PROG) else {}
    def has(self, key): return key in self.keys
    def out(self, why): self.drop[why] = self.drop.get(why, 0) + 1
    def row(self, *v): self.w.writerow(v); self.f.flush()
    def save(self, src, key, url, title, artist, date, lic, page, gal, ban=None):
        hay = f"{title} {artist}"
        rx = BAN if ban is None else ban   # 자료 묶음(pd12m)은 설명 글에 「사진」이 들어가므로 따로 거른 뒤 ban=False
        if rx and rx.search(hay): self.keys.add(key); self.out("금지 낱말"); return False
        try: data = get(url)
        except Exception as e: print("  받기 실패", key, e); return False
        h = hashlib.sha1(data).hexdigest()
        if h in self.hashes: self.keys.add(key); self.out("같은 파일"); return False
        d, w, ht = dhash(data)
        when = time.strftime("%Y-%m-%d %H:%M")
        if Image is not None and (w == 0 or min(w, ht) < MINW):
            self.keys.add(key); self.out("작거나 열리지 않음")
            self.row(key, src, "", strip(title), strip(artist), strip(date), lic, page, h, d, w, ht, gal, "제외", "작음", "", when); return False
        if near(d, self.dh):
            self.keys.add(key); self.hashes.add(h); self.out("닮은 그림")
            self.row(key, src, "", strip(title), strip(artist), strip(date), lic, page, h, d, w, ht, gal, "제외", "닮은 그림 있음", "", when); return False
        folder = os.path.join(ROOT, src); os.makedirs(folder, exist_ok=True)
        fn = f"{src}_{hashlib.md5(key.encode()).hexdigest()[:12]}.jpg"
        if Image is not None and max(w, ht) > 1600:   # 원본이 큰 것은 긴 변 1600으로 줄여 저장(디스크 절약)
            try:
                im = Image.open(io.BytesIO(data)).convert("RGB"); im.thumbnail((1600, 1600))
                b = io.BytesIO(); im.save(b, "JPEG", quality=90); data = b.getvalue()
            except Exception: pass
        open(os.path.join(folder, fn), "wb").write(data)
        self.row(key, src, fn, strip(title), strip(artist), strip(date), lic, page, h, d, w, ht, gal, "사용", "", "", when)
        self.keys.add(key); self.hashes.add(h)
        if d: self.dh.append(d)
        self.n += 1
        print(f"  {self.n}. [{src}·{gal}] {strip(title)[:50]} · {lic}")
        time.sleep(1)
        return True
    def page(self, k, step):
        v = self.prog.get(k, 0); self.prog[k] = v + step; return v
    def close(self):
        self.f.close(); json.dump(self.prog, open(PROG, "w", encoding="utf-8"), ensure_ascii=False)

def commons(st, limit):
    for q, need, gal in COMMONS:
        if st.n >= limit: return
        off = st.page("commons:" + q, 50)
        p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap", "gsrnamespace": 6,
             "gsrlimit": 50, "gsroffset": off, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1280}
        try: js = get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p), js=True)
        except Exception as e: print("공용 검색 실패", q, e); continue
        pages = (js.get("query", {}).get("pages", {}) or {}).values()
        if not pages: st.prog["commons:" + q] = 0   # 끝까지 넘겼으면 처음부터 다시(새로 올라온 것 확인)
        for pg in pages:
            if st.n >= limit: return
            key = "commons:" + str(pg.get("pageid"))
            if st.has(key): continue
            ii = (pg.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
            lic = (m.get("LicenseShortName", {}) or {}).get("value", "")
            if not lic_ok(lic): st.out("이용 조건"); continue
            if ii.get("width", 0) < MINW: st.out("작음"); continue
            hay = (pg.get("title", "") + " " + strip((m.get("Artist") or {}).get("value"))).lower()
            if not any(k in hay for k in need): st.out("검색 잡음"); continue
            st.save("commons", key, ii.get("thumburl") or ii.get("url"), pg.get("title"), (m.get("Artist") or {}).get("value"),
                    (m.get("DateTimeOriginal") or {}).get("value"), strip(lic), ii.get("descriptionurl", ""), gal)

def openverse(st, limit):
    for q, gal in OPENVERSE:
        if st.n >= limit: return
        pg = st.page("openverse:" + q, 1) % 20 + 1
        p = {"q": q, "license_type": "commercial,modification", "page_size": 20, "page": pg}
        try: js = get("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode(p), js=True)
        except Exception as e: print("오픈버스 검색 실패", q, e); continue
        for a in js.get("results", []):
            if st.n >= limit: return
            key = "openverse:" + a.get("id", "")
            if st.has(key): continue
            if a.get("source") == "wikimedia": continue   # 위키미디어 원본은 공용 수집기가 받음(원본 크기 요청은 429로 막힘)
            if a.get("license") not in ("by", "by-sa", "cc0", "pdm"): st.out("이용 조건"); continue
            if (a.get("width") or 0) < MINW: st.out("작음"); continue
            lic = f"{a.get('license', '')} {a.get('license_version', '') or ''}".strip()
            st.save("openverse", key, a.get("url"), a.get("title"), a.get("creator"), "", lic, a.get("foreign_landing_url", ""), gal)

def aic(st, limit):
    for q, gal in AIC:
        if st.n >= limit: return
        pg = st.page("aic:" + q, 1) % 10 + 1
        p = {"q": q, "query[term][is_public_domain]": "true", "limit": 50, "page": pg,
             "fields": "id,title,image_id,artist_title,date_display,is_public_domain"}
        try: js = get("https://api.artic.edu/api/v1/artworks/search?" + urllib.parse.urlencode(p), js=True)
        except Exception as e: print("시카고 검색 실패", q, e); continue
        iiif = js.get("config", {}).get("iiif_url", "https://www.artic.edu/iiif/2")
        for a in js.get("data", []):
            if st.n >= limit: return
            key = "aic:" + str(a.get("id"))
            if st.has(key) or not a.get("is_public_domain") or not a.get("image_id"): continue
            st.save("aic", key, f"{iiif}/{a['image_id']}/full/843,/0/default.jpg", a.get("title"), a.get("artist_title"),
                    a.get("date_display"), "public domain (CC0)", f"https://www.artic.edu/artworks/{a['id']}", gal)

def met(st, limit):
    """메트로폴리탄 미술관 공개 소장품(인증 키 없음). 저작권 만료 표시된 것만."""
    for q, gal in MET:
        if st.n >= limit: return
        try: ids = get("https://collectionapi.metmuseum.org/public/collection/v1/search?" +
                       urllib.parse.urlencode({"hasImages": "true", "q": q}), js=True).get("objectIDs") or []
        except Exception as e: print("메트로폴리탄 검색 실패", q, e); continue
        off = st.page("met:" + q, 40)
        if off >= len(ids): st.prog["met:" + q] = 0; continue
        for oid in ids[off:off + 40]:
            if st.n >= limit: return
            key = f"met:{oid}"
            if st.has(key): continue
            try: o = get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}", js=True)
            except Exception: continue
            time.sleep(0.3)
            if not o.get("isPublicDomain") or not o.get("primaryImage"): st.out("이용 조건"); continue
            st.save("met", key, o.get("primaryImageSmall") or o["primaryImage"], o.get("title"), o.get("artistDisplayName"),
                    o.get("objectDate"), "public domain (CC0)", o.get("objectURL", ""), gal)

def cma(st, limit):
    """클리블랜드 미술관 공개 소장품(인증 키 없음). 자유 이용 표시된 것만."""
    for q, gal in CMA:
        if st.n >= limit: return
        off = st.page("cma:" + q, 50)
        p = {"q": q, "cc0": "1", "has_image": "1", "limit": 50, "skip": off}
        try: js = get("https://openaccess-api.clevelandart.org/api/artworks/?" + urllib.parse.urlencode(p), js=True)
        except Exception as e: print("클리블랜드 검색 실패", q, e); continue
        data = js.get("data", [])
        if not data: st.prog["cma:" + q] = 0
        for a in data:
            if st.n >= limit: return
            key = f"cma:{a.get('id')}"
            web = ((a.get("images") or {}).get("web") or {})
            if st.has(key) or not web.get("url"): continue
            if str(a.get("share_license_status", "")).upper() != "CC0": st.out("이용 조건"); continue
            who = ((a.get("creators") or [{}])[0] or {}).get("description", "")
            st.save("cma", key, web["url"], a.get("title"), who, a.get("creation_date"), "CC0", a.get("url", ""), gal)

def clean():
    """잡음 줄·겹친 줄 정리(판 1부터 이어 옴). 위키미디어 줄은 필수 낱말이 없거나 금지 낱말이 있으면 제외로 돌리고 파일을 지운다."""
    if not os.path.exists(IDX): return
    with open(IDX, encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
    needs = [k for _, ks, _ in COMMONS for k in ks]
    keep, seen, n = [], set(), 0
    for r in rows:
        if r["키"] in seen: n += 1; continue
        seen.add(r["키"])
        hay = (r["제목"] + " " + r["작가"]).lower()
        if r.get("상태") == "사용" and r["수집처"] != "pd12m" and (BAN.search(hay) or (r["수집처"] == "commons" and not any(k in hay for k in needs))):
            try: os.remove(os.path.join(ROOT, r["수집처"], r["파일"]))
            except Exception: pass
            r["상태"], r["제외사유"] = "제외", "검색 잡음·금지 낱말"; n += 1
        keep.append(r)
    if n:
        with open(IDX, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore", restval=""); w.writeheader(); w.writerows(keep)
        print(f"정리: {n}줄 (겹침 지움·잡음 제외)")

def summary(st):
    cnt, gal, lic = {}, {}, {}
    with open(IDX, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("상태") != "사용": continue
            cnt[r["수집처"]] = cnt.get(r["수집처"], 0) + 1
            l = r["이용조건"].lower(); l = "자유이용" if "cc0" in l or "public" in l or l.startswith("pd") else ("출처표시" if "by" in l else "기타")
            lic[l] = lic.get(l, 0) + 1
            for g in (r.get("갈래") or "그림체").split("|"): gal[g] = gal.get(g, 0) + 1
    t = time.strftime("%Y-%m-%d %H:%M")
    s = (f"{t} 이번 {st.n}장 · 사용 {sum(cnt.values())}장\n수집처 {cnt}\n갈래 {gal}\n이용조건 {lic}\n이번 회차 거른 것 {st.drop}\n")
    open(os.path.join(ROOT, "요약.txt"), "w", encoding="utf-8").write(s)
    print(s)

if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    os.makedirs(ROOT, exist_ok=True)
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 60 * 60:
        print("다른 회차가 모으는 중이라 건너뜁니다."); sys.exit(0)
    open(LOCK, "w").write(str(os.getpid()))
    try:
        for fn in (migrate, clean):
            try: fn()
            except Exception as e: print("준비 실패", fn.__name__, e)
        st = Store()
        share = max(10, limit // 6)            # 한 수집처가 한 회차를 다 먹지 않게 나눠 받는다(⑨ 균형의 1차)
        for fn in (commons, met, cma, aic, openverse):
            try:
                goal = st.n + share; fn(st, min(goal, limit))
            except Exception as e: print("수집처 오류", fn.__name__, e)
        try:   # 자유 이용 공개 자료 묶음: 설명 목록을 몇 조각씩 훑고, 후보에서 골고루 받기
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import pd12m_pick
            pd12m_pick.scan(); pd12m_pick.fetch(st, min(st.n + share * 2, limit + share))
        except Exception as e: print("자료 묶음 오류", e)
        try:   # 웰컴(키 없음) · 스미스소니언·유로피아나(대표가 D:\art_train\키 에 키를 넣었을 때만)
            import keyed_sources
            for kf in keyed_sources.ALL:
                kf(st, min(st.n + share, limit + share), get)
        except Exception as e: print("소장품 창구 오류", type(e).__name__)
        for fn in (commons, met, cma, aic, openverse):   # 남은 몫 채우기
            if st.n >= limit: break
            try: fn(st, limit)
            except Exception as e: print("수집처 오류", fn.__name__, e)
        st.close(); summary(st)
    finally:
        try: os.remove(LOCK)
        except Exception: pass
