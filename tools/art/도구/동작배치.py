# -*- coding: utf-8 -*-
r"""동작 기록 자세를 넣은 본편 바뀐 컷의 입체 배치 다시 뽑기 + 꼬마 걷기 열쇠 4자세 인형층 (2026-12-01 동작 감독).
{"작업":"실행","파일":"동작배치"}            → 둘 다
{"작업":"실행","파일":"동작배치","인자":["꼬마"]}   → 꼬마 인형층만
{"작업":"실행","파일":"동작배치","인자":["본편"]}   → 본편 바뀐 컷만
{"작업":"실행","파일":"동작배치","인자":["스타일"]} → 100스타일 대체판(감정 걷기, CC BY 4.0 상업 가능): 배치_동작100 의 「칸기준」을
   D:\art_train\동작_100스타일\<말투>_FW.bvh 에서 실제 칸 번호로 풀어(걷기 주기 닿기·지나기 등) 입체\s01L_동작100 에 뽑고, 대장에 칸을 적음

읽는 것: D:\art_train\배치_동작\s01L_<장소>.json, 바뀐 컷 목록 D:\art_train\배치_동작\동작사용대장.json 의 「바뀐컷」,
        동작 기록 D:\art_train\자세\동작_원본\<번호>.bvh (카네기멜런대, 상업 가능)
내는 것: D:\art_train\입체\s01L_동작\<장소>\<id>_*(배치·깊이·뼈대·검수·인형층·바닥마스크·배경카메라 …, scene3d_bg 와 같은 묶음)
        D:\art_train\자세\꼬마걷기\<인물>_걷기<1~4>_인형층.png(+ _뼈대.png), 칸정보.json
        D:\art_train\입체\s01L_동작\요약.json (컷별 통과·걸림, 원래 카메라와 차이)
배경판은 다시 그리지 않는다: 인물 주문의 「배경판공유.원판카메라」가 원래 카메라(입체\s01L\<장소>\<id>_배경카메라.json)라 qwen_edit 가 원래 판을 새 카메라로 비틀어 씀."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np

ART = os.environ.get("JJ_ART") or (r"D:\art_train" if os.name == "nt" else os.path.join(HERE, "_시험"))
what = set(sys.argv[1:]) or {"꼬마", "본편"}
BDIR = os.environ.get("JJ_BVH_DIR") or os.path.join(ART, "자세", "동작_원본")
os.environ.setdefault("JJ_BVH_DIR", BDIR)
out = {"시작": time.strftime("%Y-%m-%d %H:%M:%S")}

if "꼬마" in what:
    import mocap45 as M
    walk = os.path.join(BDIR, "16_15.bvh")
    if not os.path.exists(walk): print("걷기 기록 없음:", walk); sys.exit(1)
    dst = os.path.join(ART, "자세", "꼬마걷기")
    info = M.chibi_walk(walk, dst)
    json.dump(info, open(os.path.join(dst, "칸정보.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("꼬마 걷기 칸", {k: info["칸"][k] for k in ("닿기", "지나기", "반대닿기", "반대지나기")}, "들린발확인", info["칸"]["들린발확인"], flush=True)
    out["꼬마"] = info["칸"]

if "본편" in what:
    import scene3d_bg as B
    src = os.path.join(ART, "배치_동작"); book = json.load(open(os.path.join(src, "동작사용대장.json"), encoding="utf-8"))
    miss = sorted({c["파일"] for c in book["컷"] if not os.path.exists(os.path.join(BDIR, c["파일"]))})
    if miss: print("동작 기록 파일 없음(그 컷은 서기로 떨어짐 — 멈춤):", miss); sys.exit(1)
    by = {}
    for c in book["바뀐컷"]: by.setdefault(c["배치파일"], []).append(c["컷"])
    rows = []
    for fn, ids in by.items():
        place = fn[len("s01L_"):-len(".json")]
        od = os.path.join(ART, "입체", "s01L_동작", place)
        B.run(os.path.join(src, fn), od, set(ids))
        for i in ids:
            try: r = json.load(open(os.path.join(od, f"{i}_검수.json"), encoding="utf-8"))
            except Exception as e: rows.append({"컷": i, "오류": str(e)[:200]}); continue
            row = {"컷": i, "통과": r["검사"]["통과"], "걸림": r["검사"]["걸림"], "주의": [w for w in r.get("주의", []) if "동작" in w or "모자람" in w]}
            try:
                a = json.load(open(os.path.join(od, f"{i}_배경카메라.json"), encoding="utf-8"))
                b = json.load(open(os.path.join(ART, "입체", "s01L", place, f"{i}_배경카메라.json"), encoding="utf-8"))
                row["카메라이동m"] = round(float(np.linalg.norm(np.array(a["자리"]) - np.array(b["자리"]))), 3)
            except Exception: row["카메라이동m"] = None
            rows.append(row); print(" ", i, "통과" if row.get("통과") else "걸림 " + " / ".join(row.get("걸림", [])), "· 카메라 이동", row["카메라이동m"], "m", flush=True)
    out["본편"] = rows; out["통과"] = f"{sum(1 for r in rows if r.get('통과'))}/{len(rows)}"
    os.makedirs(os.path.join(ART, "입체", "s01L_동작"), exist_ok=True)
    json.dump(out, open(os.path.join(ART, "입체", "s01L_동작", "요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("본편 바뀐 컷 통과", out["통과"], flush=True)
if "스타일" in what:
    import mocap45 as M, scene3d_bg as B
    src = os.path.join(ART, "배치_동작100"); sdir = os.path.join(ART, "동작_100스타일")
    book = json.load(open(os.path.join(src, "동작사용대장.json"), encoding="utf-8"))
    rows = []
    for fn in sorted({c["배치파일"] for c in book["컷"]}):
        d = json.load(open(os.path.join(src, fn), encoding="utf-8")); ids = set()
        for s_ in d["장"]:
            for p in s_.get("인물", []):
                sp = p.get("자세")
                if not (isinstance(sp, dict) and sp.get("100스타일")): continue
                f = os.path.join(sdir, sp["100스타일"])
                if not os.path.exists(f): print("100스타일 파일 없음(스타일걷기받기 먼저):", f); sys.exit(1)
                gk = M.gait_keys(f); fr = gk[sp.get("칸기준", "닿기")]
                sp["동작파일"] = f; sp["칸"] = int(fr); ids.add(s_["id"])
                for c in book["컷"]:
                    if c["컷"] == s_["id"] and c["인물"] == p["누구"]: c["칸"] = int(fr); c["주기"] = {k: gk[k] for k in ("닿기", "지나기", "반대닿기", "반대지나기")}
        rf = os.path.join(src, "풀림_" + fn); json.dump(d, open(rf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        place = fn[len("s01L_"):-len(".json")]; od = os.path.join(ART, "입체", "s01L_동작100", place)
        B.run(rf, od, ids)
        for i in sorted(ids):
            r = json.load(open(os.path.join(od, f"{i}_검수.json"), encoding="utf-8"))
            rows.append({"컷": i, "통과": r["검사"]["통과"], "걸림": r["검사"]["걸림"]}); print(" ", i, "통과" if r["검사"]["통과"] else "걸림 " + " / ".join(r["검사"]["걸림"]), flush=True)
    json.dump(book, open(os.path.join(src, "동작사용대장_칸풀림.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:   # 전후 비교(원래 · 카네기멜런판 · 100스타일판)
        from PIL import Image, ImageDraw
        Wc, Hc = 384, 288; cuts = [(c["컷"], c["배치파일"][5:-5]) for c in book["바뀐컷"]]
        im = Image.new("RGB", (Wc * 3, Hc * len(cuts)), "white"); dr = ImageDraw.Draw(im)
        for n, (i, pl) in enumerate(cuts):
            for k, sub in enumerate(("s01L", "s01L_동작", "s01L_동작100")):
                q = os.path.join(ART, "입체", sub, pl, f"{i}_배치.png")
                if os.path.exists(q): im.paste(Image.open(q).convert("RGB").resize((Wc, Hc)), (k * Wc, n * Hc))
                dr.text((k * Wc + 4, n * Hc + 4), f"{i} " + ("원래" if k == 0 else "카네기멜런" if k == 1 else "100스타일"), fill=(180, 40, 40))
        im.save(os.path.join(ART, "입체", "s01L_동작100", "비교_원래_카네기멜런_100스타일.jpg"), quality=85)
    except Exception as e: print("비교 그림 실패", str(e)[:200])
    print("100스타일판 통과", f"{sum(r['통과'] for r in rows)}/{len(rows)}", flush=True)

print("끝", time.strftime("%Y-%m-%d %H:%M:%S"))
