# -*- coding: utf-8 -*-
r"""칠 세기(잡음 세기) 한 컷 시험 — 2026-12-03 SDK 작업 A (지시: 기록\SDK작업\칠세기시험\지시.md)

선따름 미달 첫 장(컷그리기 1203_011723 · 03-1 k03a 배경 층, 선따름 0.671)과 같은 입력·같은 씨앗으로 잡음 세기만 바꿔 그린다.
  가(복사본 그대로): 임시\칠세기시험\qwen_edit_칠세기.py 의 wf_draw21(denoise=…) — 시작 잠재값은 읽기 노드가 주는 것(빈 0 잠재값)
  나(밑그림 시작): 같은 그리기에서 시작 잠재값만 밑그림(셀 지도)을 VAE 로 인코딩한 것으로 바꿈
세기 값은 이 파일 안에 둔다(요청 인자에 점을 넣지 않음). 원본 qwen_edit.py 는 읽기·도움 함수만 빌려 쓰고 고치지 않는다.

  칠세기시험 그리기   → 그린 뒤 재기·비교판까지(3060, 그림 줄)
  칠세기시험 재기     → 이미 그린 장만 재고 비교판(처리 장치만)
"""
import importlib.util, json, os, shutil, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TOOLS = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(TOOLS)
for p in (CODE, TOOLS):
    if p not in sys.path: sys.path.insert(0, p)

ART = r"D:\art_train"
COPY = os.path.join(ART, "임시", "칠세기시험", "qwen_edit_칠세기.py")
REC = os.path.join(ART, "기록", "SDK작업", "칠세기시험")
OUT = os.path.join(ART, "결과", "칠세기시험1203_평가용", "완성")
SRC_BATCH = os.path.join(ART, "기록", "컷그리기", "1203_011723", "전체주문.json")
SRC_PNG = os.path.join(ART, "결과", "s01L_컷그리기1203_011723_평가용", "완성", "s01L_컷그리기1203_011723-03-1-k03a-배경-칠35.png")
SRC_JSON = SRC_PNG[:-4] + ".json"
FOLDER = os.path.join(ART, "입체", "컷그리기", "s01L_부동산앞_낮")
ANGLE = "부동산앞_컷k03a_배경"
CEL = os.path.join(FOLDER, ANGLE + "_셀.png")

# (이름, 잡음 세기, 시작 잠재값) — 「빈」 = 복사본 그대로, 「밑그림」 = 셀 지도 VAE 인코딩
RUNS = [("가_빈_100", 1.0, "빈"), ("가_빈_050", 0.5, "빈"), ("가_빈_035", 0.35, "빈"),
        ("나_밑그림_050", 0.5, "밑그림"), ("나_밑그림_035", 0.35, "밑그림")]


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def _src():
    rec = json.load(open(SRC_JSON, encoding="utf-8"))
    order = json.load(open(SRC_BATCH, encoding="utf-8"))["주문"][0]
    return rec, order


