# -*- coding: utf-8 -*-
r"""인물 전용 학습 파일 만들기 — 그리기 → 자동 고르기 → 학습을 한 번에(사람 손 없이).

2026-11-30 대표 「학습파일 스스로 지정해서 만들어」: 지시어·참고 그림만으로는 옷·신발·소품이 그림마다 조금씩 달라짐(판14).
업계 표준대로 인물마다 전용 학습 파일을 만든다.

  python char_lora.py sae        (미술팀 요청 {"작업": "인물학습", "인물": "sae"})

 1. 그리기  : 지금 규격(4.5등신 뼈대 6종 × 표정 × 보는 방향)으로 40장 — 결과\인물학습_<id>\완성\
 2. 고르기  : 꼬리표 검사(필수 꼬리표 있음·금지 꼬리표 없음) + 기준 그림과 색 톤 거리 → 상위 20장(자세 한 가지에 최대 5장)
              골라 낸 묶음 그림을 학습자료_인물\<id>_고른묶음.png 로 남김(대표 확인용)
 3. 설명 글 : 「<id>char」 + 꼬리표. 인물 고유 특징(머리·눈·눈썹·옷·신발)은 설명 글에서 빼서 부름말 하나에 배게 함(업계 기본)
 4. 학습    : train_style.py 를 인물 자료·이름으로 돌림 → 학습\인물_<id>_판YYYYMMDD.safetensors (2바퀴마다 중간 판)
"""
import json, os, random, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = r"D:\art_train"
POSES = ["자세/서기_45.png", "자세/앉기_45.png", "자세/차마시기_45.png", "자세/손흔들기_45.png", "자세/옆걷기_45.png", "자세/달리기_45.png",
         # 동작 기록(카네기멜런대)에서 바꾼 4.5등신 뼈대 — 움직임이 큰 자세도 배우게
         "자세/동작/발차기_옆/05.png", "자세/동작/앞으로뛰기_옆/04.png", "자세/동작/주먹지르기_정면/03.png", "자세/동작/비질_정면/02.png"]
POSE_TXT = {"자세/서기_45.png": "standing", "자세/앉기_45.png": "sitting on chair", "자세/차마시기_45.png": "sitting on chair, holding teacup",
            "자세/손흔들기_45.png": "standing, waving", "자세/옆걷기_45.png": "walking, from side", "자세/달리기_45.png": "running, from side",
            "자세/동작/발차기_옆/05.png": "kicking, from side", "자세/동작/앞으로뛰기_옆/04.png": "jumping, from side",
            "자세/동작/주먹지르기_정면/03.png": "punching", "자세/동작/비질_정면/02.png": "holding broom, sweeping"}
