# -*- coding: utf-8 -*-
r"""1화 컷 카메라별 깊이 지도(2026-12-03 곁자원채우기) — 3060·그림 서버를 건드리지 않고 처리 장치로 찍는다.

  pythonw 깊이지도찍기.py [장소 ...] [--컷 k03a,k03b] [--출력 폴더] [--세트만] [--화 s01L]   (다른 화는 자산창고\깊이지도\<화>\)
     장소가 없으면 세트\s01L_*.json 중 「컷카메라」가 있는 장소 전부. --컷 은 그 컷 카메라만.
낸 것(출력 기본 D:\art_train\자산창고\깊이지도):
  <컷>.png          세트만 8비트 회색(가까울수록 밝게, 하늘 0, 바깥은 제곱근) — set_build.depth8 그대로(예전과 같음)
  <컷>_합침.png      세트 + 인물 깊이 8비트            ┐ 고침 2026-12-03 장면병렬공정 보충 2: 같은 블렌더 실행·같은 카메라에서
  <컷>_인물.png      인물만 깊이 8비트(바탕 0)          │ 연달아 찍음(세트만 1,250장·인물만 173장을 따로 돌리던 것을 한 번으로).
  <컷>_가림판.png    인물이 실제로 보이는 화소(흰 255)    ┘ 인형 계획이 없는 컷은 세트만.
  원본16\<컷>[ _합침|_인물].png  블렌더 16비트(0.5/거리)  ·  목록.json  컷 → 장소·시간대·카메라·세 장 여부·걸린 초
인형 계획: 입체\뼈대시험\<장소>_<시간>\전체\배우_뼈대.json(+배우_모양.json) — 그 장소 다른 시간대 것이라도 컷 이름이 맞으면 씀.
블렌더: 깊이지도찍기_bl.py(사이클스 CPU, 발광 깊이 재질 1표본). CUDA_VISIBLE_DEVICES=-1 · 창 없음 · 유휴 우선순위 · 처리 장치 2줄. 3060 안 씀.
지우지 않고 덮어쓴다.
"""
import argparse, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import set_build as B
import numpy as np
from PIL import Image

ART = B.ART; OUT0 = os.path.join(ART, "자산창고", "깊이지도")
NOWIN, IDLE = 0x08000000, 0x00000040
SKEL = os.path.join(ART, "입체", "뼈대시험")


def places(lst, ep="s01L"):
    if lst: return lst
    r = []
    for f in sorted(os.listdir(os.path.join(ART, "세트"))):
        if f.startswith(ep + "_") and f.endswith(".json"):
            S = B._load(os.path.join(ART, "세트", f))
            if S and S.get("컷카메라"): r.append(f[len(ep) + 1:-5])
    return r


def doll_plan(place, t):
    """(뼈대 계획 폴더, 접두) — 같은 시간대 먼저, 없으면 그 장소의 다른 시간대."""
    if not os.path.isdir(SKEL): return None
    cands = [f"{place}_{t}"] + sorted(d for d in os.listdir(SKEL) if d.startswith(place + "_") and d != f"{place}_{t}")
    for d in cands:
        p = os.path.join(SKEL, d, "전체")
        if os.path.exists(os.path.join(p, "배우_뼈대.json")) or os.path.exists(os.path.join(p, "배우_모양.json")):
            return {"뼈대": os.path.join(p, "배우_뼈대.json"), "모양": os.path.join(p, "배우_모양.json"), "접두": f"{place}_컷", "폴더": p}
    return None


def visible_mask(comb16, actor16):
    """인물이 보이는 화소: 인물만 깊이가 있고, 합침 깊이가 인물 깊이와 같음(앞을 가린 세트 없음). 0.5% 안 차이는 같음."""
    a = actor16.astype(np.float64); c = comb16.astype(np.float64)
    m = (a > 0) & (np.abs(c - a) <= np.maximum(0.005 * a, 2.0))
    return (m * 255).astype(np.uint8)