def draw():
    import qwen_edit as Q, comfy
    QC = _load_mod("qwen_edit_칠세기", COPY)
    rec, _ = _src()
    prompt, ref, seed = rec["지시문"], rec["기준"], int(rec["씨앗"])
    pose = Q._ep_ref("sae")   # 01:17 그 때 길: 주문에 그림체참고가 없어 새댁 기준이 둘째 그림(이슈 54) — 같은 입력을 지키려고 그대로 둠
    if not os.path.exists(pose): print("  새댁 기준 그림 없음 — 멈춤", pose, flush=True); return 1
    fast = "qwen21_lightning_4steps_comfy.safetensors"
    if not os.path.exists(os.path.join(comfy.COMFY, "models", "loras", fast)): print("  4걸음 학습 파일 없음 — 멈춤", flush=True); return 1
    os.makedirs(OUT, exist_ok=True)
    src = os.path.join(CODE, "jj_cond_node.py"); dst = os.path.join(comfy.COMFY, "custom_nodes", "jj_cond_node.py")
    if not os.path.exists(dst) or open(src, "rb").read() != open(dst, "rb").read(): Q._put_node()
    if not comfy.start(): print("  그림 프로그램을 못 켬 — 멈춤", flush=True); return 1
    key = Q._key(prompt, ref, pose, Q.TE, "21", None, 0)   # _ep_batch 와 같은 열쇠(배치캔버스 읽기크기 0)
    have = os.path.exists(os.path.join(Q._cond_dir(), key + ".pt")) and os.path.exists(os.path.join(Q._cond_dir(), key + ".lat.pt"))
    t = time.time()
    if not have:
        comfy.run(Q.wf_read21(ref, pose, prompt, key, res=0), timeout=3600); comfy.free()
    print(f"  읽기 {'재사용' if have else '새로'} {time.time() - t:.0f}초 열쇠 {key}", flush=True)
    for name, dn, start in RUNS:
        out = os.path.join(OUT, name + ".png")
        if os.path.exists(out): print("  있음", name, flush=True); continue
        wf = QC.wf_draw21(key, seed, fast=fast, denoise=dn)
        if start == "밑그림":
            wf["24"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(CEL)}}
            wf["25"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["24", 0], "vae": ["3", 0]}}
            wf["7"]["inputs"]["latent_image"] = ["25", 0]
        t = time.time()
        try:
            res = comfy.run(wf, timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs or not os.path.exists(comfy.out_path(imgs[0])): print("  결과 없음", name, flush=True); continue
            shutil.move(comfy.out_path(imgs[0]), out)
            json.dump({"허가": "Qwen Research License — 평가용(시험)", "지시문": prompt, "배치": ref, "둘째그림": pose, "씨앗": seed, "걸음": 4,
                       "잡음세기": dn, "시작잠재값": start, "읽은결과열쇠": key, "그리기초": round(time.time() - t, 1), "원본": SRC_PNG},
                      open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  그리기 {name} 세기 {dn} 시작 {start} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  그리기 실패", name, str(e)[:400], flush=True); print(comfy.log_tail(), flush=True)
    return 0


def measure():
    import numpy as np
    from PIL import Image
    import 같은카메라검사 as C, 그림결함검사 as DF, 세트일괄 as SI
    _, order = _src()
    rows = []
    cand = [("원본_011723_칠35", SRC_PNG, None, "원본")] + [(n, os.path.join(OUT, n + ".png"), d, s) for n, d, s in RUNS]
    base = np.asarray(Image.open(SRC_PNG).convert("RGB")).astype(np.int16)
    for name, png, dn, start in cand:
        if not os.path.exists(png): rows.append({"이름": name, "그려짐": False}); continue
        r = {"이름": name, "그림": png, "잡음세기": dn, "시작": start}
        b = C.background(FOLDER, ANGLE, png, SI.DIST, SI.NEED); r["선따름"] = b["세트선따름"]; r["선따름통과"] = bool(b["통과"])
        try: r["색이탈"] = SI.color_drift(png, CEL)
        except Exception as e: r["색이탈"] = f"못 잼 {e}"
        try:
            d = DF.check_order(order, png, ART)
            r["결함판정"] = d.get("판정"); r["결함수치"] = d.get("수치"); r["결함걸림"] = d.get("걸림"); r["결함경계"] = d.get("경계"); r["사람수"] = d.get("사람수")
        except SystemExit as e: r["결함판정"] = f"못 잼 {e}"
        a = np.asarray(Image.open(png).convert("RGB")).astype(np.int16)
        r["원본과평균차"] = round(float(np.abs(a - base).mean()), 2) if a.shape == base.shape else None
        rows.append(r)
    json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "기준": {"선따름": SI.NEED, "거리": SI.DIST}, "장": rows},
              open(os.path.join(REC, "수치.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        if r.get("그려짐") is False: print("  없음", r["이름"]); continue
        q = r.get("결함수치") or {}
        print(f"  {r['이름']}: 선따름 {r['선따름']} 엄격 {q.get('엄격선따름')} 결함 {r.get('결함판정')} 걸림 {r.get('결함걸림')} 경계 {r.get('결함경계')} 원본차 {r.get('원본과평균차')}", flush=True)
    board(rows)
    return 0


def board(rows):
    from PIL import Image, ImageDraw, ImageFont
    cw, ch = 576, 432
    try: font = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 22)
    except Exception: font = ImageFont.load_default()
    cells = [("밑그림(셀 지도)", CEL)] + [(r["이름"] + (f"  선따름 {r['선따름']} · 엄격 {(r.get('결함수치') or {}).get('엄격선따름')} · {r.get('결함판정')}" if r.get("선따름") is not None else ""), r.get("그림")) for r in rows]
    cells = [c for c in cells if c[1] and os.path.exists(c[1])]
    cols = 2; rows_n = (len(cells) + cols - 1) // cols
    W, H = cw * cols, (ch + 34) * rows_n
    im = Image.new("RGB", (W, H), (255, 255, 255)); dr = ImageDraw.Draw(im)
    for i, (lab, p) in enumerate(cells):
        x, y = (i % cols) * cw, (i // cols) * (ch + 34)
        im.paste(Image.open(p).convert("RGB").resize((cw, ch)), (x, y + 34)); dr.text((x + 6, y + 4), lab, fill=(0, 0, 0), font=font)
    out = os.path.join(REC, "비교판_k03a_칠세기.jpg"); im.save(out, quality=90); print("  비교판", out, flush=True)
    for r in rows:   # 원 크기로 하나씩 확대 판(밑그림과 나란히)
        if not r.get("그림") or not os.path.exists(r["그림"]): continue
        a = Image.open(CEL).convert("RGB"); b = Image.open(r["그림"]).convert("RGB").resize(a.size)
        two = Image.new("RGB", (a.width * 2, a.height), (255, 255, 255)); two.paste(a, (0, 0)); two.paste(b, (a.width, 0))
        two.save(os.path.join(REC, f"나란히_{r['이름']}.jpg"), quality=90)


if __name__ == "__main__":
    how = sys.argv[1] if len(sys.argv) > 1 else "그리기"
    t0 = time.time()
    rc = draw() if how == "그리기" else 0
    if rc == 0: rc = measure()
    print(f"  ── 끝 {time.time() - t0:.0f}초", flush=True)
    sys.exit(rc)
