# -*- coding: utf-8 -*-
r"""뼈대 인형 합격 판정 — 블렌더가 찍은 그림·잰 값을 읽어 합격선(뼈대맵핑표.json 의 「합격」)과 대조한다(2026-12-01 3D 감독). 블렌더 필요 없음(그림 읽기만).

  python set_rig_check.py 판정 <뼈대판 폴더> <덩어리판 폴더> <컷 id> [<맵핑표.json>]   → 합격판정.json 을 뼈대판 폴더에 씀, 종료 코드 0 합격 · 1 불합격
  python set_rig_check.py 자체검사                                                       → 가짜 그림·가짜 잰 값으로 판정 규칙 시험
그림 색 규칙: R = 사람 번호+1, G = 부위 번호+1(뼈 색 모음은 뼈 번호+1), 바탕 0. A = 세트와 함께(보이는 부위), B = 인형만(가려지지 않았다면).
"""
import json, os, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import set_rig_core as RC


def decode(path):
    from PIL import Image
    a = np.asarray(Image.open(path).convert("RGB")); return a[..., 0].astype(int) - 1, a[..., 1].astype(int) - 1   # 사람, 부위(바탕은 −1)


def stats(A, B):
    """(A, B) 각각 (사람, 부위) 배열 → {사람: {부위: [전체(B), 보임(A)]}} — 보임은 B 에서 있는 화소 중 A 에도 같은 사람·부위로 남은 것."""
    (pa, ga), (pb, gb) = A, B; out = {}
    for p in sorted(set(np.unique(pb[pb >= 0]).tolist())):
        out[p] = {}
        for g in sorted(set(np.unique(gb[(pb == p) & (gb >= 0)]).tolist())):
            m = (pb == p) & (gb == g); out[p][g] = [int(m.sum()), int((m & (pa == p) & (ga == g)).sum())]
    return out


def level(tot, vis, small):
    if tot < small: return "작음"
    r = 1 - vis / tot
    return "완전가림" if r >= 0.98 else "안가림" if r < 0.02 else "일부가림"


def compare(sa, sb, crit, main_parts):
    """sa = 덩어리판 통계, sb = 뼈대판 통계 → (통과, 사람별 기록). 부위 판정(안가림·일부·완전)이 다른 주요 부위가 허용 수 이하이고 사람 전체 가림비율 차가 선 이하."""
    rows = []; okall = True
    for p in sorted(set(sa) | set(sb)):
        a, b = sa.get(p, {}), sb.get(p, {}); bad = []; ta = sum(v[0] for v in a.values()); va = sum(v[1] for v in a.values()); tb = sum(v[0] for v in b.values()); vb = sum(v[1] for v in b.values())
        ra = 1 - va / ta if ta else None; rb = 1 - vb / tb if tb else None
        for g in main_parts:
            if g not in a and g not in b: continue
            la = level(*(a.get(g, [0, 0])), crit["가림_작은부위_화소"]); lb = level(*(b.get(g, [0, 0])), crit["가림_작은부위_화소"])
            if "작음" in (la, lb): continue
            if la != lb: bad.append({"부위": g, "덩어리판": la, "뼈대판": lb})
        diff = None if ra is None or rb is None else round(abs(ra - rb), 3)
        ok = len(bad) <= crit["가림_어긋남_허용_부위수"] and (diff is None or diff <= crit["가림비율차"]) and (ta > 0) == (tb > 0)
        rows.append({"사람": p, "덩어리판_가림비율": None if ra is None else round(ra, 3), "뼈대판_가림비율": None if rb is None else round(rb, 3), "차": diff, "어긋난부위": bad, "통과": bool(ok)}); okall = okall and ok
    return okall, rows


