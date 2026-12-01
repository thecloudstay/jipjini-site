# -*- coding: utf-8 -*-
r"""가구 묶음 받기 — 권리 확인을 통과한 무료 입체 가구 묶음 4개만 받아 D:\art_train\자산\<묶음id>\ 에 두고 자산대장.md 에 적는다
(2026-12-01 대표 「모두 적용」, 총감독 지시).

대상(이 밖은 받지 않음 — 폴리헤이븐·앰비언트씨지는 이번에 제외, 필요한 자산이 정해지면 개별로)
  kaykit_furniture_bits            KayKit Furniture Bits 무료판. 지은이 공식 깃허브 저장소의 묶음(zip)을 받음 → itch 쪽의 가격 창을 거치지 않음.
                                   유료 추가분(EXTRA·SOURCE)은 저장소에 없음. 조건 CC0 1.0(저장소 LICENSE.txt·README 「Licensed under CC0 1.0 Universal」)
  kenney_furniture_kit             Kenney Furniture Kit. 공식 쪽에서 zip 주소를 찾음(robots.txt 가 막거나 쪽 글자에 CC0 가 안 보이면 받지 않고 손으로)
  quaternius_ultimatehomeinterior  Quaternius Ultimate House Interior Pack 무료판(Standard) — 내려받기 단추(구글 드라이브)라 손으로
  quaternius_ultimatefurniture     Quaternius Ultimate Furniture Pack 무료판(Standard) — 손으로
  손으로: 총감독·대표가 브라우저로 받은 zip 을 D:\art_train\자산\_손으로받기\<묶음id>\ 에 그대로 두면 다음 실행 때 풂.
  로그인·결제·동의 창을 이 프로그램이 대신 누르는 일은 없음(받은 것이 zip 이 아니면 지우고 「손으로」로 돌림).

받은 즉시
  D:\art_train\자산\<묶음id>\                 풀린 원본(모형·그림·설명 글만 — 실행 파일·스크립트는 풀지 않음, asset_packs.safe_extract)
  D:\art_train\자산\<묶음id>\_허가\           묶음 안 라이선스 파일 사본 + 조건.txt(조건 원문·주소·확인 날짜·판정·재배포 금지)
  D:\art_train\자산\<묶음id>\_파일목록.txt    상대 경로·바이트
  D:\art_train\자산\<묶음id>\_모형목록.json   모형 이름마다 형식별 파일과 「쓸파일」(glb > gltf > obj, 블렌더 4.2 가져오기용 — fbx 뿐이면 변환)
  D:\art_train\자산\자산대장.md               묶음마다 한 줄(받은 날짜·주소·조건·판정·파일 수·모형 수·용량·파일 목록 위치). 다시 받으면 그 줄을 바꿈
  D:\art_train\자산창고\자산창고_대장.json    같은 묶음을 「묶음」 한 줄로도 올림(폴더 = ..\자산\<묶음id>) → set_blender.py 가 고치지 않고도 찾음,
                                              asset_packs.py 는 「이미있음」으로 다시 받지 않음
  D:\art_train\자산\자산대응_결과.json·.md    art/세트/자산대응.json 의 우리 가구 이름 → 묶음별 실제 파일(찾음·없음)
  기록: D:\art_train\자산\가구자산기록.txt · 잠금: D:\art_train\자산\.가구자산.lock(동시에 두 번 돌지 않음)
  에셋 자체 재배포·저장소 올리기 금지 — 이 프로그램은 D:\ 밖으로 파일을 옮기지 않음.

  python furniture_assets.py 받기 [--묶음 id,id] [--다시]   (첫 묶음 점검: 받기 --묶음 kaykit_furniture_bits 먼저)
  python furniture_assets.py 변환            (fbx 만 있는 모형 → 블렌더 -b 로 glb, 창 없이)
  python furniture_assets.py 대응            (대응 결과만 다시)
  python furniture_assets.py 상태
  python furniture_assets.py 자체검사        (망 없이 가짜 묶음으로)
창 없이 뒤에서 도는 작업 줄(art_jobs 「실행」 → 도구\가구자산받기.py)이 부르는 것을 전제로 한다. 인증 키·비밀값은 다루지 않는다.
"""
import fnmatch, glob, json, os, re, shutil, subprocess, sys, time, urllib.parse, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asset_fetch as AF
import asset_packs as AP

