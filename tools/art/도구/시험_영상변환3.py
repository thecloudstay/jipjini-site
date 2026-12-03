# -*- coding: utf-8 -*-
r"""영상째 변환 3차 시험 — 감독 지시 기록\시험_영상변환_3차_지시.md, 2026-12-02 04:22.
2차 「나」 방식(배경 고정 + 인물 가림 자리만 영상째 변환)에서 고정 배경 판만 덧칠본으로 바꾼다.
1·2차 프로그램은 고치지 않고 가져다 쓰기만 한다(2차 모듈은 폴더 값만 바꾸지 않고 함수만 부름).

  요청 줄로만(그래픽 카드):
    {"작업":"실행","파일":"시험_영상변환3","인자":["변환","<이름>","<가로 832|640>","<조건 점프|원>","<가림넓힘 8>"],"새치기":true}
  카드 안 쓰는 일:  py 시험_영상변환3.py 덮기 <이름>   ← 덮기 방식 여러 개 + 경계 번짐 재기 + 영상·모음
                    py 시험_영상변환3.py 비교 <이름>   ← 4단 비교 영상 + 바탕화면 복사
내는 것: D:\art_train\결과\시험_영상변환\3차\ (영상째변환_3차.mp4, 비교_4단_3차.mp4, 모음_*.jpg, 잰값_*.json, 경계확대_*.jpg)
"""
import glob, json, os, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, CODE)
import numpy as np
from PIL import Image, ImageFilter
import comfy
import 시험_영상변환 as V1
import 시험_영상변환2 as V2

B = r"D:\art_train"
OUT = os.path.join(B, "결과", "시험_영상변환", "3차")
OUT2 = V2.OUT
PAINT = os.path.join(B, "결과", "시험움직임1202", "완성", "시험움직임1202-나-배경.png")     # 이 컷 카메라로 그린 덧칠 배경(블렌더 배경 원화면을 밑그림으로)
MAPS0 = os.path.join(B, "결과", "시험_움직임", "지도")
DESK = V1.DESK
LOG = os.path.join(OUT, "진행.txt")
N_SRC, HOLD, FPS, LENGTH = V1.N_SRC, V1.HOLD, V1.FPS, V1.LENGTH
L = V2.L


def grow(m, n):
    """정사각 넓힘(2차 grow 와 같은 결과, 축마다 나눠 빠르게)."""
    if n <= 0: return m
    m = np.asarray(m, bool); a = m.copy()
    for ax in (0, 1):
        b = a.copy()
        for d in range(1, n + 1):
            if ax == 0: b[d:] |= a[:-d]; b[:-d] |= a[d:]
            else: b[:, d:] |= a[:, :-d]; b[:, :-d] |= a[:, d:]
        a = b
    return a


def log(m):
    os.makedirs(OUT, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + m + "\n")
    print(m, flush=True)


def paint_of(tag):
    """덧칠 배경: 옛 = 시험움직임1202-나-배경(칠 0.35) / 칠65·칠75 = 같은 카메라를 더 센 칠로 새로 그린 것."""
    if not tag or tag == "옛": return os.path.join(B, "결과", "시험움직임1202", "완성", "시험움직임1202-나-배경.png")
    return os.path.join(B, "결과", "시험영상변환3-k03f", "완성", "시험영상변환3-k03f-배경-%s.png" % tag)