def evaluate(rig_dir, blob_dir, cid, mp):
    """한 컷의 합격 판정 항목 모두. 반환 {"항목": [...], "통과": bool}."""
    crit = mp["합격"]; pid = mp.get("부위번호") or RC.PID; names = {v: k for k, v in pid.items()}; items = []
    def add(name, ok, detail): items.append({"항목": name, "통과": bool(ok), "내용": detail})
    mj = os.path.join(rig_dir, f"{cid}_배우뼈대.json")
    meas = json.load(open(mj, encoding="utf-8")) if os.path.exists(mj) else None
    add("뼈대 잰 값 파일", meas is not None and "사람" in (meas or {}), "있음" if meas and "사람" in meas else ("뼈대 인형 실패 → " + str((meas or {}).get("뼈대실패")) if meas else "없음 — 뼈대 인형이 안 세워짐"))
    for m in (meas or {}).get("사람", []):
        w = m["누구"]
        add(f"{w}: 뼈 수", m["뼈수"] == crit["뼈수"], f"{m['뼈수']}개(합격 {crit['뼈수']})")
        add(f"{w}: 뼈 위치 오차", m["뼈위치오차_m"] <= crit["뼈위치오차_m"], f"{m['뼈위치오차_m'] * 1000:.2f}mm (선 {crit['뼈위치오차_m'] * 1000:.0f}mm) — 블렌더가 세운 뼈 ↔ 계산")
        add(f"{w}: 발바닥 닿음", abs(m["발바닥오차_m"]) <= crit["발바닥오차_m"], f"받침면 {m['받침면_m']}m 에서 {m['발바닥오차_m'] * 100:+.2f}cm (선 ±{crit['발바닥오차_m'] * 100:.0f}cm)")
        if m["자세"] in ("서기", "걷기"):
            add(f"{w}: 등신 실측", m["등신_실측"] and abs(m["등신_실측"] - m["등신_설정"]) <= crit["등신허용오차"], f"{m['등신_실측']} (설정 {m['등신_설정']}, 허용 ±{crit['등신허용오차']})")
        else: add(f"{w}: 키 실측(앉은 자세는 키 아닌 머리 높이만)", m["머리높이_m"] and abs(m["키_설정"] / m["등신_설정"] - m["머리높이_m"]) <= 0.1 * m["키_설정"] / m["등신_설정"], f"머리 높이 {m['머리높이_m']}m (설정 {m['키_설정'] / m['등신_설정']:.3f}m)")
        add(f"{w}: 관절 못 찾음 없음", not m["기록"], str(m["기록"]) or "없음")
        for pr in m.get("소품") or []:
            add(f"{w}: 손소품 {pr['이름']}({pr['손']}손) 위치 오차", pr["오차_m"] <= crit.get("소품위치오차_m", 0.005), f"{pr['오차_m'] * 1000:.2f}mm — 블렌더 변형 메시 ↔ 계산(손 뼈에 붙어 자세를 따라옴)")
    bj = os.path.join(rig_dir, "블렌더_기록.json"); br = json.load(open(bj, encoding="utf-8")) if os.path.exists(bj) else {}
    for h in br.get("점검", {}).get("경첩측정", []) if isinstance(br.get("점검", {}).get("경첩측정"), list) else []:
        add(f"경첩 {h['이름']}(열림 {h['열림']}도) 끝 오차", h["끝오차_m"] <= crit.get("경첩끝오차_m", 0.005), f"{h['끝오차_m'] * 1000:.2f}mm — 변형 메시 꼭짓점 ↔ 계산")
    for nm in ("배우A", "배우B", "배우뼈", "배우깊이"):
        add(f"그림 {nm}.png", os.path.exists(os.path.join(rig_dir, f"{cid}_{nm}.png")), "있음" if os.path.exists(os.path.join(rig_dir, f"{cid}_{nm}.png")) else "없음")
    for fn in (f"{cid}_배우윤곽.png", f"{cid}_배우깊이8.png", f"{cid}_배우제어.json"):
        add(f"조종 세트 {fn[len(cid) + 1:]}", os.path.exists(os.path.join(rig_dir, fn)), "있음" if os.path.exists(os.path.join(rig_dir, fn)) else "없음(set_build.post 의 rig_controls 가 안 돎)")
    try:
        sb = stats(decode(os.path.join(rig_dir, f"{cid}_배우A.png")), decode(os.path.join(rig_dir, f"{cid}_배우B.png")))
        sa = stats(decode(os.path.join(blob_dir, f"{cid}_배우A.png")), decode(os.path.join(blob_dir, f"{cid}_배우B.png"))) if blob_dir else None
        add("뼈대판 인형이 화면에 나옴(B 그림 화소)", bool(sb) and all(sum(v[0] for v in d.values()) > 200 for d in sb.values()), {str(p): sum(v[0] for v in d.values()) for p, d in sb.items()})
        if sa is not None:
            main = [pid[k] for k in ("얼굴", "몸통", "오른팔", "왼팔", "다리", "발")]
            ok, rows = compare(sa, sb, crit, main); add("가림 판정 일치(덩어리판 ↔ 뼈대판)", ok, rows)
        bone = decode(os.path.join(rig_dir, f"{cid}_배우뼈.png")); nb = len(set(np.unique(bone[1][bone[0] >= 0]).tolist()))
        add("뼈 색 모음에 보이는 뼈 종류", nb >= 8, f"{nb}종(몸에 가려지지 않은 뼈)")
        # 색 지도가 부위 번호 표를 벗어나지 않는지
        pa, ga = decode(os.path.join(rig_dir, f"{cid}_배우B.png")); add("부위 번호가 표 안", set(np.unique(ga[pa >= 0]).tolist()) <= set(names), str(sorted(set(np.unique(ga[pa >= 0]).tolist()) - set(names))) or "모두 표 안")
    except Exception as e: add("그림 읽기", False, str(e)[:200])
    res = {"컷": cid, "항목": items, "통과": all(i["통과"] for i in items), "실패": [i["항목"] for i in items if not i["통과"]]}
    # 고침 2026-12-01(뼈대 원인 ①, 시험 4): 컷마다 같은 이름에 덮어써 마지막 컷(k14a)만 남았다 → <컷>_합격판정.json 으로 컷별 저장.
    # 합격판정.json(마지막 컷)은 뼈대시험.py 「첫 장 합격」 확인이 읽으므로 그대로 함께 씀.
    for fn in (f"{cid}_합격판정.json", "합격판정.json"):
        with open(os.path.join(rig_dir, fn), "w", encoding="utf-8") as f: json.dump(res, f, ensure_ascii=False, indent=1)
    return res