def one(place, lst, out, only=None, set_only=False, ep="s01L"):
    sp = os.path.join(ART, "세트", f"{ep}_{place}.json"); S = B._load(sp)
    t = (S.get("시간대") or ["낮"])[0]
    J = B.shoot_order(S, t=t); J["카메라"] = []
    for k, c in sorted((S.get("컷카메라") or {}).items()):
        if "자리" not in c or (only and k not in only): continue
        J["카메라"].append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0,
                          "화면": [B.W0, B.H0], "id": k, "각도": f"컷 {k}", **({"열림": c["열림"]} if c.get("열림") else {})})
    if not J["카메라"]: return 0, 0, 0.0, None
    plan = None if set_only else doll_plan(place, t)
    if plan: J["인형"] = plan
    wd = os.path.join(out, "_작업", place); os.makedirs(wd, exist_ok=True)
    jp = os.path.join(wd, "촬영.json"); B._dump(jp, J)
    led = os.path.join(ART, "자산창고", "자산창고_대장.json")
    cmd = [B.blender_exe(), "-b", "--factory-startup", "--disable-autoexec", "-t", "2", "-P", os.path.join(HERE, "깊이지도찍기_bl.py"),
           "--", sp, jp, wd] + ([led] if os.path.exists(led) else [])
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", JJ_THREADS="2", PYTHONIOENCODING="utf-8")
    dev_add, dev_txt = 장치환경(DEV[0]); env.update(dev_add)
    t0 = time.time()
    with open(os.path.join(wd, "블렌더출력.txt"), "w", encoding="utf-8", errors="replace") as lf:
        code = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, creationflags=NOWIN | IDLE, timeout=3600).returncode
    if code != 0 and dev_add:   # 1050 에서 실패하면 처리 장치로 한 번 더(예전 길)
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1", JJ_THREADS="2", PYTHONIOENCODING="utf-8"); dev_txt += " → 실패, 처리 장치로 다시"
        with open(os.path.join(wd, "블렌더출력.txt"), "a", encoding="utf-8", errors="replace") as lf:
            code = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, creationflags=NOWIN | IDLE, timeout=3600).returncode
    USED[place] = dev_txt
    blrec = {x["id"]: x for x in (B._load(os.path.join(wd, "깊이_기록.json")) or {}).get("찍은것", [])}
    od = bool(S["방"].get("야외")); n = 0; raw_dir = os.path.join(out, "원본16"); os.makedirs(raw_dir, exist_ok=True)
    for c in J["카메라"]:
        k = c["id"]; p = os.path.join(wd, f"{k}_깊이.png")
        if not os.path.exists(p): lst[k] = {"장소": place, "상태": "실패", "코드": code}; continue
        raw = np.asarray(Image.open(p)); Image.fromarray(B.depth8(raw, od)).save(os.path.join(out, k + ".png"))
        shutil.copyfile(p, os.path.join(raw_dir, k + ".png"))
        v = raw.astype(np.float64)
        e = {"장소": place, "시간대": t, "야외": od, "상태": "됨", "크기": [int(raw.shape[1]), int(raw.shape[0])],
             "맞은화소비": round(float((v > 0).mean()), 3), "값종류": int(len(np.unique(B.depth8(raw, od)))),
             "카메라": {x: c[x] for x in ("자리", "보는점", "세로화각", "기울기")}, "세장": False}
        pc, pa = os.path.join(wd, f"{k}_합침깊이.png"), os.path.join(wd, f"{k}_배우깊이.png")
        if os.path.exists(pc) and os.path.exists(pa) and os.path.getmtime(pc) >= t0:
            rc, ra = np.asarray(Image.open(pc)), np.asarray(Image.open(pa))
            Image.fromarray(B.depth8(rc, od)).save(os.path.join(out, k + "_합침.png"))
            Image.fromarray(B.depth8(ra)).save(os.path.join(out, k + "_인물.png"))
            vm = visible_mask(rc, ra); Image.fromarray(vm).save(os.path.join(out, k + "_가림판.png"))
            shutil.copyfile(pc, os.path.join(raw_dir, k + "_합침.png")); shutil.copyfile(pa, os.path.join(raw_dir, k + "_인물.png"))
            am = ra > 0
            e.update(세장=True, 인물화소비=round(float(am.mean()), 4),
                     인물보임비=round(float((vm > 0).sum() / max(1, am.sum())), 3),   # 1 = 가림 없음
                     합침다름화소비=round(float((rc != raw).mean()), 4), 인형계획=plan["폴더"] if plan else None)
            # 사람별 인물 깊이(두 사람 이상, 같은 실행) → <컷>_인물_<누구>.png — 주문이 일부 인물만 그릴 때(k05b = sin 만) 이것을 씀
            who = {}
            for f in os.listdir(wd):
                if f.startswith(k + "_배우깊이_") and f.endswith(".png") and os.path.getmtime(os.path.join(wd, f)) >= t0:
                    w = f[len(k + "_배우깊이_"):-4]; rw = np.asarray(Image.open(os.path.join(wd, f)))
                    Image.fromarray(B.depth8(rw)).save(os.path.join(out, f"{k}_인물_{w}.png")); shutil.copyfile(os.path.join(wd, f), os.path.join(raw_dir, f"{k}_인물_{w}.png"))
                    who[w] = round(float((rw > 0).mean()), 4)
            if who: e["사람별"] = who
        br = blrec.get(k) or {}
        e["찍은초"] = {x: br.get(x) for x in ("세트초", "인형초", "초", "인형수", "경고", "인형실패") if br.get(x) is not None}
        lst[k] = e; n += 1
    bl = B._load(os.path.join(wd, "깊이_기록.json")) or {}
    return code, n, round(time.time() - t0, 1), {"불러오기초": bl.get("불러오기초"), "인형계획": bl.get("인형계획"), "장치": USED.get(place)}