ART = AF.ART
ROOT = os.path.join(ART, "자산")
STORE = AF.ROOT                                   # 자산창고(set_blender 가 읽는 대장 자리)
MAP = os.path.join(os.path.dirname(os.path.dirname(HERE)), "art", "세트", "자산대응.json")
INBOX, PART = "_손으로받기", "_받는중"
CHECKED = "2026-12-01"
NOWIN = AP.NOWIN
PREF = (".glb", ".gltf", ".obj", ".fbx")          # 쓸파일 고르는 순서(set_blender 는 glb·gltf·obj 만 가져옴)

PACKS = [
    {"id": "kaykit_furniture_bits", "창고": "KayKit", "이름": "KayKit Furniture Bits 1.0(무료판)", "갈래": "생활", "방식": "자동",
     "주소": "https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/archive/refs/heads/main.zip",
     "쪽주소": "https://kaylousberg.itch.io/furniture-bits", "저장소": "https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0",
     "이용조건": "CC0 1.0", "조건주소": "https://creativecommons.org/publicdomain/zero/1.0/",
     "조건원문": "Free for personal and commercial use, no attribution required. (CC0 Licensed) / Licensed under CC0 1.0 Universal, see LICENSE.txt",
     "손파일": "*urniture*.zip", "예상MB": 15, "비고": "저장소에는 무료판만 있음(EXTRA·SOURCE 유료분 없음). 깃허브 큰 파일 저장 포인터만 오면 손으로"},
    {"id": "kenney_furniture_kit", "창고": "Kenney", "이름": "Kenney Furniture Kit", "갈래": "생활", "방식": "쪽찾기",
     "쪽주소": "https://kenney.nl/assets/furniture-kit", "무늬": r"https?://(?:www\.)?kenney\.nl/media/[^\"'\s]+?\.zip",
     "조건확인무늬": r"CC0|Creative Commons Zero|public domain", "이용조건": "CC0 1.0", "조건주소": "https://creativecommons.org/publicdomain/zero/1.0/",
     "조건원문": "쪽 표기 「License: Creative Commons CC0」", "손파일": "kenney_furniture*.zip", "예상MB": 15, "비고": "쪽 표기 파일 140개"},
    {"id": "quaternius_ultimatehomeinterior", "창고": "Quaternius", "이름": "Quaternius Ultimate House Interior Pack(무료판)", "갈래": "생활", "방식": "손으로",
     "쪽주소": "https://quaternius.com/packs/ultimatehomeinterior.html", "이용조건": "CC0 1.0", "조건주소": "https://creativecommons.org/publicdomain/zero/1.0/",
     "조건원문": "쪽 표기 「License: CC0」 「free to use in personal and commercial projects」(총감독 판정 QAL 1.0 — 둘 다 통과)",
     "손파일": "*nterior*.zip", "예상MB": 25, "받는법": "쪽의 Download → 「Just give me the Download」 → 무료판(Standard) zip", "비고": "쪽 표기 모형 123개, FBX·OBJ·Blend"},
    {"id": "quaternius_ultimatefurniture", "창고": "Quaternius", "이름": "Quaternius Ultimate Furniture Pack(무료판)", "갈래": "생활", "방식": "손으로",
     "쪽주소": "https://quaternius.com/packs/ultimatefurniture.html", "이용조건": "CC0 1.0", "조건주소": "https://creativecommons.org/publicdomain/zero/1.0/",
     "조건원문": "쪽 표기 「License: CC0」 「free to use in personal and commercial projects」(총감독 판정 QAL 1.0 — 둘 다 통과)",
     "손파일": "*urniture*.zip", "예상MB": 10, "받는법": "쪽의 Download → 「Just give me the Download」 → 무료판(Standard) zip", "비고": "쪽 표기 모형 20개, FBX·OBJ·Blend"},
]
LIC_NAME = re.compile(r"^(licen[cs]e|copying)", re.I)

_LOG = [None]
def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    d = _LOG[0] or ROOT
    if os.name != "nt" and d == ROOT: return        # 대표 컴퓨터가 아니면 D:\ 경로에 쓰지 않음
    try:
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "가구자산기록.txt"), "a", encoding="utf-8") as f: f.write(s + "\n")
    except Exception: pass