def bone_view(src, dst):
    """뼈 색 모음 그림 → 사람이 보는 색 그림(뼈마다 다른 색)."""
    from PIL import Image
    pa, ga = decode(src); pal = np.array([(235, 235, 232)] + [tuple(int(255 * c) for c in __import__("colorsys").hsv_to_rgb((i * 0.61803) % 1, 0.75, 0.95)) for i in range(64)], np.uint8)
    img = pal[np.where(pa >= 0, ga + 1, 0).clip(0, 64)]; Image.fromarray(img).save(dst); return dst


def preview(path, cases, mp=None, font=None):
    """뼈대 자세 그림(정면·옆 두 칸씩) — 계산만으로(블렌더 없음). cases = [(이름, 사람 항목의 「자세」)]. 점 색 = 부위, 선 = 뼈."""
    from PIL import Image, ImageDraw, ImageFont
    mp = mp or RC.default_map(); cols = {0: (120, 120, 120), 1: (200, 160, 120), 2: (220, 60, 60), 3: (60, 90, 220), 4: (80, 160, 90), 5: (150, 100, 60), 6: (250, 220, 200), 7: (90, 50, 30), 8: (0, 0, 0), 9: (200, 120, 100), 10: (250, 250, 120), 11: (255, 255, 255)}
    Wc, Hc = 300, 420; im = Image.new("RGB", (Wc * 2 * len(cases), Hc + 10), (250, 250, 248)); d = ImageDraw.Draw(im)
    try: f = ImageFont.truetype(font, 18) if font else None
    except Exception: f = None
    for i, (nm, sp) in enumerate(cases):
        s = RC.solve_person({"키": 1.58, "등신": 4.5, "자세": sp}, mp); rest = s["rest"]; V, F, P, B, _ = RC.mesh_arrays(mp, rest); Q = RC.pose_points(rest, s["pose"], V, B); zs = RC.place_zshift(s, 0); Q[:, 2] += zs
        for k, ax in enumerate((0, 1)):
            ox = (i * 2 + k) * Wc + Wc / 2; sc = (Hc - 50) / 1.8
            for j in np.argsort(Q[:, 1] * (-1 if k == 0 else 0) + Q[:, 0] * (1 if k == 1 else 0)):
                x = ox + Q[j, ax] * sc; y = Hc - 20 - Q[j, 2] * sc; d.ellipse((x - 1.6, y - 1.6, x + 1.6, y + 1.6), fill=cols[int(P[j])])
            for b in rest["뼈"]:
                if b["이름"] == "root": continue
                h, t = s["pose"][b["이름"]]["머리"], s["pose"][b["이름"]]["꼬리"]
                d.line((ox + h[ax] * sc, Hc - 20 - (h[2] + zs) * sc, ox + t[ax] * sc, Hc - 20 - (t[2] + zs) * sc), fill=(20, 20, 20), width=2)
            d.line(((i * 2 + k) * Wc, Hc - 20, (i * 2 + k + 1) * Wc, Hc - 20), fill=(190, 190, 190))
        d.text((i * 2 * Wc + 8, 6), nm + "  (왼: 정면 · 오른: 옆)", fill=(30, 30, 30), font=f)
    im.save(path); return path


