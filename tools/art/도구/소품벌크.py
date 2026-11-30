# -*- coding: utf-8 -*-
r"""소품·동물 그림체 학습을 한 줄로 — 자료 생성 → 오려 내기 → 자동 고르기·꼬리표 → 학습 → 전후 비교 (2026-11-30 대표 「벌크로, 하나씩 말고」)

  {"작업": "실행", "파일": "소품벌크", "인자": ["전체"]}                         ← 처음 한 판(60종 × 3각도 = 180장)
  {"작업": "실행", "파일": "소품벌크", "인자": ["이어학습", "소품자료2_화그림"]}   ← 종류를 늘릴 때(새 주문 + 옛 자료 30% 섞어 기존 파일에 이어서)
  단계 하나만: 생성 | 오려내기 | 고르기 | 학습 | 비교

- 창 없이 돈다(미술팀 요청 처리기가 띄움). 기록: D:\art_train\학습\소품벌크_기록.txt · 진행: 학습\소품벌크_진행.json
- 끊기면 「전체」를 다시 넣으면 끝난 단계는 건너뛰고, 생성은 이미 그린 장을 건너뛰어 실패 장만 다시 그림.
- 그래픽 카드를 다른 계산이 쓰고 있으면 끝날 때까지 기다림(train_style.wait_gpu). 학습 동안 집지니 예약 작업은 쉼(train_style 게임 모드).
- 학습 파일 이름은 「소품_판YYYYMMDD_HHMM」 — painter 가 「소품」으로 시작하는 파일에 부름말 jjprop 을 붙임.
이 저장소 쪽에서: python 소품벌크.py 주문 <묶음 폴더>  → 주문 파일(소품자료_화그림.json)만 만든다.
"""
import glob, json, os, random, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE); sys.path.insert(0, HERE)
ART = r"D:\art_train"
EPY = r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe"
NOWIN = 0x08000000 if os.name == "nt" else 0
RN = "소품자료_화그림"
PROG = os.path.join(ART, "학습", "소품벌크_진행.json")
ANGLE_TAG = {"front view": "front view", "three-quarter view, seen from slightly above": "from above", "side view": "from side",
             "standing on all fours, side view": "standing, from side", "sitting, three-quarter view": "sitting",
             "lying down, curled up, seen from slightly above": "lying, from above", "perched, side view": "from side",
             "hopping on the ground, three-quarter view": "standing", "flying with wings spread": "flying, spread wings"}

PROMPT = ("Do not draw any person, and do not draw the girl from <image2>: use <image2> only as the reference for the art style. "
          "Draw {what}, {view}, alone and centered, filling about 60% of the picture, as a prop drawing made for a hand-painted 1990s TV cel animation, "
          "in exactly the same line quality, line color, coloring and shading as <image2>: hand-inked outlines that are slightly uneven, "
          "flat cel colors with a single hard-edged shadow tone on the object itself, pale slightly faded pastel colors, "
          "simple shapes with a few honest details, no gradients, no airbrushed shading, no glossy shine. "
          "It must not look like a sticker, an icon, clip art or a vector illustration: no white sticker border, no outline glow, no cute face on the object. "
          "No floor, no ground shadow, no text or letters anywhere.")

def log(*a):
    s = time.strftime("%H:%M:%S") + " " + " ".join(str(x) for x in a)
    print(s, flush=True)
    try:
        with open(os.path.join(ART, "학습", "소품벌크_기록.txt"), "a", encoding="utf-8") as f: f.write(s + "\n")
    except Exception: pass

def make_order(list_path=None, seed0=41001):
    L = json.load(open(list_path or os.path.join(CODE, "소품목록.json"), encoding="utf-8"))["대상"]
    items = []
    for t in L:
        for j, v in enumerate(t["각도"]):
            what = t["묘사"] + (" (an animal, drawn with the same simple cel style)" if t.get("동물") else "")
            items.append({"id": f"p{t['번호']:02d}_{t['키']}_{j + 1}", "인물": "소품", "흰캔버스": [1024, 1024], "씨앗": seed0 + t["번호"] * 10 + j,
                          "지시문": PROMPT.format(what=what, view=v), "키": t["키"], "갈래": t["갈래"], "꼬리표": t["꼬리표"],
                          "각도태그": ANGLE_TAG.get(v, ""), "동물": bool(t.get("동물")), "비고": f"{t['갈래']} · {t['이름']} · {v}"})
    return {"화": "소품", "기준만": False, "기준다시": [], "변형끔": True, "레트로끔": True, "읽기크기": 0, "인물축소": 512, "걸음": 4,
            "비고": f"소품·동물 학습 자료 {len(items)}장(1024×1024, 큐원 2.1 흰캔버스 4걸음). 둘째 그림 = 새댁 기준 그림(그림체 참고만). "
                    "소품벌크.py 가 그린 뒤 자동으로 고르고 꼬리표를 달아 학습까지 이어 감.", "그림": items}