class Lock(AP.RunLock):
    def __init__(self, root): super().__init__(root, 3 * 3600); self.p = os.path.join(root, ".가구자산.lock")

def mb(b): return round(b / 1024 ** 2, 1)

# ── 손으로 둔 zip ────────────────────────────────────────────────────────────────
def inbox(p, root):
    fs = sorted(glob.glob(os.path.join(root, INBOX, p["id"], "*.zip")))
    if not fs and p.get("손파일"):
        fs = sorted(f for f in glob.glob(os.path.join(root, INBOX, "*.zip")) if fnmatch.fnmatch(os.path.basename(f).lower(), p["손파일"].lower()))
    return fs

# ── 허가·목록·모형 ────────────────────────────────────────────────────────────────
def keep_license(p, dst, files):
    hd = os.path.join(dst, "_허가"); os.makedirs(hd, exist_ok=True); kept, kinds = [], set()
    for f in files:
        if LIC_NAME.match(os.path.basename(f)):
            tgt = os.path.join(hd, AF.safe_name(f.replace("\\", "__").replace("/", "__"), 160))
            shutil.copy2(os.path.join(dst, f), tgt); kept.append(os.path.basename(tgt))
            t = open(tgt, encoding="utf-8", errors="replace").read(20000)
            if re.search(r"CC0|Creative Commons Zero|public domain", t, re.I): kinds.add("CC0")
            if re.search(r"Quaternius Asset License|\bQAL\b", t, re.I): kinds.add("QAL")
    txt = [f"묶음: {p['이름']} ({p['id']})", f"지은이: {p['창고']}", f"이용 조건: {p['이용조건']}", f"조건 주소: {p['조건주소']}",
           f"조건 원문: {p.get('조건원문', '')}", f"공식 쪽: {p['쪽주소']}" + (f" · 저장소 {p['저장소']}" if p.get("저장소") else ""),
           f"조건 확인 날짜: {CHECKED}", "권리 판정: 통과(상업 사용·변형 가능, 출처 표기 의무 없음)",
           "지킬 것: 에셋 자체 재배포 금지 · 저장소(깃허브)에 올리지 않음 · 우리 작품 안에 넣어 쓰는 것만",
           f"묶음 안 라이선스 파일: {', '.join(kept) if kept else '없음(위 공식 쪽 표기로 판정)'}",
           f"묶음 안 라이선스 글에서 읽힌 조건: {', '.join(sorted(kinds)) or '읽힌 것 없음'}"]
    open(os.path.join(hd, "조건.txt"), "w", encoding="utf-8").write("\n".join(txt) + "\n")
    return kept, kinds

def model_index(dst, files):
    by = {}
    for f in files:
        b, e = os.path.splitext(f); e = e.lower()
        if e not in PREF: continue
        nm = os.path.basename(b); by.setdefault(nm.lower(), {"이름": nm, "파일": {}})["파일"].setdefault(e, f)
    out = []
    for k in sorted(by):
        r = by[k]; r["쓸파일"] = next((r["파일"][e] for e in PREF[:3] if e in r["파일"]), None); r["fbx만"] = r["쓸파일"] is None
        out.append(r)
    return out

def ledger_line(rec):
    return (f"| {rec['받은날']} | {rec['id']} | {rec['주소']} | {rec['이용조건']} | {rec['판정']} | {rec['파일수']} | {rec['모형수']} | "
            f"{rec['용량MB']}MB | {rec['id']}\\_파일목록.txt | {rec['허가파일']} |")

HEAD = ["# 자산대장 — D:\\art_train\\자산 (가구 묶음, furniture_assets.py 가 적음)", "",
        "에셋 자체 재배포·저장소 올리기 금지. 판정 근거는 각 묶음 _허가\\조건.txt.", "",
        "| 받은 날짜 | 묶음 | 내려받은 주소 | 이용 조건 | 판정 | 파일 수 | 모형 수 | 용량 | 파일 목록 | 묶음 안 라이선스 파일 |",
        "|---|---|---|---|---|---|---|---|---|---|"]

def write_ledger_md(root, rec):
    p = os.path.join(root, "자산대장.md")
    L = open(p, encoding="utf-8").read().splitlines() if os.path.exists(p) else list(HEAD)
    L = [x for x in L if f"| {rec['id']} |" not in x]   # 다시 받으면 그 묶음 줄을 바꿈
    L.append(ledger_line(rec))
    tmp = p + ".tmp"; open(tmp, "w", encoding="utf-8").write("\n".join(L) + "\n"); os.replace(tmp, p)

