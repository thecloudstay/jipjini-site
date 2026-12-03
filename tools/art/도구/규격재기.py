"""규격재기 — 1화 깊이 지도(3D 지도 번호)의 인형 부위 그림으로 인물 크기 규격 적합률을 잰다.

재사용구조설계(2026-12-03). 그림은 열지 않고 숫자만 뽑는다.
입력: D:\\art_train\\입체\\뼈대시험\\<장소_시간>\\전체\\<장소>_컷<id>_배우B.png (R=사람번호+1, G=부위번호+1, 인형만·가림 없음)
      같은 자리 _배우뼈대.json(사람 번호 → 누구) · 자산창고\\깊이지도\\목록.json(카메라 높이)
부위 번호: 코드\\set_rig_core.py PID (얼굴6 머리카락7 눈8 코9 = 머리, 다리4, 발5, 몸통0)
규격(규격서 인물크기 절, 화면 864 높이 기준 머리 화소 — 1화 실측 무리의 가운데값으로 정함):
  먼전신 F1  머리 85  (온몸 4.5머리 = 키 약 380, 위아래 여백)
  무릎위 F2  머리 195 (머리~무릎, 보이는 머리 2.9~4.2)
  허리위 F3  머리 320 (머리~허리, 보이는 머리 1.9~2.9)
  얼굴   F4  머리 440 (머리~가슴, 보이는 머리 1.9 아래)
카메라 높이 규격(사람 키 1.58~1.66m 인형 기준): C1 눈높이 1.45±0.12m 숙임 -3~10° · C2 앉은 눈높이 1.05±0.12m 숙임 -8~10°
  · C3 부감 2.1±0.2m 숙임 30~42° · C4 앙각 0.5±0.2m 숙임 -22~-8°
  적합 = 보이는 길이 단계가 맞고 머리 화소가 규격 ±12% 안 (크기 바꾸지 않고 얹을 수 있는 폭)
쓰기: python 규격재기.py [출력json]
"""
import os, sys, json, glob
import numpy as np
from PIL import Image

ROOT = r"D:\art_train"
RIG = os.path.join(ROOT, "입체", "뼈대시험")
LIST = os.path.join(ROOT, "자산창고", "깊이지도", "목록.json")
H = 864
HEAD = {6, 7, 8, 9}
SIZES = [  # 이름, 기호, 머리 화소, 보이는 머리 수(아래 끝까지) 범위
    ("먼전신", "F1", 85, (4.2, 99)),
    ("무릎위", "F2", 195, (2.9, 4.2)),
    ("허리위", "F3", 320, (1.9, 2.9)),
    ("얼굴", "F4", 440, (0, 1.9)),
]
CAMS = [("C1 눈높이", 1.45, 0.12, (-3, 10)), ("C2 앉은눈높이", 1.05, 0.12, (-8, 10)), ("C3 부감", 2.1, 0.2, (30, 42)), ("C4 앙각", 0.5, 0.2, (-22, -8))]
HUMANS = {"sae", "sin", "엄마", "eom"}


def cam_tier(h, tilt):
    if h is None: return None
    for nm, z, tol, (lo, hi) in CAMS:
        if abs(h - z) <= tol and lo <= tilt <= hi: return nm
    return "규격밖"
TOL = 0.12


def decode(p):
    a = np.asarray(Image.open(p).convert("RGB"))
    return a[..., 0].astype(int) - 1, a[..., 1].astype(int) - 1


def tier_by_visible(vis_heads):
    for nm, code, px, (lo, hi) in SIZES:
        if lo <= vis_heads < hi: return nm, code, px
    return SIZES[-1][0], SIZES[-1][1], SIZES[-1][2]


def nearest_by_head(px):
    best = min(SIZES, key=lambda s: abs(np.log(px / s[2])))
    return best[0], best[1], best[2]


def measure_cut(pB, cid, who, cams):
    pp, gg = decode(pB)
    out = []
    for pid in sorted(set(np.unique(pp[pp >= 0]).tolist())):
        m = pp == pid
        if m.sum() < 200: continue
        ys, xs = np.nonzero(m)
        top, bot = int(ys.min()), int(ys.max())
        hm = m & np.isin(gg, list(HEAD))
        if hm.sum() < 30: continue
        hy = np.nonzero(hm)[0]
        h_top, h_bot = int(hy.min()), int(hy.max())
        head_px = h_bot - h_top + 1
        head_cut = h_top <= 0  # 머리 위가 잘림 → 머리 화소는 하한
        feet = (m & (gg == 5)).sum() > 30 or (m & (gg == 11)).sum() > 30
        bottom_cut = bot >= H - 2
        vis_heads = (bot - h_top + 1) / head_px
        if feet and not bottom_cut: vis_heads = max(vis_heads, 4.3)
        t_nm, t_code, t_px = tier_by_visible(vis_heads)
        ratio = head_px / t_px
        fit = (abs(ratio - 1) <= TOL) and not head_cut
        n_nm, n_code, n_px = nearest_by_head(head_px)
        out.append({"누구": who.get(pid, str(pid)), "머리화소": head_px, "머리잘림": head_cut, "보이는머리수": round(vis_heads, 2),
                    "발보임": bool(feet and not bottom_cut), "단계": t_nm, "단계기호": t_code, "규격머리화소": t_px,
                    "비": round(ratio, 3), "적합": bool(fit), "가까운단계_머리기준": n_nm,
                    "카메라높이_m": cams.get(cid, {}).get("높이"), "카메라숙임": cams.get(cid, {}).get("숙임")})
    return out