# 고침 2026-12-03 추가개선진단(가): 사이클스 쿠다로 1050 에서 찍는다(3060 안 씀). 같은 방 9카메라 27장 실측 —
#   처리 장치 22.6초·처리장치시간 25.7초 → 1050 16.8초·16.1초, 깊이 값 같음(64 넘게 다른 화소 0), 1050 메모리 최대 629MB.
#   블렌더 4.2 사이클스는 자체 쿠다 커널(sm_61 포함)이라 파이토치 cu130 의 sm_61 미지원과 무관. 1050 이 없거나 바쁘면(라마 잠금·남은 메모리 부족) 처리 장치.
DEV = ["자동"]; USED = {}
NEED_1050_MB = 900


def 장치환경(want):
    """want: 자동 | 1050 | cpu → (환경 덧붙임 dict — 비면 처리 장치, 장치 글)."""
    if want == "cpu": return {}, "처리 장치(지정)"
    try:
        sys.path.insert(0, CODE); import second_lane as L2
        env, txt, _ = L2.device_for("1050", NEED_1050_MB, L2.parse_smi(L2.smi_text()))
    except Exception as e:
        return {}, f"처리 장치(1050 고르기 실패 {str(e)[:80]})"
    if env.get("JJ_DEVICE") != "cuda": return {}, txt
    return {"CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": env["CUDA_VISIBLE_DEVICES"], "JJ_CYCLES_DEVICE": "CUDA"}, txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("장소", nargs="*"); ap.add_argument("--컷"); ap.add_argument("--출력", default=OUT0); ap.add_argument("--세트만", action="store_true"); ap.add_argument("--화", default="s01L")
    ap.add_argument("--장치", default="자동", choices=["자동", "1050", "cpu"])
    x = ap.parse_args(); DEV[0] = x.장치
    out = x.출력 if (x.출력 != OUT0 or x.화 == "s01L") else os.path.join(OUT0, x.화)   # 다른 화는 컷 이름이 겹치므로 하위 폴더
    os.makedirs(out, exist_ok=True); lp = os.path.join(out, "목록.json")
    lst = B._load(lp) or {}
    lst = {k: v for k, v in lst.items() if not k.startswith("_")}
    only = set(x.컷.split(",")) if x.컷 else None
    runs = []
    for pl in places(x.장소, x.화):
        code, n, sec, info = one(pl, lst, out, only, x.세트만, x.화)
        if not n and code == 0 and info is None: continue
        runs.append({"장소": pl, "코드": code, "장": n, "초": sec, **(info or {})})
        B._dump(lp, dict(lst, _찍기=runs, _때=time.strftime("%Y-%m-%d %H:%M:%S")))
    print(json.dumps(runs, ensure_ascii=False))


if __name__ == "__main__":
    main()
