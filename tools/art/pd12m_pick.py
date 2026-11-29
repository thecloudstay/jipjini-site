# -*- coding: utf-8 -*-
r"""자유 이용 공개 자료 묶음(1,240만 장, 저작권 만료·자유 이용만) 중 미술팀에 필요한 것만 골라 받기 (2026-11-29 대표 「1240만 장 시작해, 우리 식 필요한 것 잘 골라서, 토큰 낭비 없게」).

전부 대표 컴퓨터에서 돈다(토큰 0).
 1) 훑기: 설명 목록 125조각(조각당 약 19MB)을 회차마다 몇 조각씩 받아, 설명 글로 갈래를 정해 후보.csv 에 적고 조각 파일은 지운다.
 2) 받기: 후보.csv 에서 갈래를 돌아가며 골고루 받아 목록.csv 에 넣는다(수집처 pd12m).
사람·동물 사진은 갈래에 「사진」을 붙여 그림체 학습에서 빼고, 자세·구도 뼈대 뽑기에만 쓴다.
art_collect.py 가 회차마다 불러 쓴다. 따로 돌릴 때: python pd12m_pick.py [받을 장수=120]
"""
import csv, json, os, re, subprocess, sys, time, urllib.request

ROOT = r"D:\art_train\data"
WORK = os.path.join(ROOT, "pd12m_훑기")
CAND = os.path.join(WORK, "후보.csv")
STATE = os.path.join(WORK, "진행.json")
BASE = "https://huggingface.co/datasets/Spawning/PD12M/resolve/main/metadata/pd12m.{:03d}.parquet"
SHARDS = 125
SCAN_PER_RUN = 8
MINSIDE = 512
UA = {"User-Agent": "jipjini-art-research/2.0 (style training, license-filtered)"}

ART = r"\b(drawing|sketch|illustration|cartoon|caricature|comic|manga|woodblock|woodcut|ukiyo|ink (?:painting|drawing)|engraving|etching|lithograph|print of|watercolor|line art|doodle)\b"
PEOPLE = r"\b(man|woman|men|women|person|people|boy|girl|child|children|kid|crowd|dancer|athlete|worker|family|couple)\b"
MOTION = r"\b(running|jumping|dancing|walking|leaping|falling|throwing|kicking|climbing|swimming|riding|fighting|carrying|lifting|pushing|pulling|stretching)\b"
GESTURE = r"\b(pointing|waving|raising (?:his|her|their) (?:hand|arm)s?|arms (?:raised|crossed|outstretched)|hands on|clapping|bowing|kneeling|sitting|crouching|hugging|shrugging|gesturing)\b"
FACE = r"\b(smiling|laughing|crying|surprised|shocked|angry|shouting|screaming|frowning|grinning|worried|scared|expression)\b"
SCENE = r"\b(interior|living room|kitchen|bedroom|bathroom|room with|hallway|staircase|street|alley|market|village|town|city view|house|apartment|shop front|cafe|classroom|office|landscape|harbor|garden|park)\b"
PROP = r"\b(sword|katana|sabre|saber|spear|halberd|lance|bow and arrow|longbow|crossbow|shield|armor|armour|helmet|chainmail|samurai|knight|warrior|soldier|dagger|axe|mace|musket|pistol|rifle|cannon|banner|castle|fortress)\b"
BAD = r"\b(nude|naked|topless|x-ray|xray|coin|medal|insect|beetle|moth|butterfly specimen|specimen|microscop|fossil|skull|skeleton|bone|map of|manuscript|handwritten|letter written|document|text page|stamp|banknote|herbarium|dead|corpse|blood|gore)\b"
R = {k: re.compile(v, re.I) for k, v in dict(ART=ART, PROP=PROP, PEOPLE=PEOPLE, MOTION=MOTION, GESTURE=GESTURE, FACE=FACE, SCENE=SCENE, BAD=BAD).items()}
CAP = {"그림체": 60000, "몸짓": 30000, "움직임": 30000, "표정": 15000, "배경": 40000, "구도": 20000, "소품": 30000}

def _pq():
    try:
        import pyarrow.parquet as pq; return pq
    except Exception:
        pass
    try:   # 없으면 조용히 설치(창 없이)
        subprocess.run([sys.executable, "-m", "pip", "install", "--user", "-q", "pyarrow"], check=False,
                       creationflags=0x08000000 if os.name == "nt" else 0, timeout=900)
        import pyarrow.parquet as pq; return pq
    except Exception as e:
        print("pyarrow 준비 실패", e); return None