def store_record(p, rec, dst, models, store):
    """자산창고 대장에 「묶음」 한 줄 — set_blender.asset_index 가 그대로 읽게(폴더는 자산창고 기준 상대 경로)."""
    parts = [m["쓸파일"] for m in models if m["쓸파일"]] + [m["파일"][".fbx"] for m in models if m["fbx만"]]
    r = {"창고": p["창고"].lower(), "id": p["id"], "종류": "묶음", "이름": p["이름"], "갈래": "생활", "작품": ["공통"], "꼬리표": ["가구", "가전", "주방"],
         "이용조건": rec["이용조건"], "조건주소": p["조건주소"], "조건근거": p.get("조건원문", ""), "조건확인날짜": CHECKED, "조건판정": rec["판정"],
         "상업": True, "변형": True, "표기필요": False, "재배포": "금지(에셋 자체)", "지은이": p["창고"], "출처주소": p["쪽주소"],
         "내려받은주소": rec["주소"], "받은방법": rec["받은방법"], "폴더": os.path.relpath(dst, store), "크기바이트": rec["크기"], "파일수": rec["파일수"],
         "모형수": rec["모형수"], "부품": parts, "받은때": rec["받은때"], "학습금지조항": f"없음(조건 원문 기준, 확인 {CHECKED})"}
    def put(Lg):
        Lg["자산"] = [x for x in Lg["자산"] if not (x.get("창고") == r["창고"] and x.get("id") == r["id"])]; Lg["자산"].append(r)
    AP.ledger_edit(store, put)