def self_test():
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    crit = RC.default_map()["합격"]; pid = RC.PID; main = [pid[k] for k in ("얼굴", "몸통", "오른팔", "왼팔", "다리", "발")]
    H, W = 80, 80
    def pic(parts, hide=()):
        p = np.full((H, W), -1); g = np.full((H, W), -1)
        for i, (nm, (y0, y1)) in enumerate(parts.items()):
            p[y0:y1, 10:50] = 0; g[y0:y1, 10:50] = pid[nm]
        for nm, (y0, y1) in hide: p[y0:y1, 10:50] = -1; g[y0:y1, 10:50] = -1
        return p, g
    parts = {"얼굴": (0, 15), "몸통": (15, 40), "다리": (40, 70), "발": (70, 78)}
    B = pic(parts); A_same = pic(parts); A_hid = pic(parts, [("다리", (40, 70)), ("발", (70, 78))])
    s0, s1, s2 = stats(A_same, B), stats(A_same, B), stats(A_hid, B)
    r, rows = compare(s0, s1, crit, main); must(r, "같은 그림끼리는 일치")
    r, rows = compare(s0, s2, crit, main); must(not r and len(rows[0]["어긋난부위"]) == 2, f"다리·발이 가려진 쪽과 안 가려진 쪽은 불일치(어긋난 부위 {len(rows[0]['어긋난부위'])}개)")
    A_off = pic(parts, [("발", (70, 78))]); r, rows = compare(s0, stats(A_off, B), crit, main); must(r, "발 하나만 가림 판정이 다르면 허용 부위 수(1) 안이라 통과")
    must(level(10, 10, 40) == "작음" and level(100, 100, 40) == "안가림" and level(100, 0, 40) == "완전가림" and level(100, 50, 40) == "일부가림", "판정 4단계")
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as td:
        rd, bd = os.path.join(td, "r"), os.path.join(td, "b"); os.makedirs(rd); os.makedirs(bd)
        def save(path, pg):
            p, g = pg; a = np.zeros((H, W, 3), np.uint8); a[..., 0] = np.where(p >= 0, p + 1, 0); a[..., 1] = np.where(p >= 0, g + 1, 0); Image.fromarray(a).save(path)
        for d in (rd, bd): save(os.path.join(d, "c_배우A.png"), A_same); save(os.path.join(d, "c_배우B.png"), B)
        # 뼈 색: 10종 이상
        bp = np.full((H, W), -1); bg = np.full((H, W), -1)
        for i in range(12): bp[i * 6:(i + 1) * 6, 10:50] = 0; bg[i * 6:(i + 1) * 6, 10:50] = i
        save(os.path.join(rd, "c_배우뼈.png"), (bp, bg))
        # 조종 세트 묶기: 가짜 B·뼈색·깊이 → 윤곽·깊이8·제어.json
        import set_build as SB
        dd = np.zeros((H, W), np.uint16); dd[10:70, 10:50] = 30000; Image.fromarray(dd).save(os.path.join(rd, "c_배우깊이.png"))
        man = SB.rig_controls("c", rd)
        must(man and all(os.path.exists(os.path.join(rd, f)) for f in ("c_배우윤곽.png", "c_배우깊이8.png", "c_배우제어.json")) and 0.01 < man["선화소비율"] < 0.35 and man["그림"]["뼈색(C)"] == "c_배우뼈.png", f"조종 세트(뼈색·깊이·윤곽) 한 묶음: 선 {man and man['선화소비율']}, 인형 {man and man['인형화소비율']}")
        must(SB.rig_controls("없는컷", rd) is None, "재료 그림이 없으면 조종 세트를 만들지 않음")
        meas = {"사람": [{"번호": 0, "누구": "sae", "뼈수": 22, "뼈위치오차_m": 0.0001, "발바닥오차_m": 0.002, "받침면_m": 0.0, "등신_실측": 4.49, "등신_설정": 4.5, "자세": "서기", "머리높이_m": 0.35, "키_m": 1.58, "키_설정": 1.58, "기록": {}}]}
        json.dump(meas, open(os.path.join(rd, "c_배우뼈대.json"), "w", encoding="utf-8"))
        res = evaluate(rd, bd, "c", RC.default_map()); must(res["통과"], "정상 자료는 합격: " + ",".join(res["실패"]))
        meas["사람"][0]["뼈수"] = 20; meas["사람"][0]["발바닥오차_m"] = 0.05; json.dump(meas, open(os.path.join(rd, "c_배우뼈대.json"), "w", encoding="utf-8"))
        res = evaluate(rd, bd, "c", RC.default_map()); must(not res["통과"] and any("뼈 수" in x for x in res["실패"]) and any("발바닥" in x for x in res["실패"]), "뼈 수·발바닥이 틀리면 불합격: " + ",".join(res["실패"]))
        os.remove(os.path.join(rd, "c_배우뼈대.json")); res = evaluate(rd, bd, "c", RC.default_map()); must(not res["통과"] and "뼈대 잰 값 파일" in res["실패"], "잰 값이 없으면(뼈대 인형이 안 세워짐) 불합격")
        must(os.path.exists(bone_view(os.path.join(rd, "c_배우뼈.png"), os.path.join(rd, "v.png"))), "뼈 색 보기 그림 만듦")
    print("합격 판정 자체검사:", "통과" if ok else "실패"); return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    mp, _ = RC.load_map(a[4] if len(a) > 4 else None); r = evaluate(a[1], a[2] if os.path.isdir(a[2]) else None, a[3], mp)
    print(json.dumps({"통과": r["통과"], "실패": r["실패"]}, ensure_ascii=False)); sys.exit(0 if r["통과"] else 1)
