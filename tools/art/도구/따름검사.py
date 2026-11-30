# -*- coding: utf-8 -*-
r"""따름 검사만 따로(그린 그림은 고치지 않음) — 회차의 완성 그림마다 DWPose 로 관절을 뽑아 입체 배치 인형과 7개 항목을 견주고 인식률을 잰다.
{"작업":"실행","파일":"따름검사","인자":"<회차>"}   예) s01h캔버스_화그림
읽는 것: D:\art_train\주문\<회차>.json 의 그림 항목(「배치검수」, 없으면 「배치」 옆의 <id>_검수.json), 결과\<회차>_평가용\완성\<id>.png
내는 것: 완성\<id>_따름.json(항목별 판정·사람 점), 결과\<회차>_평가용\따름_요약.json, 기록 출력(인식률·항목별 어긋남 수)
관절 칸이 없는 옛 검수 JSON 이면 머리·발·인물 수만 판정되고 나머지는 「판단 못 함」 — scene3d 를 다시 돌려 관절 칸을 채울 것."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
from PIL import Image
import framefit as F

ART = F.ART
rn = sys.argv[1] if len(sys.argv) > 1 else ""
if not rn: print("회차 이름이 없음"); sys.exit(1)
root = os.path.join(ART, "결과", rn + "_평가용"); out = os.path.join(root, "완성")
lock = os.path.join(root, "따름검사.잠금")
if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 3600: print("이미 도는 중:", lock); sys.exit(0)
os.makedirs(root, exist_ok=True); open(lock, "w").write(str(os.getpid()))
try:
    import comfy
    if not comfy.start(): print("그림 프로그램이 켜지지 않음"); sys.exit(1)
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "따름 검사", rn, "· 자세 노드", comfy.has_node("DWPreprocessor"), flush=True)
    order = json.load(open(os.path.join(ART, "주문", rn + ".json"), encoding="utf-8"))
    rows = []
    for g in order.get("그림") or []:
        gid = g.get("id"); png = os.path.join(out, f"{gid}.png")
        if not gid or not os.path.exists(png): continue
        chk = g.get("배치검수")
        if not chk and g.get("배치"): chk = g["배치"].replace("_배치.png", "_검수.json")
        chk = (chk if os.path.isabs(chk) else os.path.join(ART, chk)) if chk else None
        if not chk or not os.path.exists(chk): print(f"  {gid}: 검수 JSON 없음 — 건너뜀"); continue
        who = [w for w in [g.get("인물")] + ([g["함께"]] if isinstance(g.get("함께"), str) else list(g.get("함께") or [])) if w]
        refs = {w: os.path.join(ART, "규격서", "인물", f"{w}_기준.png") for w in who}
        refs = {k: v for k, v in refs.items() if os.path.exists(v)}
        t = time.time()
        ppl, why = F.find_people(png, save=png[:-4] + "_자세.json")
        c = F.load_check(chk); W, H = Image.open(png).size
        lay = g.get("배치") or (c.get("파일") or {}).get("배치")
        lay = (lay if os.path.isabs(lay) else os.path.join(ART, lay)) if lay else None
        la = np.asarray(Image.open(lay).convert("RGB")) if (lay and os.path.exists(lay)) else None
        if any(p.get("점") for p in ppl):
            r = F.conform(F.dolls_of(c, W, H), ppl, W, H, np.asarray(Image.open(png).convert("RGB")), la, refs)
        else: r = {"판정": "판단 못 함", "까닭": "관절 못 찾음 " + why, "어긋남": [], "관절인식률": 0.0, "짝인식률": 0.0}
        r.update({"id": gid, "찾기": why, "찾은사람": len(ppl), "관절칸": bool(c.get("관절")), "초": round(time.time() - t, 1)})
        json.dump(r, open(png[:-4] + "_따름.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rows.append(r)
        print(f"  {gid}: {r['판정']} · 사람 {len(ppl)} · 짝 {r.get('짝인식률')} · 관절 {r.get('관절인식률')} · {r.get('어긋남') or '-'}", flush=True)
        for pid, it in (r.get("인물") or {}).items(): print(f"      {pid}: " + " | ".join(f"{k} {v}" for k, v in it.items()), flush=True)
    jr = [r["관절인식률"] for r in rows if r.get("관절인식률") is not None]
    pr = [r["짝인식률"] for r in rows if r.get("짝인식률") is not None]
    cnt = {}
    for r in rows:
        for x in r.get("어긋남") or []:
            k = x.split(":")[1].split("(")[0]; cnt[k] = cnt.get(k, 0) + 1
    summ = {"회차": rn, "장수": len(rows), "판정": {k: sum(1 for r in rows if r["판정"] == k) for k in ("따름", "어긋남", "판단 못 함")},
            "평균관절인식률": round(float(np.mean(jr)), 3) if jr else None, "평균짝인식률": round(float(np.mean(pr)), 3) if pr else None,
            "항목별어긋남": cnt, "한도": F.LIMITS}
    json.dump(summ, open(os.path.join(root, "따름_요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("── 요약", json.dumps(summ, ensure_ascii=False), flush=True)
finally:
    try: os.remove(lock)
    except Exception: pass