def bg_order(tags):
    """k03f 같은 카메라 배경(1차 조건 나_배경)을 더 센 칠로 — 주문만 씀(요청은 그리기 줄로)."""
    import set_build as SB
    cond = V2.COND0; rel = lambda q: os.path.relpath(q, B).replace(os.sep, "/"); out = []
    for t in tags:
        s = int(t.replace("칠", "")) / 100.0
        out.append({"id": "시험영상변환3-k03f-배경-%s" % t, "종류": "배경", "단계": "완성", "씨앗": 52001, "배경": "꽉 채움", "인물": [], "걸음": 20,
                    "장면": "영상변환 3차 k03f 덧칠 배경(칠 %.2f)" % s, "학습파일": [], "크기": [1152, 864],
                    "지시어_추가": "Keep every object exactly where it is in the base image; repaint everything as hand-painted poster color background art with visible brush texture, painted outlines and subtle color variation.",
                    "색밑그림": {"그림": rel(os.path.join(cond, "나_배경_셀.png")), "세기": s},
                    "깊이": {"그림": rel(os.path.join(cond, "나_배경_깊이8.png")), "세기": 0.7, "끝": 0.8},
                    "윤곽": {"그림": rel(os.path.join(cond, "나_배경_윤곽.png")), "세기": 0.6, "끝": 0.7}, "먼저": False, "쓰는곳": "영상변환 3차 시험",
                    "공통": SB.STYLE, "빼는말_통째": SB.NEG,
                    "참고들": [{"그림": os.path.join(B, "결과", "s01L_세트일괄1201_211127", "완성", "s01L_세트부동산앞낮-부동산앞_가까이-칠50.png"), "방식": "전신", "세기": 0.3, "끝": 0.6}]})
    json.dump({"회차": "시험영상변환3-k03f", "설명": "영상변환 3차 — k03f 덧칠 배경 센 칠", "주문": out}, open(os.path.join(B, "주문", "시험영상변환3-k03f.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("k03f 덧칠 배경 센 칠 주문 씀: %s" % ", ".join(tags)); return 0


def maps_dir(src): return V2.MAPS_J if src == "점프" else MAPS0


def silhouette(src, k, W, H):
    """k 칸(1..24) 인형 실제 실루엣(넓힘 없음) — 블렌더 배우A 지도."""
    p = os.path.join(maps_dir(src), "부동산앞_컷k03f_m%02d_배우A.png" % k)
    A = np.asarray(Image.open(p).convert("RGB")); vis = (A[..., 0] >= 1) & (A[..., 1] >= 1)
    return np.asarray(Image.fromarray((vis * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)) > 127


def seq_write(imgs, name):
    tmp = os.path.join(OUT, "_임시_" + name); os.makedirs(tmp, exist_ok=True)
    for f in glob.glob(os.path.join(tmp, "*.png")): os.remove(f)
    i = 0
    for im in imgs:
        for _ in range(HOLD): im.save(os.path.join(tmp, "c%04d.png" % i)); i += 1
    imgs[-1].save(os.path.join(tmp, "c%04d.png" % i))
    V1.make_mp4(os.path.join(tmp, "c%04d.png"), os.path.join(comfy.COMFY, "input", name + ".mp4"), FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    return name + ".mp4"


def ref_canvas(W, H):
    can = Image.new("RGB", (W, H), (255, 255, 255))
    def put(p, cx):
        r = Image.open(p).convert("RGBA"); s = (H * 0.95) / r.height
        r = r.resize((max(1, int(r.width * s)), max(1, int(r.height * s))), Image.LANCZOS)
        bgw = Image.new("RGBA", r.size, (255, 255, 255, 255)); bgw.alpha_composite(r)
        can.paste(bgw.convert("RGB"), (int(cx - r.width / 2), (H - r.height) // 2))
    put(V2.REF_SAE, W * 0.27); put(V2.REF_SIN, W * 0.73)
    os.makedirs(os.path.join(comfy.COMFY, "input", "jj"), exist_ok=True)
    rel = "jj/vace3_ref_two_%dx%d.png" % (W, H); can.save(os.path.join(comfy.COMFY, "input", rel))
    return rel


def prepare(name, src, W, H, ext):
    """2차 「나」와 같음. 다른 점: 가림 밖 = 덧칠 배경."""
    bgc = np.asarray(L(PAINT, W, H)); ims, ms = [], []
    dep = [L(p, W, H) for p in V2.frames(src, "가_m%02d_깊이8")]
    for k in range(1, N_SRC + 1):
        m = V2.actor_mask(src, k, W, H, ext)
        d = np.asarray(dep[k - 1]).copy(); d[d.max(-1) < 12] = 127
        a = bgc.copy(); a[m] = d[m]
        ims.append(Image.fromarray(a)); ms.append(Image.fromarray((m * 255).astype(np.uint8)).convert("RGB"))
    return {"inpaint": seq_write(ims, "vace3_%s_inpaint" % name), "mask": seq_write(ms, "vace3_%s_mask" % name)}


def convert(name, W, src, ext, tag="옛"):
    global PAINT
    PAINT = paint_of(tag)
    if not os.path.exists(PAINT): log("[%s] 배경 그림 없음: %s" % (name, PAINT)); return 3
    H = W * 3 // 4; H -= H % 16
    log("[%s] 변환 시작 — 덧칠 배경 고정 · 참고 둘 · 지시 강 · %dx%d · 조건 %s · 가림넓힘 %d" % (name, W, H, src, ext))
    if not comfy.start(): log("[%s] 그림 프로그램이 안 켜짐" % name); return 2
    vids = prepare(name, src, W, H, ext); refimg = ref_canvas(W, H)
    comfy.free(); time.sleep(3)
    wf = V2.workflow(name, W, H, "나", "둘", "강", vids, refimg, 1203)
    wf["14"]["inputs"]["filename_prefix"] = "vace3/%s" % name
    mw = V1.MemWatch(); base = mw.read(); mw.start()
    t0 = time.time(); err = None; outs = None
    try: outs = comfy.run(wf, timeout=5400)
    except Exception as e: err = str(e)
    wall = time.time() - t0; mw.stop = True; time.sleep(1.2)
    rec = {"이름": name, "배경": "덧칠(" + os.path.basename(PAINT) + ")", "참고": "둘", "지시": "강", "크기": [W, H], "조건": src, "가림넓힘": ext, "배경그림": PAINT,
           "장수": LENGTH, "초당": FPS, "씨앗": 1203, "지시어": V2.prompt_of("둘", "강"), "걸린초": round(wall, 1), "시간나눔": dict(comfy.LAST),
           "카드메모리_시작MB": base, "카드메모리_최대MB": mw.mx, "오류": err}
    rp = os.path.join(OUT, "잰값_%s.json" % name)
    if err:
        rec["그림프로그램_기록끝"] = comfy.log_tail(30); json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log("[%s] 실패(%.0f초): %s" % (name, wall, err[:200])); comfy.free(); return 4
    files = []
    for v in outs.values():
        for it in v.get("images", []) or []:
            if it.get("type", "output") == "output" and str(it.get("filename", "")).startswith(name + "_"): files.append(comfy.out_path(it))
    files.sort()
    raw = os.path.join(OUT, "%s_칸" % name); shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw)
    for i, f in enumerate(files): shutil.copyfile(f, os.path.join(raw, "f%03d.png" % i))
    rec["나온장수"] = len(files); comfy.free()
    json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 변환 끝 — %.0f초(실행 %s초), 카드 최대 %dMB(시작 %dMB), %d장" % (name, wall, comfy.LAST.get("실행초"), mw.mx, base, len(files)))
    finish(name)
    return 0


# ---------- 덮기 · 재기 (카드 안 씀) ----------
COVERS = {"덮음": (8, 3.0), "좁게": (3, 1.5), "맞춤": (8, 3.0)}   # (가림 넓힘 화소, 가장자리 흐림) — 덮음 = 2차와 같은 방식
# 맞춤 = 덮음 가림 + 「모델이 가림 밖으로 그린 몸」(날것과 배경판의 RGB 차 > 40 인 곳, 인형 둘레 40화소 안, 4화소 넓힘)


def rec_of(name):
    return json.load(open(os.path.join(OUT, "잰값_%s.json" % name), encoding="utf-8"))


def raw_frames(d):
    fr = []
    for p in sorted(glob.glob(os.path.join(d, "f*.png"))):
        try: Image.open(p).verify(); fr.append(p)
        except Exception: pass
    return fr[:N_SRC * HOLD]


def overlay(name, src, W, H, cover):
    ext, blur = COVERS[cover]
    raw = raw_frames(os.path.join(OUT, "%s_칸" % name))
    dst = os.path.join(OUT, "%s_%s_칸" % (name, cover)); shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    bgc = np.asarray(L(PAINT, W, H), dtype=np.float32)
    for j, p in enumerate(raw):
        k = min(N_SRC, j // HOLD + 1)
        g = np.asarray(Image.open(p).convert("RGB").resize((W, H)), dtype=np.float32)
        mk = V2.actor_mask(src, k, W, H, ext)
        if cover == "맞춤": mk = mk | grow((np.abs(g - bgc).mean(-1) > 40) & grow(mk, 40), 4)
        m = Image.fromarray((mk * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
        a = (np.asarray(m, dtype=np.float32) / 255.0)[..., None]
        Image.fromarray(np.clip(g * a + bgc * (1 - a), 0, 255).astype(np.uint8)).save(os.path.join(dst, "f%03d.png" % j))
    return dst


def lum(a): return a[..., 0] * 0.299 + a[..., 1] * 0.587 + a[..., 2] * 0.114


def edge_bleed(paths, bg_path, src, W, H):
    """경계 번짐 — 인형 실루엣 바깥 고리(2~10화소, 832 기준)에서 결과와 배경판의 차.
       밝은테두리: 배경보다 밝기가 20 넘게 밝고 채도가 낮은(흰빛) 화소 비율. 번짐색차: 고리 RGB 평균 절대차.
       바깥고리(14~22화소): 덮은 판이면 0 이어야 하는 대조 자리."""
    bg = np.asarray(L(bg_path, W, H), dtype=np.float32); lb = lum(bg)
    bright, lift, cdiff, outer = [], [], [], []
    for k in range(1, N_SRC + 1):
        p = paths[min(len(paths) - 1, (k - 1) * HOLD)]
        g = np.asarray(Image.open(p).convert("RGB").resize((W, H)), dtype=np.float32); lg = lum(g)
        s = silhouette(src, k, W, H)
        ring = grow(s, 10) & ~grow(s, 2); far = grow(s, 22) & ~grow(s, 14)
        d = lg - lb; sat = g.max(-1) - g.min(-1)
        bright.append(float(((d > 20) & (sat < 40) & (lg > 170))[ring].mean()))
        lift.append(float(np.clip(d, 0, None)[ring].mean()))
        cdiff.append(float(np.abs(g - bg).mean(-1)[ring].mean()))
        outer.append(float(np.abs(g - bg).mean(-1)[far].mean()))
    return {"밝은테두리비율": round(float(np.mean(bright)), 4), "밝은테두리_최대칸": round(float(np.max(bright)), 4),
            "밝기올림": round(float(np.mean(lift)), 2), "번짐색차": round(float(np.mean(cdiff)), 2), "바깥고리색차": round(float(np.mean(outer)), 2),
            "밝은테두리_칸별": [round(x, 3) for x in bright]}


def measure_one(paths, bg_path, src, W, H):
    """떨림(2차와 같은 자리·방법) + 덧칠 배경 대비 배경색차·세트일치(2차 방법, 기준만 덧칠판) + 경계 번짐."""
    sm = V2.static_mask()
    at = [paths[min(len(paths) - 1, k * HOLD)] for k in range(N_SRC)]
    j, jl = V2.jitter(at, sm)
    am = np.zeros((V2.MH, V2.MW), bool)
    for s in ("원", "점프"):
        for k in range(1, N_SRC + 1): am |= V2.actor_mask(s, k, V2.MW, V2.MH, 8)
    bm = sm & ~am
    ref_e = V2.edges(Image.open(bg_path)) & bm; ref_near = grow(ref_e, 3); bgc = np.asarray(L(bg_path, V2.MW, V2.MH), dtype=np.float32)
    rc, pr, cd = [], [], []
    for p in at:
        im = Image.open(p).convert("RGB"); e = V2.edges(im) & bm
        rc.append(float((grow(e, 3) & ref_e).sum() / max(1, ref_e.sum()))); pr.append(float((e & ref_near).sum() / max(1, e.sum())))
        cd.append(float(np.abs(np.asarray(im.resize((V2.MW, V2.MH)), dtype=np.float32) - bgc).mean(-1)[bm].mean()))
    r, q = float(np.mean(rc)), float(np.mean(pr))
    out = {"떨림": j, "세트일치": round(2 * r * q / max(1e-9, r + q), 3), "윤곽겹침": round(r, 3), "선정확": round(q, 3), "배경색차": round(float(np.mean(cd)), 1)}
    out.update(edge_bleed(paths, bg_path, src, W, H)); out["떨림_칸별"] = jl
    return out


def finish(name):
    global PAINT
    rec = rec_of(name); W, H = rec["크기"]; src = rec["조건"]; PAINT = rec.get("배경그림") or PAINT
    tbl_p = os.path.join(OUT, "잰값_모음.json"); tbl = json.load(open(tbl_p, encoding="utf-8")) if os.path.exists(tbl_p) else {}
    raw = raw_frames(os.path.join(OUT, "%s_칸" % name))
    tbl[name + "_날것"] = measure_one(raw, PAINT, src, W, H)
    for cv in COVERS:
        d = overlay(name, src, W, H, cv); tbl["%s_%s" % (name, cv)] = measure_one(raw_frames(d), PAINT, src, W, H)
    # 2차 최선판(블렌더 배경 판)을 같은 방법으로 — 기준 배경은 2차가 깐 블렌더 배경 원화면
    f2 = raw_frames(os.path.join(OUT2, "final_덮음_칸"))
    if f2: tbl["2차final_덮음"] = measure_one(f2, V2.bg_cel("점프"), "점프", 832, 624)
    f2r = raw_frames(os.path.join(OUT2, "final_칸"))
    if f2r: tbl["2차final_날것"] = measure_one(f2r, V2.bg_cel("점프"), "점프", 832, 624)
    # 덧칠 배경 자체가 세트(블렌더 배경 원화면)를 얼마나 따르나
    tbl["덧칠배경_대_블렌더_" + os.path.basename(PAINT)] = V2.set_match([PAINT] * N_SRC, V2.static_mask())
    tbl["_방법"] = {"떨림": "2차와 같음(배경 자리 회색 앞뒤 칸 절대차, 640×480, 0~255)",
                  "세트일치·배경색차": "2차와 같은 방법, 기준 배경만 각 판이 깐 배경(3차=덧칠판, 2차=블렌더 원화면)",
                  "경계 번짐": "인형 실루엣(블렌더 배우A) 바깥 2~10화소 고리, 832×624. 밝은테두리 = 배경보다 밝기 +20 넘고 채도<40·밝기>170 인 흰빛 화소 비율, 밝기올림 = 밝아진 양 평균, 번짐색차 = RGB 평균 절대차, 바깥고리색차 = 14~22화소 고리(대조)",
                  "덮기": "덮음 = 2차와 같음(가림 8화소 넓힘·흐림 3) / 좁게 = 가림 3화소·흐림 1.5"}
    json.dump(tbl, open(tbl_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n in [name + "_날것"] + ["%s_%s" % (name, c) for c in COVERS] + ["2차final_덮음"]:
        if n in tbl:
            t = tbl[n]
            log("재기 %s — 떨림 %s · 세트일치 %s · 배경색차 %s · 밝은테두리 %.2f%%(최대칸 %.2f%%) · 밝기올림 %s · 번짐색차 %s · 바깥 %s" % (
                n, t["떨림"], t["세트일치"], t["배경색차"], t["밝은테두리비율"] * 100, t["밝은테두리_최대칸"] * 100, t["밝기올림"], t["번짐색차"], t["바깥고리색차"]))
    for cv in COVERS: movie(name, cv)
    zoom(name, src, W, H)
    return tbl


def movie(name, cover):
    fr = raw_frames(os.path.join(OUT, "%s_%s_칸" % (name, cover)))
    if not fr: return
    tmp = os.path.join(OUT, "_임시_묶기"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i, p in enumerate(fr * 3): shutil.copyfile(p, os.path.join(tmp, "a%04d.png" % i))
    V1.make_mp4(os.path.join(tmp, "a%04d.png"), os.path.join(OUT, "영상째변환_3차_%s_%s.mp4" % (name, cover)), FPS, ["-vf", "scale=1440:1080:flags=lanczos"])
    shutil.rmtree(tmp, ignore_errors=True)
    at = [fr[min(len(fr) - 1, k * HOLD)] for k in range(N_SRC)]
    tw, th = 320, 240; sheet = Image.new("RGB", (tw * 6, th * 4))
    for i, p in enumerate(at): sheet.paste(V1.label(Image.open(p).convert("RGB").resize((tw, th)), "%d" % (i + 1)), ((i % 6) * tw, (i // 6) * th))
    sheet.save(os.path.join(OUT, "모음_%s_%s.jpg" % (name, cover)), quality=90)


def zoom(name, src, W, H):
    """경계 확대: 1·8·14·20칸 인물 둘레를 3배로 — 날것 · 덮음 · 좁게 · 2차 final(덮음)."""
    rows = []
    for k in (1, 8, 14, 20):
        s = silhouette(src, k, W, H); ys, xs = np.where(s)
        cx, cy = int(np.median(xs[xs > W * 0.5])) if (xs > W * 0.5).any() else W // 2, int(np.median(ys))
        box = (max(0, cx - 80), max(0, cy - 60), max(0, cx - 80) + 160, max(0, cy - 60) + 120)
        cells = []
        for lab, d in (("날것", os.path.join(OUT, name + "_칸")), ("덮음", os.path.join(OUT, name + "_덮음_칸")),
                       ("좁게", os.path.join(OUT, name + "_좁게_칸")), ("2차", os.path.join(OUT2, "final_덮음_칸"))):
            fr = raw_frames(d)
            if not fr: continue
            im = Image.open(fr[min(len(fr) - 1, (k - 1) * HOLD)]).convert("RGB").resize((W, H)).crop(box).resize((480, 360), Image.NEAREST)
            cells.append(V1.label(im, "%d칸 %s" % (k, lab)))
        row = Image.new("RGB", (480 * len(cells), 360))
        for i, c in enumerate(cells): row.paste(c, (480 * i, 0))
        rows.append(row)
    sh = Image.new("RGB", (max(r.width for r in rows), 360 * len(rows)))
    for i, r in enumerate(rows): sh.paste(r, (0, 360 * i))
    sh.save(os.path.join(OUT, "경계확대_%s.jpg" % name), quality=92)


def compare(name, cover="덮음"):
    """4단 비교: 블렌더 원화면(점프 다시 찍은 인형) · 칸별 정지 그림 · 2차 final · 3차 (각 640×480 → 2560×480, 3번 반복)."""
    W, H = 640, 480; src = rec_of(name)["조건"]
    cel = [os.path.join(V2.cond_dir(src), "가_m%02d_셀.png" % k) for k in range(1, N_SRC + 1)]
    stills = [os.path.join(V1.FAIL, "시험움직임1202-가-m%02d.png" % k) for k in range(1, N_SRC + 1)]
    two = raw_frames(os.path.join(OUT2, "final_덮음_칸")); three = raw_frames(os.path.join(OUT, "%s_%s_칸" % (name, cover)))
    tmp = os.path.join(OUT, "_임시_비교"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); i = 0
    for rep in range(3):
        for j in range(N_SRC * HOLD):
            k = j // HOLD
            cs = [V1.label(L(cel[k], W, H), "블렌더 원화면(인형)"), V1.label(L(stills[k], W, H), "칸별 정지 그림"),
                  V1.label(L(two[min(j, len(two) - 1)], W, H), "2차 final(블렌더 배경)"), V1.label(L(three[min(j, len(three) - 1)], W, H), "3차(덧칠 배경)")]
            row = Image.new("RGB", (W * 4, H))
            for c, im in enumerate(cs): row.paste(im, (W * c, 0))
            row.save(os.path.join(tmp, "a%04d.png" % i)); i += 1
    dst = os.path.join(OUT, "비교_4단_3차.mp4"); V1.make_mp4(os.path.join(tmp, "a%04d.png"), dst, FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    best = os.path.join(OUT, "영상째변환_3차.mp4"); shutil.copyfile(os.path.join(OUT, "영상째변환_3차_%s_%s.mp4" % (name, cover)), best)
    os.makedirs(DESK, exist_ok=True)
    for f in (dst, best): shutil.copyfile(f, os.path.join(DESK, os.path.basename(f)))
    log("4단 비교 영상 끝 — %s_%s, 바탕화면 복사" % (name, cover))
    return 0


# ---------- 4. 장면 03 실제 컷 시험(같은 방식) ----------
#  요청 줄: ["컷찍기","k03i"] → 블렌더 한 칸(배치_동작의 그 컷 자세) + 조건 / ["컷변환","k03i","832","89"] → 변환·덮기·영상
#  카드 안 씀: 컷주문 k03i → 덧칠 배경 주문(그리기 요청은 따로 넣음) / 컷묶기 k03i → 덮기·영상만 다시
EP, PLACE, T = "s01L", "부동산앞", "낮"
CUTSEC = {"k03a": ("03-1", 9.38, "밀기 없음, 훑기"), "k03i": ("03-8", 5.58, "밀기 1.00→1.04")}
CUT_PAINT = 0.7         # 감독 추가(04:35): 덧칠은 0.6~0.75
BREATH = 0.007          # 숨쉬기: 인물 층 세로 크기를 ±0.7% (발/아래 끝 기준), 2.5초 한 번, 두 사람 위상 다름


def cut_dir(pic): return os.path.join(OUT, "컷_" + pic)
def cut_round(pic): return "시험영상변환3-" + pic


def cut_shoot(pic):
    import set_build as SB
    d = cut_dir(pic); maps_d = os.path.join(d, "지도"); os.makedirs(maps_d, exist_ok=True)
    sp = os.path.join(B, "세트", "%s_%s.json" % (EP, PLACE)); S = SB._load(sp)
    act = SB._load(os.path.join(B, "배치_동작", "%s_%s.json" % (EP, PLACE)))
    base = next(s for s in act["장"] if s["id"] == pic); c = S["컷카메라"][pic]
    s = json.loads(json.dumps(base)); s["id"] = pic + "_s01"
    cam = {"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [SB.W0, SB.H0], "id": "%s_컷%s_s01" % (PLACE, pic),
           "각도": "컷 %s" % pic, "컷": s["id"], "배치인물": [dict(p) for p in s["인물"]], "보는대상": list((base.get("카메라") or {}).get("보는대상") or [])}
    act_p = os.path.join(d, "배치.json"); json.dump({"설명": "3차 — %s 한 칸(배치_동작 그대로)" % pic, "공통": act.get("공통"), "장": [s]}, open(act_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    J = SB.shoot_order(S, ["중간"], ["sae"], T); J["배우표시"] = ["sae"]; J["카메라"] = [cam]
    jp = os.path.join(maps_d, "촬영.json"); SB._dump(jp, J)
    led = os.path.join(B, "자산창고", "자산창고_대장.json"); t0 = time.time()
    r = SB.shoot(sp, jp, maps_d, "블렌더", led if os.path.exists(led) else None, {"맵핑표": None, "배치": act_p})
    sec = round(time.time() - t0, 1)
    log("[%s] 블렌더 찍기 끝 — %s %s초, 건너뜀 %s" % (pic, r.get("엔진"), sec, len(r.get("건너뛴컷") or [])))
    if r.get("엔진") != "블렌더": return 1
    p = os.path.join(maps_d, cam["id"]); cond = os.path.join(d, "조건"); os.makedirs(cond, exist_ok=True)
    I = lambda q, m=None: np.asarray(Image.open(q).convert(m) if m else Image.open(q))
    A = I(p + "_배우A.png", "RGB"); vis = (A[..., 0] >= 1) & (A[..., 1] >= 1)
    bd = I(p + "_깊이.png").astype(np.float64); ad = I(p + "_배우깊이.png").astype(np.float64)
    lo = min(bd[bd > 0].min(), ad[ad > 0].min() if (ad > 0).any() else bd.max()); hi = max(bd.max(), ad.max())
    dd = np.where(vis & (ad > 0), ad, bd); d8 = np.clip((dd - lo) / (hi - lo) * 234 + 20, 0, 255).astype(np.uint8); d8[dd == 0] = 0
    Image.fromarray(np.dstack([d8] * 3)).save(os.path.join(cond, "깊이8.png"))
    Image.fromarray((vis * 255).astype(np.uint8)).save(os.path.join(cond, "실루엣.png"))
    for sfx in ("_셀.png", "_깊이8.png", "_윤곽.png"): shutil.copyfile(p + sfx, os.path.join(cond, "배경" + sfx))
    cel = I(p + "_셀.png", "RGB").copy(); cel[vis] = (200, 196, 190); Image.fromarray(cel).save(os.path.join(cond, "인형_셀.png"))
    json.dump({"엔진": r.get("엔진"), "초": sec, "인형비율": round(float(vis.mean()), 4)}, open(os.path.join(d, "잰값_찍기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


def cut_order(pic):
    """덧칠 배경 주문(시험움직임1202-나-배경과 같은 조건, 밑그림만 이 컷의 새 블렌더 배경) — 요청은 그리기 줄로 따로."""
    import set_build as SB
    cond = os.path.join(cut_dir(pic), "조건"); rel = lambda q: os.path.relpath(q, B).replace(os.sep, "/")
    o = {"id": "%s-배경" % cut_round(pic), "종류": "배경", "단계": "완성", "씨앗": 52001, "배경": "꽉 채움", "인물": [], "걸음": 20, "장면": "영상변환 3차 %s 덧칠 배경" % pic,
         "학습파일": [], "크기": [1152, 864], "지시어_추가": "Keep every object exactly where it is in the base image; repaint everything as hand-painted poster color background art with visible brush texture, painted outlines and subtle color variation.",
         "색밑그림": {"그림": rel(os.path.join(cond, "배경_셀.png")), "세기": CUT_PAINT}, "깊이": {"그림": rel(os.path.join(cond, "배경_깊이8.png")), "세기": 0.7, "끝": 0.8},
         "윤곽": {"그림": rel(os.path.join(cond, "배경_윤곽.png")), "세기": 0.6, "끝": 0.7}, "먼저": False, "쓰는곳": "영상변환 3차 시험",
         "공통": SB.STYLE, "빼는말_통째": SB.NEG,
         "참고들": [{"그림": os.path.join(B, "결과", "s01L_세트일괄1201_211127", "완성", "s01L_세트부동산앞낮-부동산앞_가까이-칠50.png"), "방식": "전신", "세기": 0.3, "끝": 0.6}]}
    json.dump({"회차": cut_round(pic), "설명": "영상변환 3차 — %s 덧칠 배경 한 장" % pic, "주문": [o]}, open(os.path.join(B, "주문", cut_round(pic) + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 덧칠 배경 주문 씀(회차 %s)" % (pic, cut_round(pic)))
    return 0


def cut_paint(pic): return os.path.join(B, "결과", cut_round(pic), "완성", "%s-배경.png" % cut_round(pic))


def cut_layers(pic, W, H, n):
    """n 장(초당 16) — 인물 층(깊이·가림)을 숨쉬기만큼 세로로 늘였다 줄임. 사람은 실루엣을 가로로 나눠(가운데 빈 열) 둘로."""
    cond = os.path.join(cut_dir(pic), "조건")
    dep = np.asarray(L(os.path.join(cond, "깊이8.png"), W, H)); bgd = np.asarray(L(os.path.join(cond, "배경_깊이8.png"), W, H))
    sil = np.asarray(Image.open(os.path.join(cond, "실루엣.png")).convert("L").resize((W, H), Image.NEAREST)) > 127
    cols = np.where(sil.any(0))[0]; xs = sil.any(0)
    gaps = [x for x in range(cols.min(), cols.max()) if not xs[x]]
    cut_x = int(np.median(gaps)) if gaps else int(np.median(cols))
    parts = []
    for side, ph in (("왼", 0.0), ("오", 1.7)):
        m = sil.copy(); (m.__setitem__((slice(None), slice(cut_x, None)), False) if side == "왼" else m.__setitem__((slice(None), slice(None, cut_x)), False))
        if m.any(): parts.append((m, ph))
    out = []
    for t in range(n):
        dd = bgd.copy(); mm = np.zeros((H, W), bool)
        for m, ph in parts:
            s = 1.0 + BREATH * np.sin(2 * np.pi * t / (FPS * 2.5) + ph)
            ys = np.where(m.any(1))[0]; y1 = ys.max()
            lay = np.dstack([dep, m[..., None].astype(np.uint8) * 255])
            li = Image.fromarray(lay).resize((W, max(1, int(round(H * s)))), Image.BILINEAR)
            off = int(round(y1 * s)) - y1                          # 아래 끝(y1)을 그 자리에 고정
            can = Image.new("RGBA", (W, H)); can.paste(li, (0, -off))
            c = np.asarray(can); mk = c[..., 3] > 127
            dd[mk] = c[..., :3][mk]; mm |= mk
        out.append((dd, mm))
    return out


def out_dir(pic, var=""): return cut_dir(pic) + ("" if not var else os.sep + var + "판")


def cut_convert(pic, W=832, n=89, var=""):
    H = W * 3 // 4; H -= H % 16; name = "cut_" + pic + ("_" + var if var else ""); d = out_dir(pic, var); os.makedirs(d, exist_ok=True)
    log("[%s] 변환 시작 — 덧칠 배경 고정 · 참고 둘 · 지시 강 · %dx%d · %d장(초당 %d) · 숨쉬기 ±%.1f%%" % (pic, W, H, n, FPS, BREATH * 100))
    paint = cut_paint(pic)
    if not os.path.exists(paint): log("[%s] 덧칠 배경 없음: %s" % (pic, paint)); return 3
    if not comfy.start(): log("[%s] 그림 프로그램이 안 켜짐" % pic); return 2
    bgc = np.asarray(L(paint, W, H)); ims, ms = [], []
    for dd, mm in cut_layers(pic, W, H, n):
        m = grow(mm, 8); a = bgc.copy(); dx = dd.copy(); dx[dx.max(-1) < 12] = 127; a[m] = dx[m]
        ims.append(Image.fromarray(a)); ms.append(Image.fromarray((m * 255).astype(np.uint8)).convert("RGB"))
    def wr(imgs, nm):
        tmp = os.path.join(d, "_임시_" + nm); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
        for i, im in enumerate(imgs): im.save(os.path.join(tmp, "c%04d.png" % i))
        V1.make_mp4(os.path.join(tmp, "c%04d.png"), os.path.join(comfy.COMFY, "input", nm + ".mp4"), FPS); shutil.rmtree(tmp, ignore_errors=True); return nm + ".mp4"
    vids = {"inpaint": wr(ims, "vace3_%s_inpaint" % name), "mask": wr(ms, "vace3_%s_mask" % name)}
    refimg = ref_canvas(W, H); comfy.free(); time.sleep(3)
    wf = V2.workflow(name, W, H, "나", "둘", "강", vids, refimg, 1203)
    desc = {"k03i": "Two people stand close together in the middle, seen from slightly above, knee-up shot. On the right, %s, stands and looks at her, breathing calmly. "
                    "On the left, %s, stands and looks at him, breathing calmly. %s. The two characters look exactly like the reference image: the man on the right and the woman on the left."}
    if pic in desc:
        txt = "%s. " % V2.STYLE_STRONG + desc[pic] % (V2.SIN, V2.SAE, V2.SCENE)
        if var == "b":   # 1판 흠: 새댁 안경·인형 둥근 머리를 따라 커진 머리털
            txt += " The woman does NOT wear glasses. Normal head size, natural hair volume, same proportions as the reference image."
            wf["5"]["inputs"]["text"] += ", woman wearing glasses, big head, huge hair, helmet hair, oversized head"
        wf["4"]["inputs"]["text"] = txt
    for nid in list(wf):
        if wf[nid]["class_type"] == "WanVaceToVideo": wf[nid]["inputs"]["length"] = n
    wf["14"]["inputs"]["filename_prefix"] = "vace3/%s" % name
    mw = V1.MemWatch(); base = mw.read(); mw.start(); t0 = time.time(); err = None; outs = None
    try: outs = comfy.run(wf, timeout=7200)
    except Exception as e: err = str(e)
    wall = time.time() - t0; mw.stop = True; time.sleep(1.2)
    rec = {"컷": pic, "판": var, "빼는말": wf["5"]["inputs"]["text"], "크기": [W, H], "장수": n, "초당": FPS, "씨앗": 1203, "지시어": wf["4"]["inputs"]["text"], "걸린초": round(wall, 1), "시간나눔": dict(comfy.LAST),
           "카드메모리_시작MB": base, "카드메모리_최대MB": mw.mx, "오류": err, "덧칠배경": paint}
    rp = os.path.join(d, "잰값_변환.json")
    if err:
        rec["그림프로그램_기록끝"] = comfy.log_tail(30); json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log("[%s] 실패(%.0f초): %s" % (pic, wall, err[:200])); comfy.free(); return 4
    files = sorted(comfy.out_path(it) for v in outs.values() for it in (v.get("images") or []) if it.get("type", "output") == "output" and str(it.get("filename", "")).startswith(name + "_"))
    raw = os.path.join(d, "칸"); shutil.rmtree(raw, ignore_errors=True); os.makedirs(raw)
    for i, f in enumerate(files): shutil.copyfile(f, os.path.join(raw, "f%03d.png" % i))
    rec["나온장수"] = len(files); comfy.free(); json.dump(rec, open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 변환 끝 — %.0f초(실행 %s초), 카드 최대 %dMB(시작 %dMB), %d장" % (pic, wall, comfy.LAST.get("실행초"), mw.mx, base, len(files)))
    cut_finish(pic, var)
    return 0


def cut_finish(pic, var=""):
    d = out_dir(pic, var); rec = json.load(open(os.path.join(d, "잰값_변환.json"), encoding="utf-8")); W, H = rec["크기"]; n = rec["장수"]
    raw = sorted(glob.glob(os.path.join(d, "칸", "f*.png"))); paint = cut_paint(pic)
    bgc = np.asarray(L(paint, W, H), dtype=np.float32); layers = cut_layers(pic, W, H, n)
    dst = os.path.join(d, "덮음_칸"); shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    for j, p in enumerate(raw):
        mm = layers[min(j, n - 1)][1]
        a = (np.asarray(Image.fromarray((grow(mm, 8) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0)[..., None]
        g = np.asarray(Image.open(p).convert("RGB").resize((W, H)), dtype=np.float32)
        Image.fromarray(np.clip(g * a + bgc * (1 - a), 0, 255).astype(np.uint8)).save(os.path.join(dst, "f%03d.png" % j))
    fr = sorted(glob.glob(os.path.join(dst, "f*.png")))
    # 재기: 떨림(인물 가림 밖 전체, 회색 앞뒤 칸) · 배경색차(덧칠판 대비, 날것) · 경계 번짐(실루엣 바깥 2~10화소)
    allm = np.zeros((H, W), bool)
    for _, mm in layers: allm |= mm
    sm = ~grow(allm, 12)
    def jit(ps):
        g = [lum(np.asarray(Image.open(p).convert("RGB"), dtype=np.float32)) for p in ps]
        return round(float(np.mean([np.abs(g[i + 1] - g[i])[sm].mean() for i in range(len(g) - 1)])), 2)
    lb = lum(bgc); br, cdl, cdr = [], [], []
    for j, p in enumerate(fr):
        if j % 4: continue
        g = np.asarray(Image.open(p).convert("RGB"), dtype=np.float32); lg = lum(g); s = layers[min(j, n - 1)][1]
        ring = grow(s, 10) & ~grow(s, 2); dlt = lg - lb; sat = g.max(-1) - g.min(-1)
        br.append(float(((dlt > 20) & (sat < 40) & (lg > 170))[ring].mean())); cdl.append(float(np.abs(g - bgc).mean(-1)[ring].mean()))
        gr = np.asarray(Image.open(raw[j]).convert("RGB").resize((W, H)), dtype=np.float32); cdr.append(float(np.abs(gr - bgc).mean(-1)[sm].mean()))
    res = {"떨림_덮음": jit(fr), "떨림_날것": jit(raw), "배경색차_날것": round(float(np.mean(cdr)), 1), "밝은테두리비율": round(float(np.mean(br)), 4),
           "밝은테두리_최대": round(float(np.max(br)), 4), "번짐색차": round(float(np.mean(cdl)), 2), "재는자리": "인물 가림(모든 칸, 12화소 넓힘) 밖, 화면의 %.1f%%" % (sm.mean() * 100)}
    json.dump(res, open(os.path.join(d, "잰값_재기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 재기 — 떨림 %s(날것 %s) · 배경색차(날것) %s · 밝은테두리 %.2f%% · 번짐색차 %s" % (pic, res["떨림_덮음"], res["떨림_날것"], res["배경색차_날것"], res["밝은테두리비율"] * 100, res["번짐색차"]))
    # 영상: 컷표 카메라(밀기 1.00→1.04)까지 넣은 1440×1080, 컷 길이 그대로 한 번 + 모음
    sec, _, cam = CUTSEC.get(pic, ("", 0, ""))[0], 0, CUTSEC.get(pic, ("", 0, ""))[2]
    tmp = os.path.join(d, "_임시_묶기"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i, p in enumerate(fr):
        im = Image.open(p).convert("RGB")
        if "밀기" in cam:
            z = 1.0 + 0.04 * (i / max(1, len(fr) - 1)); cw, ch = W / z, H / z
            im = im.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
        im.resize((1440, 1080), Image.LANCZOS).save(os.path.join(tmp, "a%04d.png" % i))
    V1.make_mp4(os.path.join(tmp, "a%04d.png"), os.path.join(d, "영상째변환_3차_%s.mp4" % pic), FPS); shutil.rmtree(tmp, ignore_errors=True)
    at = [fr[int(i * (len(fr) - 1) / 11)] for i in range(12)]
    tw, th = 320, 240; sheet = Image.new("RGB", (tw * 6, th * 2))
    for i, p in enumerate(at): sheet.paste(V1.label(Image.open(p).convert("RGB").resize((tw, th)), "%d" % (fr.index(p) + 1)), ((i % 6) * tw, (i // 6) * th))
    sheet.save(os.path.join(d, "모음_%s.jpg" % pic), quality=90)
    # 경계 확대(첫 칸)
    s = layers[0][1]; ys, xs = np.where(s); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    box = (max(0, x0 - 20), max(0, y0 - 20), min(W, x1 + 20), min(H, y1 + 20))
    Image.open(fr[0]).convert("RGB").crop(box).resize((int((box[2] - box[0]) * 2), int((box[3] - box[1]) * 2)), Image.NEAREST).save(os.path.join(d, "경계확대_%s.jpg" % pic), quality=92)
    os.makedirs(DESK, exist_ok=True); shutil.copyfile(os.path.join(d, "영상째변환_3차_%s.mp4" % pic), os.path.join(DESK, "영상째변환_3차_%s_%s%s.mp4" % (CUTSEC.get(pic, (pic,))[0], pic, ("_" + var) if var else "")))
    return res


def main(a):
    if not a: print(__doc__); return 1
    try:
        if a[0] == "컷찍기": return cut_shoot(a[1])
        if a[0] == "컷주문": return cut_order(a[1])
        if a[0] == "컷변환": return cut_convert(a[1], int(a[2]) if len(a) > 2 else 832, int(a[3]) if len(a) > 3 else 89, a[4] if len(a) > 4 else "")
        if a[0] == "컷묶기": cut_finish(a[1], a[2] if len(a) > 2 else ""); return 0
        if a[0] == "변환":
            name = a[1]; W = int(a[2]) if len(a) > 2 else 832; src = a[3] if len(a) > 3 else "점프"; ext = int(a[4]) if len(a) > 4 else 8
            return convert(name, W, src, ext, a[5] if len(a) > 5 else "옛")
        if a[0] == "배경주문": return bg_order(a[1:])
        if a[0] == "덮기": finish(a[1]); return 0
        if a[0] == "비교": return compare(a[1], a[2] if len(a) > 2 else "덮음")
    except Exception as e:
        import traceback; log("오류(%s): %s" % (" ".join(a[:2]), str(e)[:300]))
        open(os.path.join(OUT, "오류_%s.txt" % "_".join(a[:2])), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