def classify(cap):
    """설명 글 → 갈래 목록. 그림이면 그림체(+α), 사진이면 사진 표시를 붙여 뼈대 전용으로."""
    c = cap or ""
    if R["BAD"].search(c): return []
    art = bool(R["ART"].search(c)); ppl = bool(R["PEOPLE"].search(c))
    g = []
    if art: g.append("그림체")
    if ppl and R["MOTION"].search(c): g.append("움직임")
    if ppl and R["GESTURE"].search(c): g.append("몸짓")
    if ppl and R["FACE"].search(c): g.append("표정")
    if R["SCENE"].search(c): g.append("배경")
    if R["PROP"].search(c): g.append("소품")   # 판타지·전투물용 무기·갑옷·성 (2026-11-29 대표 「무기는 필요할 것 같은데」)
    if art and ppl and len(g) >= 2: g.append("구도")
    if not g: return []
    if not art: g.append("사진")
    return g

def load_state():
    """판 2: 조각마다 갈래 몫(상한÷125)만 고르고 조각 안에서는 고루 섞어 고른다. 판 1 진행(앞 조각에서 상한을 다 채움)은 처음부터 다시."""
    try: s = json.load(open(STATE, encoding="utf-8"))
    except Exception: s = {}
    if s.get("판") != 2:
        s = {"판": 2, "done": [], "count": {}, "fetched": 0, "pos": {}}
        try: os.replace(CAND, CAND + ".판1")
        except Exception: pass
    return s

def save_state(s): json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)

def scan(n=SCAN_PER_RUN):
    os.makedirs(WORK, exist_ok=True)
    s = load_state(); left = [i for i in range(SHARDS) if i not in s["done"]]
    if not left: return 0
    pq = _pq()
    if pq is None: return 0
    new = not os.path.exists(CAND)
    f = open(CAND, "a", newline="", encoding="utf-8-sig"); w = csv.writer(f)
    if new: w.writerow(["id", "url", "caption", "width", "height", "license", "source", "갈래"])
    added = 0
    for i in left[:n]:
        path = os.path.join(WORK, f"pd12m.{i:03d}.parquet")
        try:
            req = urllib.request.Request(BASE.format(i), headers=UA)
            with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as o:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    o.write(b)
            t = pq.read_table(path, columns=["id", "url", "caption", "width", "height", "license", "source"]).to_pylist()
        except Exception as e:
            print("조각 실패", i, e); continue
        import hashlib
        t.sort(key=lambda r: hashlib.md5(str(r.get("id")).encode()).hexdigest())   # 조각 안에서 고루 섞기
        share = {}
        for r in t:
            if min(r.get("width") or 0, r.get("height") or 0) < MINSIDE: continue
            lic = (r.get("license") or "").lower()
            if not ("publicdomain" in lic or "/zero/" in lic or "cc0" in lic or "public domain" in lic): continue
            g = classify(r.get("caption"))
            if not g: continue
            main = [x for x in g if x != "사진"]
            if all(share.get(x, 0) >= CAP.get(x, 10**9) // SHARDS + 1 for x in main): continue   # 이 조각의 몫을 넘으면 건너뜀
            for x in main: s["count"][x] = s["count"].get(x, 0) + 1; share[x] = share.get(x, 0) + 1
            w.writerow([r["id"], r["url"], (r.get("caption") or "")[:300], r.get("width"), r.get("height"), r.get("license"), r.get("source"), "|".join(g)])
            added += 1
        f.flush(); s["done"].append(i); save_state(s)
        try: os.remove(path)
        except Exception: pass
        print(f"조각 {i:03d} 훑음 · 후보 누적 {s['count']}")
    f.close()
    return added

def fetch(st, limit):
    """후보에서 갈래를 돌아가며 골고루 받는다. st 는 art_collect.Store."""
    if not os.path.exists(CAND): return
    s = load_state(); pos = s.setdefault("pos", {})
    with open(CAND, encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
    by = {}
    for i, r in enumerate(rows):
        by.setdefault(r["갈래"].split("|")[0], []).append(i)
    order = sorted(by)
    while st.n < limit and order:
        for g in list(order):
            if st.n >= limit: break
            p = pos.get(g, 0)
            if p >= len(by[g]): order.remove(g); continue
            r = rows[by[g][p]]; pos[g] = p + 1
            key = "pd12m:" + r["id"]
            if st.has(key): continue
            lic = "CC0" if "/zero/" in r["license"].lower() or "cc0" in r["license"].lower() else "public domain"
            st.save("pd12m", key, r["url"], r["caption"][:200], r.get("source", ""), "", lic, r["url"], r["갈래"])
    save_state(s)

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import art_collect as ac
    scan()
    st = ac.Store(); fetch(st, int(sys.argv[1]) if len(sys.argv) > 1 else 120); st.close(); ac.summary(st)
