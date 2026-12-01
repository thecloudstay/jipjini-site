# -*- coding: utf-8 -*-
r"""움직임 시험(2026-12-02 감독 지시 기록\시험_움직임_지시.md) — 3D 인형이 움직이는 컷 한 개를 2D 그림체로 바꾸는 방식 가늠.

  python 시험_움직임.py 찍기     ← 블렌더: 부동산앞 낮 k03f 컷 카메라(고정), 새신랑(sin)에 제자리점프(13_39) 24칸(초당 8장, 3초) — 칸마다 지도
  python 시험_움직임.py 지도     ← 칸마다 (가) 화면 전체 조건 지도 · (나) 인물만 조건 지도
  python 시험_움직임.py 주문     ← 주문\<회차>.json + 요청\5_시험_움직임_그리기.json (그림 줄, 본편 뒤·상비 앞)
  python 시험_움직임.py 묶기     ← 그려진 칸 → (나) 겹치기 · 영상 두 개(3칸 유지, 초당 24) · 떨림·시간 재기 → 잰값.json
기존 도구 파일은 고치지 않음(set_build 등은 가져다 부르기만). 그래픽 카드는 요청 줄 그림 프로그램만 씀.
"""
import json, os, shutil, subprocess, sys, time, glob

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE); sys.path.insert(0, CODE); sys.path.insert(0, HERE)
ART = r"D:\art_train"
OUT = os.path.join(ART, "결과", "시험_움직임")
MAPS = os.path.join(OUT, "지도")          # 블렌더가 찍은 원지도
COND = os.path.join(OUT, "조건")          # 그리기 조건 지도(가·나)
PLACE, T, PIC, EP = "부동산앞", "낮", "k03f", "s01L"
BVH, N, STEP = "13_39.bvh", 24, 15         # 120칸/초 기록 → 15칸마다 = 초당 8장
R = "시험움직임1202"
SEED = 53001
ACT_STYLE = "white background, simple background, retro artstyle, 1990s (style), cel animation, thick black outlines, flat color, round face, big round eyes"
FULL_STYLE = ("retro artstyle, 1990s (style), cel animation, thick black outlines, flat color, round face, big round eyes, "
              "a quiet street in front of a small real estate agency shop, bright daylight, pastel colors, full body, two people")
PEOPLE = ["sae", "rang"]                   # 컷그리기요청이 k03f 배우 층에 쓴 인물(sin → rang)
MOVE = "jumping, both arms up"


def _load(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d


def _dump(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def note(msg):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "진행.txt"), "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + msg + "\n")
    print(msg, flush=True)


def cid(i): return f"{PLACE}_컷{PIC}_m{i + 1:02d}"


def shoot():
    import set_build as B
    sp = os.path.join(ART, "세트", f"{EP}_{PLACE}.json"); S = B._load(sp)
    act = B._load(os.path.join(ART, "배치_동작", f"{EP}_{PLACE}.json"))
    base = next(s for s in act["장"] if s["id"] == PIC); c = S["컷카메라"][PIC]
    scenes, cams = [], []
    for i in range(N):
        s = json.loads(json.dumps(base)); s["id"] = f"{PIC}_m{i + 1:02d}"
        for p in s["인물"]:
            if p["누구"] == "sin": p["자세"] = {"동작파일": BVH, "칸": i * STEP}
        scenes.append(s)
        cams.append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [B.W0, B.H0], "id": cid(i),
                     "각도": f"컷 {PIC}", "컷": s["id"], "배치인물": [dict(p) for p in s["인물"]], "보는대상": list((base.get("카메라") or {}).get("보는대상") or [])})
    act_p = os.path.join(OUT, "배치_움직임.json"); _dump(act_p, {"설명": "움직임 시험 — k03f 를 24칸으로", "공통": act.get("공통"), "장": scenes})
    J = B.shoot_order(S, ["중간"], ["sae"], T); J["배우표시"] = ["sae"]; J["카메라"] = cams
    os.makedirs(MAPS, exist_ok=True); jp = os.path.join(MAPS, "촬영.json"); B._dump(jp, J)
    led = os.path.join(ART, "자산창고", "자산창고_대장.json"); t0 = time.time()
    r = B.shoot(sp, jp, MAPS, "블렌더", led if os.path.exists(led) else None, {"맵핑표": None, "배치": act_p})
    sec = round(time.time() - t0, 1)
    rec = _load(os.path.join(OUT, "잰값.json"), {}) or {}
    rec["블렌더"] = {"엔진": r.get("엔진"), "초": sec, "칸당초": round(sec / N, 2), "건너뛴컷": r.get("건너뛴컷"), "블렌더끝코드": r.get("블렌더끝코드")}
    _dump(os.path.join(OUT, "잰값.json"), rec); note(f"블렌더 찍기 끝 — {r.get('엔진')} {sec}초(칸당 {round(sec / N, 2)}초), 건너뜀 {len(r.get('건너뛴컷') or [])}")
    return 0 if r.get("엔진") == "블렌더" else 1