# ── 한 묶음 ───────────────────────────────────────────────────────────────────────
def do_pack(p, root, store, lock, again=False, opener=AP._open, get_text=AP._get_text, min_free=AP.MIN_FREE):
    pid = p["id"]; dst = os.path.join(root, pid); done = os.path.join(dst, "_받음.json")
    if os.path.exists(done) and not again: return {"상태": "이미있음", **json.load(open(done, encoding="utf-8"))}
    okk, need, why = AF.judge_license(p["이용조건"])
    if not okk or need: return {"상태": "거절", "사유": why}
    ok, f = AP.enough_space(root, int(p.get("예상MB", 10) * 1024 ** 2 * 3), min_free)
    if not ok: return {"상태": "멈춤", "사유": f"D 드라이브 남은 공간 {f / 1024 ** 3:.1f}GB — 20GB 미만이면 멈춤"}
    src, via, url = None, p["방식"], p.get("주소")
    fs = inbox(p, root)
    if fs: src, via, url = fs[0], "손으로 받은 파일", url or p["쪽주소"]
    elif p["방식"] == "쪽찾기":
        try: url, w2 = AP.find_on_page(p, get_text)
        except Exception as e: url, w2 = None, f"쪽 읽기 실패({str(e)[:80]}) → 손으로"
        log("  쪽찾기:", w2)
        if not url: return {"상태": "손으로", "사유": w2}
    elif p["방식"] != "자동":
        return {"상태": "손으로", "사유": "내려받기 단추(구글 드라이브)를 눌러야 받는 곳 — 대신 누르지 않음"}
    if not src:
        src = os.path.join(root, PART, pid + "__" + AF.safe_name(urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(url).path)) or "pack.zip"))
        try: AP.download(url, src, lock, opener, root=root, min_free=min_free)
        except Exception as e:
            if "남은 공간" in str(e): return {"상태": "멈춤", "사유": str(e)}
            return {"상태": "손으로", "사유": f"자동 받기 실패({str(e)[:120]})"}
    auto = src.startswith(os.path.join(root, PART))
    if not zipfile.is_zipfile(src):
        if auto: os.remove(src)
        return {"상태": "손으로" if auto else "실패", "사유": "zip 이 아님(로그인·동의 쪽 등) — " + ("받은 것은 지움, 실행하지 않음" if auto else "손으로 둔 파일 확인 필요")}
    _, _, total = AP.plan_zip(src)
    ok, f = AP.enough_space(root, total, min_free)
    if not ok: return {"상태": "멈춤", "사유": f"풀면 남은 공간이 20GB 아래(남은 {f / 1024 ** 3:.1f}GB)"}
    if os.path.exists(dst): shutil.rmtree(dst)
    try: got, skip = AP.safe_extract(src, dst)
    except Exception as e:
        shutil.rmtree(dst, ignore_errors=True); return {"상태": "실패", "사유": str(e)[:200]}
    lfs = AP.lfs_pointers(dst, got)
    if lfs and len(lfs) >= max(1, len([g for g in got if g.lower().endswith(AP.MODEL_EXT)]) // 2):
        shutil.rmtree(dst, ignore_errors=True)
        if auto: os.remove(src)
        return {"상태": "손으로", "사유": "깃허브 큰 파일 저장(LFS) 포인터만 옴 — itch 쪽 무료 내려받기로 손으로 받아야 함"}
    for n, r in skip: log("  풀지 않음", r, n[:160])
    kept, kinds = keep_license(p, dst, got)
    lic = p["이용조건"]
    if "QAL" in kinds and "CC0" not in kinds:
        lic = "QAL 1.0"; log("  묶음 안 조건 글이 QAL — 대장에 QAL 로 적음(set_blender 는 CC0 묶음만 가져오므로 세트에는 안 쓰임, 총감독 확인 필요)")
    models = model_index(dst, got)
    size = sum(os.path.getsize(os.path.join(dst, g)) for g in got)
    with open(os.path.join(dst, "_파일목록.txt"), "w", encoding="utf-8") as fo:
        for g in sorted(got): fo.write(f"{g}\t{os.path.getsize(os.path.join(dst, g))}\n")
    json.dump(models, open(os.path.join(dst, "_모형목록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    rec = {"id": pid, "받은날": time.strftime("%Y-%m-%d"), "받은때": time.strftime("%Y-%m-%d %H:%M:%S"), "주소": url, "받은방법": via,
           "이용조건": lic, "판정": "통과(" + AF.judge_license(lic)[2] + ", 재배포 금지)", "파일수": len(got), "모형수": len(models),
           "fbx만": sum(1 for m in models if m["fbx만"]), "크기": size, "용량MB": mb(size), "허가파일": ", ".join(kept) or "없음(쪽 표기)",
           "뺀파일수": len(skip), "압축해시": AP.sha256(src)}
    json.dump(rec, open(done, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_ledger_md(root, rec)
    store_record(p, rec, dst, models, store)
    if auto: os.remove(src)
    else: open(os.path.join(os.path.dirname(src), "_풀림.txt"), "a", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M ") + os.path.basename(src) + "\n")
    log(f"  받음 {pid} · 파일 {len(got)} · 모형 {len(models)}(fbx만 {rec['fbx만']}) · {rec['용량MB']}MB · 뺀 것 {len(skip)}")
    return {"상태": "받음", **rec}

# ── 대응(우리 가구 이름 → 실제 파일) ────────────────────────────────────────────────
def _norm(s): return re.sub(r"[^a-z0-9]", "", str(s).lower())

def resolve(mapping, root):
    packs = [x for x in mapping.get("묶음순서", [p["id"] for p in PACKS])]
    idx = {}
    for pid in packs:
        mp = os.path.join(root, pid, "_모형목록.json")
        if os.path.exists(mp): idx[pid] = json.load(open(mp, encoding="utf-8"))
    rows = []
    for it in mapping["대응"]:
        bad = [_norm(w) for w in it.get("뺄말", [])]; found = {}
        for pid, models in idx.items():
            hit = None
            for toks in it["찾는말"]:
                toks = [_norm(t) for t in toks]
                c = [m for m in models if m["쓸파일"] and all(t in _norm(m["이름"]) for t in toks) and not any(b in _norm(m["이름"]) for b in bad)]
                if c: hit = sorted(c, key=lambda m: (len(m["이름"]), m["이름"]))[0]; break
            if hit: found[pid] = {"파일": hit["쓸파일"], "자산찾는말": os.path.basename(hit["쓸파일"]).lower()}
        first = next((pid for pid in packs if pid in found), None)
        rows.append({"우리이름": it["우리이름"], "세트종류": it.get("세트종류", []), "찾음": found,
                     "세트에_넣을것": ({"자산찾는말": [found[first]["자산찾는말"]], "자산묶음": [first]} if first else None),
                     "상태": "있음" if found else ("묶음 아직 안 받음" if not idx else "없음 — 형태 조각(set_shapes) 그대로")})
    return {"만든때": time.strftime("%Y-%m-%d %H:%M"), "받은묶음": sorted(idx), "대응": rows}

def write_resolve(root, map_path=None):
    map_path = map_path or MAP
    if not os.path.exists(map_path): log("대응 목록 없음", map_path); return None
    R = resolve(json.load(open(map_path, encoding="utf-8")), root)
    json.dump(R, open(os.path.join(root, "자산대응_결과.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    order = [p["id"] for p in PACKS]
    L = ["# 자산 대응 결과 — " + R["만든때"], "", "| 우리 이름 | " + " | ".join(order) + " |", "|---|" + "---|" * len(order)]
    for r in R["대응"]: L.append(f"| {r['우리이름']} | " + " | ".join(r["찾음"].get(pid, {}).get("자산찾는말", "—") for pid in order) + " |")
    open(os.path.join(root, "자산대응_결과.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    n = sum(1 for r in R["대응"] if r["찾음"]); log(f"대응: {n}/{len(R['대응'])} 이름에 파일 있음")
    return R

# ── fbx 만 있는 모형 → glb(블렌더, 창 없이) ──────────────────────────────────────────
def convert(root):
    bl = AP.blender_exe()
    if not bl: log("블렌더 없음 — 변환 건너뜀"); return False
    sc = os.path.join(HERE, "fbx_to_glb.py"); n = 0
    for p in PACKS:
        dst = os.path.join(root, p["id"]); mp = os.path.join(dst, "_모형목록.json")
        if not os.path.exists(mp): continue
        models = json.load(open(mp, encoding="utf-8")); od = os.path.join(dst, "_glb"); os.makedirs(od, exist_ok=True)
        for m in models:
            if not m["fbx만"]: continue
            out = os.path.join(od, AF.safe_name(m["이름"]) + ".glb")
            try:
                subprocess.run([bl, "-b", "--factory-startup", "--disable-autoexec", "-P", sc, "--", os.path.join(dst, m["파일"][".fbx"]), out],
                               timeout=600, capture_output=True, creationflags=NOWIN)
            except Exception as e: log("  변환 실패", m["이름"], str(e)[:120]); continue
            if os.path.exists(out): m["파일"][".glb"] = os.path.relpath(out, dst); m["쓸파일"] = m["파일"][".glb"]; m["fbx만"] = False; n += 1
        json.dump(models, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rec = json.load(open(os.path.join(dst, "_받음.json"), encoding="utf-8"))
        store_record(p, rec, dst, models, STORE)
    log(f"변환 끝 · glb {n}개"); return True

# ── 돌리기 ────────────────────────────────────────────────────────────────────────
def run(only=None, again=False, root=None, store=None, **kw):
    root = root or ROOT; store = store or STORE; _LOG[0] = root; AP._LOGDIR[0] = root
    os.makedirs(root, exist_ok=True); res = {}
    try:
        with Lock(root) as lk:
            for p in PACKS:
                if only and p["id"] not in only: continue
                log(f"묶음 {p['id']} ({p['방식']})")
                try: r = do_pack(p, root, store, lk, again, **kw)
                except Exception as e: r = {"상태": "실패", "사유": repr(e)[:200]}
                res[p["id"]] = r; log(f"  → {r['상태']} · {r.get('사유', '')}")
                if r["상태"] == "멈춤": break
            write_resolve(root)
            manual = [p for p in PACKS if res.get(p["id"], {}).get("상태") == "손으로"]
            if manual:
                T = [f"# 손으로 받을 가구 묶음 — 브라우저로 받아 zip 을 그대로 아래 폴더에 두면 다음 실행 때 풂({time.strftime('%Y-%m-%d %H:%M')})",
                     "# 로그인·결제 창이 나오면 받지 말고 총감독에게 알림. 유료 추가분(EXTRA·SOURCE)은 받지 않음.", ""]
                for p in manual:
                    T += [f"[{p['id']}] {p['이름']} · 약 {p.get('예상MB')}MB", f"  받을 쪽: {p['쪽주소']}",
                          f"  받는 법: {p.get('받는법') or '쪽의 무료 내려받기'}", f"  둘 곳: {os.path.join(root, INBOX, p['id'])}\\",
                          f"  왜 손으로: {res[p['id']].get('사유')}", ""]
                open(os.path.join(root, "손으로받기_가구.txt"), "w", encoding="utf-8").write("\n".join(T))
    except FileExistsError:
        log("다른 가구 묶음 받기가 도는 중 — 이번 실행은 그만둠"); return {"_전체": {"상태": "잠김"}}
    json.dump(res, open(os.path.join(root, "가구자산_결과.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res

def status(root=None):
    root = root or ROOT
    for p in PACKS:
        d = os.path.join(root, p["id"], "_받음.json")
        if os.path.exists(d):
            r = json.load(open(d, encoding="utf-8")); print(f"  받음 {p['id']:34} 파일 {r['파일수']:4} 모형 {r['모형수']:4} {r['용량MB']}MB {r['이용조건']}", flush=True)
        else: print(f"  아직 {p['id']:34} {p['방식']}", flush=True)

# ── 자체 검사(망 없이) ─────────────────────────────────────────────────────────────
def self_test():
    import io, tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    tmp = tempfile.mkdtemp(prefix="가구시험_"); root = os.path.join(tmp, "자산"); store = os.path.join(tmp, "자산창고"); os.makedirs(store)
    def mkzip(entries):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, d in entries: z.writestr(n, d)
        return b.getvalue()
    kk = "https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0/archive/refs/heads/main.zip"
    Z = {kk: mkzip([("KayKit-Furniture-Bits-1.0-main/LICENSE.txt", b"Creative Commons Zero v1.0 Universal (CC0)"),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/Assets/gltf/bed_double_A.gltf", b"g" * 900),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/Assets/gltf/bed_double_A.bin", b"b" * 900),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/Assets/fbx/bed_double_A.fbx", b"f" * 900),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/Assets/gltf/chair_A.gltf", b"g" * 900),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/plugin.gd", b"extends"),
                    ("KayKit-Furniture-Bits-1.0-main/addons/kaykit_furniture_bits/Assets/fbx/couch_only.fbx", b"f" * 900)])}
    class R:
        def __init__(s, d, c): s.d, s.status, s.pos = d, c, 0; s.headers = {"Content-Length": str(len(d))}
        def read(s, n=-1):
            b = s.d[s.pos:s.pos + n] if n > 0 else s.d[s.pos:]; s.pos += len(b); return b
        def getcode(s): return s.status
        def close(s): pass
    def opener(url, start=0, **_):
        if url not in Z: raise IOError("404")
        return R(Z[url][start:], 206 if start else 200)
    pages = {"https://kenney.nl/robots.txt": "User-agent: *\nDisallow: /\n"}
    def get_text(u):
        if u in pages: return pages[u]
        raise IOError("404")
    # 손으로 둔 콰터니우스 zip(조건 글 QAL 아님 — CC0)
    ib = os.path.join(root, INBOX, "quaternius_ultimatefurniture"); os.makedirs(ib)
    open(os.path.join(ib, "Ultimate Furniture - Standard.zip"), "wb").write(mkzip([("OBJ/Bed_Double.obj", b"o" * 800), ("OBJ/Bed_Double.mtl", b"m"),
        ("FBX/Bed_Double.fbx", b"f" * 800), ("OBJ/Fridge.obj", b"o" * 800), ("License.txt", b"CC0 1.0 Universal")]))
    mp = os.path.join(tmp, "대응.json")
    json.dump({"대응": [{"우리이름": "침대", "찾는말": [["bed", "double"], ["bed"]], "뺄말": ["bunk"]},
                        {"우리이름": "냉장고", "찾는말": [["fridge"]]}, {"우리이름": "의자", "찾는말": [["chair"]], "뺄말": ["desk"]},
                        {"우리이름": "소파", "찾는말": [["couch"]]}, {"우리이름": "옷장", "찾는말": [["wardrobe"]]}]},
              open(mp, "w", encoding="utf-8"), ensure_ascii=False)
    global MAP
    old = MAP; MAP = mp
    try:
        res = run(root=root, store=store, opener=opener, get_text=get_text, min_free=0)
        must(res["kaykit_furniture_bits"]["상태"] == "받음", "카이킷: 깃허브 묶음 자동 받기")
        must(res["kenney_furniture_kit"]["상태"] == "손으로", "케니: robots.txt 가 막으면 받지 않고 손으로")
        must(res["quaternius_ultimatehomeinterior"]["상태"] == "손으로", "콰터니우스(zip 없음): 단추를 대신 누르지 않고 손으로")
        must(res["quaternius_ultimatefurniture"]["상태"] == "받음", "콰터니우스: 손으로 둔 zip 풂")
        kd = os.path.join(root, "kaykit_furniture_bits")
        must(not glob.glob(os.path.join(kd, "**", "*.gd"), recursive=True), "스크립트(.gd)는 풀지 않음")
        must(os.path.exists(os.path.join(kd, "_허가", "조건.txt")) and len(os.listdir(os.path.join(kd, "_허가"))) == 2, "라이선스 파일 사본 + 조건.txt")
        M = {m["이름"]: m for m in json.load(open(os.path.join(kd, "_모형목록.json"), encoding="utf-8"))}
        must(M["bed_double_A"]["쓸파일"].endswith(".gltf") and M["couch_only"]["fbx만"], "쓸파일 glb>gltf>obj, fbx 뿐이면 표시")
        md = open(os.path.join(root, "자산대장.md"), encoding="utf-8").read()
        must(md.count("| kaykit_furniture_bits |") == 1 and "| quaternius_ultimatefurniture |" in md and kk in md, "자산대장.md 묶음마다 한 줄(주소 포함)")
        led = AF.load_ledger(store); rr = {r["id"]: r for r in led["자산"]}
        q = rr.get("quaternius_ultimatefurniture") or {}
        must(q.get("폴더", "").startswith("..") and all(os.path.exists(os.path.join(store, q["폴더"], f)) for f in q.get("부품", [])) and q.get("부품"),
             "자산창고 대장 「폴더·부품」으로 set_blender 가 파일을 찾음")
        R = json.load(open(os.path.join(root, "자산대응_결과.json"), encoding="utf-8")); D = {r["우리이름"]: r for r in R["대응"]}
        must(D["침대"]["세트에_넣을것"]["자산묶음"] == ["kaykit_furniture_bits"] and "quaternius_ultimatefurniture" in D["침대"]["찾음"], "대응: 묶음 순서대로, 묶음별로 모두 기록")
        must(D["옷장"]["찾음"] == {} and "없음" in D["옷장"]["상태"], "대응: 없는 것은 「없음」")
        must("kaykit_furniture_bits" not in D["소파"]["찾음"], "대응: fbx 뿐인 모형은 변환 전엔 고르지 않음")
        res2 = run(root=root, store=store, opener=opener, get_text=get_text, min_free=0)
        must(res2["kaykit_furniture_bits"]["상태"] == "이미있음" and open(os.path.join(root, "자산대장.md"), encoding="utf-8").read().count("| kaykit_furniture_bits |") == 1,
             "다시 돌려도 다시 받지 않고 대장 줄도 하나")
        with Lock(root):
            must(run(root=root, store=store, opener=opener, get_text=get_text, min_free=0).get("_전체", {}).get("상태") == "잠김", "잠금 중이면 두 번 돌지 않음")
        must(run(root=os.path.join(tmp, "자산2"), store=store, opener=opener, get_text=get_text, min_free=10 ** 18)["kaykit_furniture_bits"]["상태"] == "멈춤",
             "남은 공간 부족이면 멈춤")
    finally:
        MAP = old
    shutil.rmtree(tmp, ignore_errors=True)
    print("자체검사", "통과" if ok else "실패", flush=True); return ok

def _opt(a, k, d=None):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d

if __name__ == "__main__":
    a = sys.argv[1:] or ["받기"]
    w = a[0]
    if w == "자체검사": sys.exit(0 if self_test() else 1)
    if w == "받기":
        only = set((_opt(a, "--묶음") or "").split(",")) - {""} or None
        run(only=only, again="--다시" in a); sys.exit(0)
    if w == "변환":
        _LOG[0] = ROOT
        try:
            with Lock(ROOT): convert(ROOT); write_resolve(ROOT)
        except FileExistsError: log("다른 가구 묶음 작업이 도는 중")
        sys.exit(0)
    if w == "대응": _LOG[0] = ROOT; write_resolve(ROOT); sys.exit(0)
    if w == "상태": status(); sys.exit(0)
    print("모르는 인자", a, flush=True); sys.exit(2)