def state():
    try: return json.load(open(PROG, encoding="utf-8"))
    except Exception: return {}

def save_state(s):
    os.makedirs(os.path.dirname(PROG), exist_ok=True); json.dump(s, open(PROG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def call(args, label, env=None):
    t = time.time(); log("▶", label, " ".join(os.path.basename(a) for a in args[1:4]))
    lf = os.path.join(ART, "학습", "소품벌크_기록.txt")
    with open(lf, "a", encoding="utf-8", errors="replace") as f:
        rc = subprocess.call(args, cwd=CODE, stdout=f, stderr=subprocess.STDOUT, creationflags=NOWIN,
                             env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", **(env or {})))
    log("◀", label, "돌려준 값", rc, f"{(time.time() - t) / 60:.0f}분"); return rc

def wait_gpu():
    try:
        sys.path.insert(0, ART); import train_style
        m = train_style.wait_gpu(); log("카드 기다린 분:", m)
    except Exception as e: log("카드 확인 건너뜀:", e)

def free_comfy():
    try: import comfy; comfy._req("/free", {"unload_models": True, "free_memory": True}); log("그림 프로그램 메모리 비움")
    except Exception: pass

def gen(rn):
    """큐원 흰캔버스로 그림. 빠진 장이 있으면 한 번 더(이미 그린 장은 건너뛰므로 실패 장만 다시)."""
    order = json.load(open(os.path.join(ART, "주문", rn + ".json"), encoding="utf-8"))
    out = os.path.join(ART, "결과", rn + "_평가용", "완성")
    for k in range(2):
        wait_gpu(); call([EPY, "-u", os.path.join(CODE, "qwen_edit.py"), rn], f"생성 {k + 1}회째")
        miss = [g["id"] for g in order["그림"] if not os.path.exists(os.path.join(out, g["id"] + ".png"))]
        log(f"생성: {len(order['그림']) - len(miss)}/{len(order['그림'])}장", ("빠짐 " + ",".join(miss[:10])) if miss else "")
        if not miss: break
    free_comfy()
    return len(order["그림"]) - len(miss)

def build_data(ver, n_ref_extra=None):
    """고른 자료(1_jjprop_gen)와 오려 낸 자료(_ref_tmp)를 학습 폴더로. 오려 낸 자료는 실제 그림이라 노출 몫 약 35%가 되게 되풀이를 올림."""
    root = os.path.join(ART, "학습자료_소품", ver)
    n_gen = len(glob.glob(os.path.join(root, "1_jjprop_gen", "*.png")))
    tmp = os.path.join(root, "_ref_tmp"); n_ref = len(glob.glob(os.path.join(tmp, "*.png")))
    for old in glob.glob(os.path.join(root, "*_jjprop_ref")): shutil.rmtree(old)
    rep = 0
    if n_ref:
        rep = max(1, min(4, round(0.54 * n_gen / n_ref)))
        shutil.copytree(tmp, os.path.join(root, f"{rep}_jjprop_ref"))
    per_epoch = n_gen + n_ref * rep
    epochs = max(6, min(16, round(2400 / max(per_epoch, 1))))    # 그림 노출 약 2,400번(한 번에 2장 → 약 1,200걸음)
    log(f"학습 자료: 생성 {n_gen}장 ×1 + 오려냄 {n_ref}장 ×{rep} = 바퀴당 {per_epoch} · {epochs}바퀴 · 약 {per_epoch * epochs // 2}걸음")
    return root, epochs, per_epoch

def train(ver, epochs, weights=None, lr="1e-4"):
    name = "소품_" + ver + time.strftime("_%H%M")
    env = {"JJ_DATA": os.path.join(ART, "학습자료_소품", ver), "JJ_NAME": name, "JJ_EPOCHS": str(epochs), "JJ_DIM": "32", "JJ_ALPHA": "16",
           "JJ_LR": lr, "JJ_RES": "896"}
    if weights: env["JJ_WEIGHTS"] = weights
    rc = call([EPY, "-u", os.path.join(ART, "train_style.py")], "학습 " + name, env)
    f = os.path.join(ART, "학습", name + ".safetensors")
    return (f if os.path.exists(f) else None), rc

def compare(lora):
    """주문\소품비교_전후.json 의 「{소품학습파일}」을 실제 파일로 바꿔 그림(전 6 + 후 6, 같은 씨앗)."""
    tpl = os.path.join(ART, "주문", "소품비교_전후.json")
    if not os.path.exists(tpl): log("비교 주문 틀 없음:", tpl); return
    rn = "소품비교_" + os.path.basename(lora)[:-12].replace("소품_", "")
    txt = open(tpl, encoding="utf-8").read().replace("{소품학습파일}", lora.replace("\\", "\\\\"))
    open(os.path.join(ART, "주문", rn + ".json"), "w", encoding="utf-8").write(txt)
    wait_gpu(); call([EPY, "-u", os.path.join(CODE, "painter.py"), rn, "완성"], "비교 " + rn)
    try:
        import 소품고르기 as P
        d = os.path.join(ART, "결과", rn, "완성"); fs = sorted(glob.glob(os.path.join(d, "*.png")))
        P.sheet(fs, os.path.join(ART, "결과", rn, "전후_한눈에.png"), cols=6, side=256); log("전후 한눈에:", os.path.join(ART, "결과", rn, "전후_한눈에.png"))
    except Exception as e: log("한눈에 그림 실패:", e)

def latest_lora():
    fs = [f for f in glob.glob(os.path.join(ART, "학습", "소품_*.safetensors")) if "-0000" not in f]
    return max(fs, key=os.path.getmtime) if fs else None

def full(rn=RN):
    s = state(); ver = s.get("판") or ("판" + time.strftime("%Y%m%d")); s["판"] = ver; save_state(s)
    log("━━ 소품 벌크 시작", ver, rn)
    if not s.get("생성"): s["생성"] = gen(rn); save_state(s)
    if not s.get("오려내기"):
        try:
            import 소품오려내기; n, _ = 소품오려내기.run(ver); s["오려내기"] = n or -1
        except Exception as e: log("오려내기 실패(생성 자료만으로 계속):", e); s["오려내기"] = -1
        save_state(s)
    if not s.get("고르기"):
        import 소품고르기; k, d, _ = 소품고르기.pick(rn, ver)
        if k >= 60: s["고르기"] = k; save_state(s)
        else: log(f"고른 장수 {k} < 60 — 학습하지 않고 멈춤(고르기_기록.csv·버린묶음.png 를 보고 지시문을 고칠 것)"); return 1
    if not s.get("학습"):
        _, ep, _ = build_data(ver)
        f, rc = train(ver, ep)
        if not f: log("학습 결과 파일 없음 — 돌려준 값", rc); return 1
        s["학습"] = f; save_state(s)
    if not s.get("비교"): compare(s["학습"]); s["비교"] = True; save_state(s)
    log("━━ 끝", s); s2 = {"지난판": s}; save_state(s2)
    return 0

def resume_more(rn2):
    """종류 늘리기: 새 주문 rn2 생성 → 고르기 → 옛 판 자료 30% 섞기 → 기존 파일에 이어서 4바퀴, 학습률 절반."""
    old = latest_lora(); prev = (state().get("지난판") or {}).get("판")
    if not old or not prev: log("이어 할 학습 파일·옛 판이 없음 — 「전체」부터"); return 1
    ver = "판" + time.strftime("%Y%m%d") + "_더함"
    gen(rn2)
    import 소품고르기; k, _, root = 소품고르기.pick(rn2, ver)
    olds = glob.glob(os.path.join(ART, "학습자료_소품", prev, "*_jjprop_*", "*.png"))
    random.Random(7).shuffle(olds); keep = olds[:max(20, int(len(olds) * 0.3))]
    d = os.path.join(root, "1_jjprop_old"); os.makedirs(d, exist_ok=True)
    for p in keep:
        for ext in (".png", ".txt"):
            if os.path.exists(p[:-4] + ext): shutil.copyfile(p[:-4] + ext, os.path.join(d, os.path.basename(p)[:-4] + ext))
    log(f"이어 학습: 새 {k}장 + 옛 자료 {len(keep)}장, 기존 파일 {old}")
    f, rc = train(ver, 4, weights=old, lr="5e-5")
    if f: compare(f)
    return 0 if f else 1

if __name__ == "__main__":
    a = sys.argv[1:] or ["전체"]
    if a[0] == "주문":
        dst = a[1] if len(a) > 1 else os.path.join(ART, "주문")
        os.makedirs(dst, exist_ok=True); o = make_order()
        json.dump(o, open(os.path.join(dst, RN + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(len(o["그림"]), "장 주문"); sys.exit(0)
    os.makedirs(os.path.join(ART, "학습"), exist_ok=True)
    if a[0] == "전체": sys.exit(full(a[1] if len(a) > 1 else RN))
    if a[0] == "이어학습": sys.exit(resume_more(a[1] if len(a) > 1 else "소품자료2_화그림"))
    if a[0] == "생성": gen(a[1] if len(a) > 1 else RN)
    elif a[0] == "오려내기":
        import 소품오려내기; 소품오려내기.run(state().get("판"))
    elif a[0] == "고르기":
        import 소품고르기; 소품고르기.pick(a[1] if len(a) > 1 else RN, state().get("판"))
    elif a[0] == "학습":
        v = state().get("판") or ("판" + time.strftime("%Y%m%d")); _, ep, _ = build_data(v); print(train(v, ep))
    elif a[0] == "비교":
        f = latest_lora(); compare(f) if f else log("학습 파일 없음")