def grow(m, n):
    import numpy as np
    from PIL import Image, ImageFilter
    if n <= 0: return m
    im = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * n + 1)); return np.asarray(im) > 127


def maps():
    import numpy as np
    from PIL import Image
    os.makedirs(COND, exist_ok=True)
    I = lambda p, m=None: np.asarray(Image.open(p).convert(m) if m else Image.open(p))
    pres = [os.path.join(MAPS, cid(i)) for i in range(N)]
    # 깊이: 배경·인형 16비트를 같은 눈금으로 합쳐 모든 칸 같은 범위로 8비트(칸마다 범위가 바뀌면 그 자체가 떨림)
    allv = []
    for p in pres:
        bd = I(p + "_깊이.png").astype(np.float64); ad = I(p + "_배우깊이.png").astype(np.float64)
        allv += [bd[bd > 0].min(), bd.max(), ad[ad > 0].min() if (ad > 0).any() else bd.max(), ad.max()]
    lo, hi = min(allv), max(allv); info = {"깊이범위": [lo, hi], "칸": []}
    for i, p in enumerate(pres):
        A = I(p + "_배우A.png", "RGB"); vis = (A[..., 0] >= 1) & (A[..., 1] >= 1)
        bd = I(p + "_깊이.png").astype(np.float64); ad = I(p + "_배우깊이.png").astype(np.float64)
        d = np.where(vis & (ad > 0), ad, bd); d8 = np.clip((d - lo) / (hi - lo) * 234 + 20, 0, 255).astype(np.uint8)
        d8[d == 0] = 0
        be = I(p + "_윤곽.png", "L"); ae = I(p + "_배우윤곽.png", "L")
        e = be.copy(); e[grow(vis, 1)] = 0; e = np.maximum(e, ae)
        cel = I(p + "_셀.png", "RGB").copy(); cel[vis] = (200, 196, 190)
        n = f"m{i + 1:02d}"
        Image.fromarray(np.dstack([d8] * 3)).save(os.path.join(COND, f"가_{n}_깊이8.png")); Image.fromarray(e).save(os.path.join(COND, f"가_{n}_윤곽.png"))
        Image.fromarray(cel).save(os.path.join(COND, f"가_{n}_셀.png"))
        shutil.copyfile(p + "_배우깊이8.png", os.path.join(COND, f"나_{n}_깊이8.png")); shutil.copyfile(p + "_배우윤곽.png", os.path.join(COND, f"나_{n}_윤곽.png"))
        Image.fromarray((grow(vis, 4) * 255).astype(np.uint8)).save(os.path.join(COND, f"나_{n}_가림.png"))
        info["칸"].append({"칸": n, "인형비율": round(float(vis.mean()), 4)})
    # 배경 한 장(나): 첫 칸 배경 지도(블렌더가 인형 세우기 전에 찍은 셀·깊이·윤곽 — 인형 없음)
    for s in ("_셀.png", "_깊이8.png", "_윤곽.png"): shutil.copyfile(pres[0] + s, os.path.join(COND, "나_배경" + s))
    _dump(os.path.join(COND, "지도정보.json"), info); note(f"조건 지도 {N}칸 × (가·나) 만듦 — 인형비율 {info['칸'][0]['인형비율']}~{info['칸'][-1]['인형비율']}")
    return 0


def rel(p): return os.path.relpath(p, ART).replace(os.sep, "/")