def main():
    outp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "기록", "SDK작업", "재사용구조설계", "규격_1화측정.json")
    lst = json.load(open(LIST, encoding="utf-8"))
    cams = {}
    for k, v in lst.items():
        if isinstance(v, dict) and "카메라" in v:
            c = v["카메라"]; z = c["자리"][2]; dz = c["보는점"][2] - z
            dist = float(np.hypot(c["보는점"][0] - c["자리"][0], c["보는점"][1] - c["자리"][1]))
            cams[k] = {"높이": round(z, 2), "숙임": round(float(np.degrees(np.arctan2(-dz, max(dist, 1e-6)))), 1), "장소": v.get("장소")}
    cuts = {}
    for pB in sorted(glob.glob(os.path.join(RIG, "*", "전체", "*_배우B.png"))):
        base = os.path.basename(pB)[:-len("_배우B.png")]
        cid = base.split("_컷")[-1]
        sk = os.path.join(os.path.dirname(pB), base + "_배우뼈대.json")
        who = {}
        if os.path.exists(sk):
            for p in json.load(open(sk, encoding="utf-8")).get("사람", []): who[p["번호"]] = p.get("누구")
        r = [p for p in measure_cut(pB, cid, who, cams) if p["누구"] in HUMANS]
        cm = cams.get(cid, {})
        cuts.setdefault(cid, {"자리": os.path.basename(os.path.dirname(os.path.dirname(pB))), "인물": [], "카메라규격": cam_tier(cm.get("높이"), cm.get("숙임", 0))})
        if r: cuts[cid]["인물"] = r
    people = [p for c in cuts.values() for p in c["인물"]]
    n = len(people); ok = sum(p["적합"] for p in people)
    by = {}
    for p in people:
        b = by.setdefault(p["단계"], {"수": 0, "적합": 0, "머리화소": []}); b["수"] += 1; b["적합"] += p["적합"]; b["머리화소"].append(p["머리화소"])
    for b in by.values():
        hp = b.pop("머리화소"); b["머리화소_가운데"] = int(np.median(hp)); b["머리화소_범위"] = [int(min(hp)), int(max(hp))]
    cut_ok = [cid for cid, c in cuts.items() if c["인물"] and all(p["적합"] for p in c["인물"])]
    cam_h = [cams[c]["높이"] for c in cuts if c in cams]
    cam_ok = sum(1 for c in cuts.values() if c.get("카메라규격") not in (None, "규격밖"))
    import collections
    cam_cnt = dict(collections.Counter(c.get("카메라규격") for c in cuts.values()))
    hc = [c for c in cuts.values() if c["인물"]]
    both = sum(1 for c in hc if all(p["적합"] for p in c["인물"]) and c.get("카메라규격") not in (None, "규격밖"))
    res = {"때": __import__("time").strftime("%Y-%m-%d %H:%M:%S"), "규격": [{"이름": a, "기호": b, "머리화소": c, "보이는머리수": list(d)} for a, b, c, d in SIZES],
           "허용": TOL, "인물컷수": sum(1 for c in cuts.values() if c["인물"]), "인물수": n, "인물적합": ok,
           "인물적합률": round(ok / n, 3) if n else 0, "컷적합": len(cut_ok), "컷적합률": round(len(cut_ok) / max(1, sum(1 for c in cuts.values() if c["인물"])), 3),
           "단계별": by, "카메라높이_m": {"가운데": float(np.median(cam_h)) if cam_h else None, "범위": [min(cam_h), max(cam_h)] if cam_h else None},
           "카메라규격": [{"이름": a, "높이_m": b, "허용_m": c, "숙임도": list(d)} for a, b, c, d in CAMS],
           "카메라적합컷": cam_ok, "카메라적합률": round(cam_ok / max(1, len(cuts)), 3), "카메라갈래수": cam_cnt,
           "크기와카메라모두적합컷": both, "크기와카메라모두적합률": round(both / max(1, len(hc)), 3),
           "가까운단계로옮기면적합_인물": sum(1 for p in people if not p["적합"] and not p["머리잘림"] and abs(p["머리화소"] / dict((a, c) for a, b, c, d in SIZES)[p["가까운단계_머리기준"]] - 1) <= TOL),
           "컷": cuts}
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    json.dump(res, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "컷"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