VIEWS = ["", "three quarter view", "looking to the side"]
TRAIT_WORDS = ("hair", "bangs", "bob", "eyes", "eyebrows", "sweater", "turtleneck", "sleeves", "pants", "slippers", "knit", "cable")

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def draw(pid, n=40):
    import painter
    P = painter.person(pid); exps = list((P.get("표정") or {"기본": ""}).keys())
    rng = random.Random(7); orders = []
    for i in range(n):
        pose = POSES[i % len(POSES)]; ex = exps[i % len(exps)]
        view = VIEWS[(i // len(POSES)) % len(VIEWS)] if "from side" not in POSE_TXT[pose] else ""
        orders.append({"종류": "학습자료", "단계": "완성", "씨앗": 30001 + i, "배경": "흰 바탕", "id": f"{pid}-{i:02d}",
                       "인물": [pid], "장면": f"{pid} 학습자료 {i}", "구도": "전신", "제어종류": "openpose",
                       **({} if pose.endswith("서기_45.png") else {"자세": pose}),   # 서기 자리는 감정에 맞는 연기 자세를 painter 가 고름
                       "표정": ex, "지시어_추가": ", ".join(x for x in (POSE_TXT[pose], view) if x)})
    rn = "인물학습_" + pid
    json.dump(orders, open(os.path.join(ART, "주문", rn + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("그리기 시작", n, "장")
    painter.paint(rn, "완성")
    return os.path.join(ART, "결과", rn, "완성")

def pick(pid, src, k=20):
    import numpy as np, tagger, painter
    from PIL import Image
    P = painter.person(pid)
    need = [t.replace("_", " ") for t in P.get("필수꼬리표", [])]
    ban = [t.replace("_", " ") for t in P.get("금지꼬리표", [])]
    refp = os.path.join(ART, "규격서", "인물", pid + "_기준.png")
    def tone(path):
        a = np.asarray(Image.open(path).convert("RGB").resize((208, 304))).reshape(-1, 3).astype(float)
        a = a[(a.mean(1) > 60) & (a.min(1) < 235)]
        return painter._lab(a[::3]).mean(0)
    rt = tone(refp) if os.path.exists(refp) else None
    rows = []
    for f in sorted(os.listdir(src)):
        if not f.endswith(".png"): continue
        p = os.path.join(src, f)
        t, rate = tagger.tags(p)
        tl = {x.replace("_", " ") for x in t}
        hit = sum(1 for x in need if any(x in y for y in tl)); bad = sum(1 for x in ban if x in tl)
        dist = float(np.sqrt(((tone(p) - rt) ** 2).sum())) if rt is not None else 0.0
        score = hit * 10 - bad * 15 - dist - (30 if rate not in ("general", "") else 0)
        o = json.load(open(p[:-4] + ".json", encoding="utf-8")).get("주문", {})
        rows.append((score, f, o.get("자세", ""), t, hit, bad, round(dist, 1)))
    rows.sort(key=lambda r: -r[0])
    chosen, per = [], {}
    for r in rows:
        if per.get(r[2], 0) >= 5: continue
        chosen.append(r); per[r[2]] = per.get(r[2], 0) + 1
        if len(chosen) >= k: break
    return chosen, rows

def build(pid, src, chosen):
    d = os.path.join(ART, "학습자료_인물", pid, f"10_{pid}char")
    if os.path.exists(d): shutil.rmtree(d)
    os.makedirs(d)
    for sc, f, pose, t, *_ in chosen:
        shutil.copy(os.path.join(src, f), os.path.join(d, f))
        cap = [x for x in t if not any(w in x for w in TRAIT_WORDS)]
        open(os.path.join(d, f[:-4] + ".txt"), "w", encoding="utf-8").write(f"{pid}char, " + ", ".join(cap))
    # 대표 확인용 묶음 그림
    from PIL import Image
    ims = [Image.open(os.path.join(src, r[1])).convert("RGB").resize((208, 304)) for r in chosen]
    cols = 10; sheet = Image.new("RGB", (208 * cols, 304 * ((len(ims) + cols - 1) // cols)), "white")
    for i, im in enumerate(ims): sheet.paste(im, ((i % cols) * 208, (i // cols) * 304))
    sheet.save(os.path.join(ART, "학습자료_인물", pid + "_고른묶음.png"))
    return os.path.dirname(d)

def train(pid, data):
    env = dict(os.environ, JJ_DATA=data, JJ_NAME=f"인물_{pid}_판" + time.strftime("%Y%m%d"), JJ_EPOCHS="10")
    py = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
    return subprocess.call([py, "-u", os.path.join(ART, "train_style.py")], env=env)

if __name__ == "__main__":
    pid = sys.argv[1] if len(sys.argv) > 1 else "sae"
    src = draw(pid)
    chosen, rows = pick(pid, src)
    log("고름", len(chosen), "/", len(rows))
    for r in rows: log(("  ●" if r in chosen else "   "), r[1], "점수", round(r[0], 1), "필수", r[4], "금지", r[5], "색거리", r[6])
    data = build(pid, src, chosen)
    log("학습 자료", data)
    import comfy
    try: comfy._req("/free", {"unload_models": True, "free_memory": True})
    except Exception: pass
    rc = train(pid, data)
    log("학습 끝", rc)