def orders():
    import set_build as SB
    out = []
    bg = {"id": f"{R}-나-배경", "종류": "배경", "단계": "완성", "씨앗": 52001, "배경": "꽉 채움", "인물": [], "걸음": 20, "장면": "움직임 시험 (나) 배경 한 장", "학습파일": [],
          "크기": [1152, 864], "지시어_추가": "Keep every object exactly where it is in the base image; only repaint it as hand-painted poster color with brush texture.",
          "색밑그림": {"그림": rel(os.path.join(COND, "나_배경_셀.png")), "세기": 0.35},
          "깊이": {"그림": rel(os.path.join(COND, "나_배경_깊이8.png")), "세기": 0.7, "끝": 0.8}, "윤곽": {"그림": rel(os.path.join(COND, "나_배경_윤곽.png")), "세기": 0.5, "끝": 0.6},
          "먼저": False, "쓰는곳": "움직임 시험(가능 여부 타진)",
          "공통": getattr(SB, "STYLE", None) or "scenery, no humans, retro artstyle, 1990s (style), cel animation, flat color",
          "빼는말_통째": getattr(SB, "NEG", None) or "lowres, people, person, human, character, photo, 3d render"}
    rp = glob.glob(os.path.join(ART, "결과", "s01L_세트일괄1201_211127", "완성", "s01L_세트부동산앞낮-부동산앞_가까이-칠50.png"))
    if rp: bg["참고들"] = [{"그림": rp[0], "방식": "전신", "세기": 0.3, "끝": 0.6}]
    out.append(bg)
    for i in range(N):
        n = f"m{i + 1:02d}"
        a = {"id": f"{R}-가-{n}", "종류": "인물", "단계": "완성", "씨앗": SEED, "인물": PEOPLE, "자세": "없음", "인원": 2, "구도_꼬리표": "1girl, 1boy, 2 people",
             "배경": "꽉 채움", "공통": FULL_STYLE, "등신검사": False, "크기": [1152, 864], "몸짓_꼬리표": MOVE,
             "장면": f"움직임 시험 (가) 통째 칸 {n}", "색밑그림": {"그림": rel(os.path.join(COND, f"가_{n}_셀.png")), "세기": 0.8},
             "깊이": {"그림": rel(os.path.join(COND, f"가_{n}_깊이8.png")), "세기": 0.7, "끝": 0.8}, "윤곽": {"그림": rel(os.path.join(COND, f"가_{n}_윤곽.png")), "세기": 0.6, "끝": 0.7},
             "먼저": False, "쓰는곳": "움직임 시험(가능 여부 타진)"}
        b = {"id": f"{R}-나-{n}", "종류": "인물층", "단계": "완성", "씨앗": SEED, "인물": PEOPLE, "자세": "없음", "인원": 2, "구도_꼬리표": "1girl, 1boy, 2 people",
             "배경": "흰 바탕", "공통": ACT_STYLE, "등신검사": False, "크기": [1152, 864], "몸짓_꼬리표": MOVE,
             "장면": f"움직임 시험 (나) 인물 층 칸 {n}",
             "깊이": {"그림": rel(os.path.join(COND, f"나_{n}_깊이8.png")), "세기": 0.7, "끝": 0.8}, "윤곽": {"그림": rel(os.path.join(COND, f"나_{n}_윤곽.png")), "세기": 0.6, "끝": 0.7},
             "먼저": False, "쓰는곳": "움직임 시험(가능 여부 타진)"}
        out += [a, b]
    _dump(os.path.join(ART, "주문", R + ".json"), {"회차": R, "설명": "움직임 시험(감독 지시 2026-12-02) — (가) 통째 24칸 · (나) 배경 1장 + 인물 층 24칸", "주문": out})
    rq = os.path.join(ART, "요청"); p = os.path.join(rq, "5_시험_움직임_그리기.json"); tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump({"작업": "그리기", "회차": R, "단계": "완성"}, f, ensure_ascii=False)
    os.replace(tmp, p); note(f"주문 {len(out)}장(회차 {R}) · 요청 5_시험_움직임_그리기 넣음"); return 0


def done_dir(): return os.path.join(ART, "결과", R, "완성")


def bundle():
    import numpy as np
    from PIL import Image
    D = done_dir(); fr = os.path.join(OUT, "칸"); os.makedirs(fr, exist_ok=True)
    I = lambda p, m="RGB": np.asarray(Image.open(p).convert(m))
    bgp = os.path.join(D, f"{R}-나-배경.png"); bg = I(bgp).astype(np.float64) if os.path.exists(bgp) else None
    got = {"가": [], "나": []}
    for i in range(N):
        n = f"m{i + 1:02d}"; pa = os.path.join(D, f"{R}-가-{n}.png"); pb = os.path.join(D, f"{R}-나-{n}.png")
        if os.path.exists(pa): shutil.copyfile(pa, os.path.join(fr, f"가_{n}.png")); got["가"].append(n)
        if os.path.exists(pb) and bg is not None:
            act = I(pb).astype(np.float64); m = I(os.path.join(COND, f"나_{n}_가림.png"), "L").astype(np.float64) / 255.0
            # 흰 바탕 걷어내기: 가림 안에서도 거의 흰 화소는 배경을 보임
            white = (act.min(axis=2) > 236).astype(np.float64); a = (m * (1 - white))[..., None]
            comp = act * a + bg * (1 - a); Image.fromarray(comp.astype(np.uint8)).save(os.path.join(fr, f"나_{n}.png"))
            rgba = np.dstack([act.astype(np.uint8), (a[..., 0] * 255).astype(np.uint8)]); Image.fromarray(rgba, "RGBA").save(os.path.join(fr, f"나_{n}_층.png"))
            got["나"].append(n)
    rec = _load(os.path.join(OUT, "잰값.json"), {}) or {}
    import layer_motion
    exe = layer_motion.ffmpeg_exe()
    for k in ("가", "나"):
        if not got[k]: continue
        lst = os.path.join(OUT, f"_{k}_목록.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for n in got[k]: f.write(f"file '{os.path.join(fr, f'{k}_{n}.png').replace(chr(92), '/')}'\nduration {3 / 24:.6f}\n")
            f.write(f"file '{os.path.join(fr, f'{k}_{got[k][-1]}.png').replace(chr(92), '/')}'\n")
        dst = os.path.join(OUT, f"움직임_{k}.mp4")
        r = subprocess.run([exe, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-r", "24", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", dst],
                           creationflags=0x08000000 if os.name == "nt" else 0)
        rec.setdefault("영상", {})[k] = {"파일": dst, "칸": len(got[k]), "결과": r.returncode}
        # 떨림: 앞뒤 칸 모두 인형이 없는(가림 둘레 12화소 밖) 배경 자리의 화소 차 평균(0~255)
        diffs = []
        for j in range(1, len(got[k])):
            n0, n1 = got[k][j - 1], got[k][j]
            m = grow(I(os.path.join(COND, f"나_{n0}_가림.png"), "L") > 127, 12) | grow(I(os.path.join(COND, f"나_{n1}_가림.png"), "L") > 127, 12)
            x0 = I(os.path.join(fr, f"{k}_{n0}.png")).astype(np.float64); x1 = I(os.path.join(fr, f"{k}_{n1}.png")).astype(np.float64)
            diffs.append(round(float(np.abs(x0 - x1)[~m].mean()), 2))
        rec.setdefault("떨림", {})[k] = {"평균": round(float(np.mean(diffs)), 2) if diffs else None, "칸별": diffs}
    # 그리는 초: 결과 json 의 기록(있으면) 또는 파일 시각 차
    for k in ("가", "나"):
        ts = sorted(os.path.getmtime(os.path.join(D, f"{R}-{k}-{n}.png")) for n in got[k])
        sec = [round(ts[j] - ts[j - 1], 1) for j in range(1, len(ts))]
        rec.setdefault("그리기", {})[k] = {"장": len(got[k]), "파일시각간격_초": sec}
    allp = sorted((os.path.getmtime(p), os.path.basename(p)) for p in glob.glob(os.path.join(D, f"{R}-*.png")))
    if len(allp) > 1: rec["그리기"]["전체"] = {"장": len(allp), "첫끝초": round(allp[-1][0] - allp[0][0], 1), "칸당초": round((allp[-1][0] - allp[0][0]) / (len(allp) - 1), 1)}
    # 비교판(한눈에)
    try:
        W, H = 288, 216; sel = [n for n in got["가"] if n in got["나"]][::3]
        sheet = Image.new("RGB", (W * len(sel), H * 3), "white")
        for x, n in enumerate(sel):
            sheet.paste(Image.open(os.path.join(MAPS, cid(int(n[1:]) - 1) + "_배우깊이8.png")).convert("RGB").resize((W, H)), (x * W, 0))
            sheet.paste(Image.open(os.path.join(fr, f"가_{n}.png")).convert("RGB").resize((W, H)), (x * W, H))
            sheet.paste(Image.open(os.path.join(fr, f"나_{n}.png")).convert("RGB").resize((W, H)), (x * W, 2 * H))
        sheet.save(os.path.join(OUT, "비교판.jpg"), quality=88)
    except Exception as e: print("비교판 실패", e)
    _dump(os.path.join(OUT, "잰값.json"), rec); note(f"묶기 — 가 {len(got['가'])}칸 · 나 {len(got['나'])}칸, 떨림 " + json.dumps({k: v['평균'] for k, v in rec.get('떨림', {}).items()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    a = sys.argv[1:] or ["?"]
    f = {"찍기": shoot, "지도": maps, "주문": orders, "묶기": bundle}.get(a[0])
    if not f: print(__doc__); sys.exit(2)
    sys.exit(f())
