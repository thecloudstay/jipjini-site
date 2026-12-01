# -*- coding: utf-8 -*-
r"""영상째 변환 2차 시험(완 2.1 VACE 1.3B) — 감독 지시 기록\시험_영상변환_2차_지시.md, 2026-12-02 03:05.
1차 프로그램(시험_영상변환.py)은 고치지 않고 가져다 쓰기만 한다. 같은 컷(부동산앞 낮 k03f, 24칸).

  요청 줄로만(그래픽 카드):
    {"작업":"실행","파일":"시험_영상변환2","인자":["변환","<이름>","<배경 가|나|깊이>","<참고 옛|둘>","<지시 기본|강>","<가로 640|832>","<조건 원|점프>"],"새치기":true}
    {"작업":"실행","파일":"시험_영상변환2","인자":["찍기"],"새치기":true}     ← 블렌더: 엉덩이 높이를 살려(발 높이만큼 바닥높이를 올림) 24칸 다시 찍기 + 조건 지도
  카드 안 쓰는 일:  python 시험_영상변환2.py 재기 <이름…>   ← 떨림·세트 일치 다시 재기 / 비교 <이름>  ← 최종 비교 영상
배경 방식
  깊이: 1차와 같음(깊이만)
  가  : 깊이(세기 1.0) + 블렌더 색 원화면(인형 자리는 회색으로 비움, 세기 0.8)을 두 겹 조건으로 쌓음(그림 프로그램이 조건 여러 겹을 더함)
  나  : 배경은 블렌더 배경 원화면(합격장부 k03f 배우 층이 깔린 바로 그 배경)을 고정(가림 0 = 그대로 둠), 인물 가림 자리만 깊이를 넣어 새로 그림.
        나온 칸에 배경을 다시 덮어(가장자리 흐림) 배경은 한 화소도 안 바뀌게 함.
"""
import glob, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, CODE)
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import comfy
import 시험_영상변환 as V1

B = r"D:\art_train"
OUT = os.path.join(B, "결과", "시험_영상변환", "2차")
OUT1 = os.path.join(B, "결과", "시험_영상변환")
COND0 = os.path.join(B, "결과", "시험_움직임", "조건")          # 1차와 같은 조건 지도
COND_J = os.path.join(OUT, "조건_점프")                          # 엉덩이 높이를 살려 다시 찍은 조건 지도
MAPS_J = os.path.join(OUT, "지도_점프")
FAIL = V1.FAIL
DESK = V1.DESK
LOG = os.path.join(OUT, "진행.txt")
N_SRC, HOLD, FPS, LENGTH = V1.N_SRC, V1.HOLD, V1.FPS, V1.LENGTH
UNET, TE, VAE = V1.UNET, V1.TE, V1.VAE
REF_OLD = V1.REF
REF_SIN = os.path.join(B, "결과", "판9_rang", "완성", "판9-rang.png")        # 규격서(사각 안경·남색 후드·회색 바지·검은 슬리퍼)에 맞는 정면 그림
REF_SAE = os.path.join(B, "규격서", "인물", "sae_기준_판9c.png")             # 규격서(분홍 슬리퍼)에 맞는 새댁 정면 그림

STYLE = V1.STYLE
STYLE_STRONG = ("1990s retro cel animation, 90s TV anime screenshot, hand-drawn cel, bold thick black outlines on everything, "
                "flat solid colors, hard-edged two-tone cel shading, no gradients, limited pastel palette, simple shapes, round face, big round eyes")
NEG = V1.NEG
NEG_STRONG = NEG + ", smooth shading, soft gradient, glossy, shiny, bloom, modern anime, digital painting, detailed rendering, airbrush, 3d, cgi, plastic"
SIN = V1.SIN["기본"]; SAE = V1.SAE
SCENE = V1.SCENE


def log(m):
    os.makedirs(OUT, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + m + "\n")
    print(m, flush=True)


def cond_dir(src): return COND_J if src == "점프" else COND0


def frames(src, kind):
    return [os.path.join(cond_dir(src), "%s.png" % (kind % k)) for k in range(1, N_SRC + 1)]


def bg_cel(src):
    return os.path.join(cond_dir(src), "나_배경_셀.png")


def L(p, W, H, mode="RGB", rs=Image.LANCZOS): return Image.open(p).convert(mode).resize((W, H), rs)


def grow(m, n):
    if n <= 0: return m
    return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * n + 1))) > 127


def actor_mask(src, k, W, H, extra):
    """k 칸(1..24) 인물 가림(블렌더 가림 + extra 화소 넓힘) bool."""
    m = np.asarray(L(os.path.join(cond_dir(src), "나_m%02d_가림.png" % k), W, H, "L", Image.NEAREST)) > 127
    return grow(m, extra)


# ---------- 1. 조건 영상 만들기 ----------
def seq_write(imgs, name, W, H):
    tmp = os.path.join(OUT, "_임시_" + name); os.makedirs(tmp, exist_ok=True)
    for f in glob.glob(os.path.join(tmp, "*.png")): os.remove(f)
    i = 0
    for im in imgs:
        for _ in range(HOLD): im.save(os.path.join(tmp, "c%04d.png" % i)); i += 1
    imgs[-1].save(os.path.join(tmp, "c%04d.png" % i))
    V1.make_mp4(os.path.join(tmp, "c%04d.png"), os.path.join(comfy.COMFY, "input", name + ".mp4"), FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    return name + ".mp4"


def ref_canvas(kind, W, H):
    can = Image.new("RGB", (W, H), (255, 255, 255))
    def put(p, cx):
        r = Image.open(p).convert("RGBA"); s = (H * 0.95) / r.height
        r = r.resize((max(1, int(r.width * s)), max(1, int(r.height * s))), Image.LANCZOS)
        bgw = Image.new("RGBA", r.size, (255, 255, 255, 255)); bgw.alpha_composite(r)
        can.paste(bgw.convert("RGB"), (int(cx - r.width / 2), (H - r.height) // 2))
    if kind == "둘":                 # 화면 자리와 같게: 왼쪽 새댁 · 오른쪽 새신랑
        put(REF_SAE, W * 0.27); put(REF_SIN, W * 0.73)
    else:
        put(REF_OLD, W / 2)
    os.makedirs(os.path.join(comfy.COMFY, "input", "jj"), exist_ok=True)
    rel = "jj/vace2_ref_%s_%dx%d.png" % ({"둘": "two", "옛": "old"}.get(kind, "old"), W, H)
    can.save(os.path.join(comfy.COMFY, "input", rel)); can.save(os.path.join(OUT, "참고그림_%s_%dx%d.png" % (kind, W, H)))
    return rel


def prepare(name, bg, src, W, H):
    """→ {"depth": 영상, "color": 영상|None, "inpaint": 영상|None, "mask": 영상|None}"""
    out = {}
    dep = [L(p, W, H) for p in frames(src, "가_m%02d_깊이8")]
    if bg in ("깊이", "가"):
        out["depth"] = seq_write(dep, "vace2_%s_depth" % name, W, H)
    if bg == "가":
        cols = []
        for k, p in enumerate(frames(src, "가_m%02d_셀"), 1):
            a = np.asarray(L(p, W, H)).copy(); m = actor_mask(src, k, W, H, 4); a[m] = 127   # 인형 자리 = 정보 없음(회색)
            cols.append(Image.fromarray(a))
        out["color"] = seq_write(cols, "vace2_%s_color" % name, W, H)
    if bg == "나":
        bgc = np.asarray(L(bg_cel(src), W, H)); ims, ms = [], []
        for k in range(1, N_SRC + 1):
            m = actor_mask(src, k, W, H, 8)
            d = np.asarray(dep[k - 1]).copy(); d[d.max(-1) < 12] = 127      # 블렌더 배경 깊이의 빈 곳(인형 둘레 검은 띠) → 중간 회색
            a = bgc.copy(); a[m] = d[m]                                      # 가림 자리 = 깊이(배경 자리 깊이 포함), 밖 = 배경 원화면
            ims.append(Image.fromarray(a)); ms.append(Image.fromarray((m * 255).astype(np.uint8)).convert("RGB"))
        out["inpaint"] = seq_write(ims, "vace2_%s_inpaint" % name, W, H)
        out["mask"] = seq_write(ms, "vace2_%s_mask" % name, W, H)
    return out


def prompt_of(ref, txt):
    st = STYLE_STRONG if txt == "강" else STYLE
    p = "%s. On the right, %s, jumps in place with both arms raised. On the left, %s, stands and watches him. %s." % (st, SIN, SAE, SCENE)
    if ref == "둘": p += " The two characters look exactly like the reference image: the man on the right and the woman on the left."
    return p


def workflow(name, W, H, bg, ref, txt, vids, refimg, seed, steps=20):
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": UNET, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": TE, "type": "wan"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_of(ref, txt), "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG_STRONG if txt == "강" else NEG, "clip": ["2", 0]}},
        "6": {"class_type": "LoadImage", "inputs": {"image": refimg}},
        "10": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
    }
    def vid(nid, f):
        wf[nid] = {"class_type": "LoadVideo", "inputs": {"file": f}}
        wf[nid + "c"] = {"class_type": "GetVideoComponents", "inputs": {"video": [nid, 0]}}
        return [nid + "c", 0]
    def vace(nid, pos, neg, ctrl, strength, mask=None):
        inp = {"positive": pos, "negative": neg, "vae": ["3", 0], "width": W, "height": H, "length": LENGTH, "batch_size": 1,
               "strength": strength, "control_video": ctrl, "reference_image": ["6", 0]}
        if mask: inp["control_masks"] = mask
        wf[nid] = {"class_type": "WanVaceToVideo", "inputs": inp}
        return nid
    if bg in ("깊이", "가"):
        last = vace("20", ["4", 0], ["5", 0], vid("30", vids["depth"]), 1.0)
        if bg == "가":
            last = vace("21", [last, 0], [last, 1], vid("31", vids["color"]), 0.8)
    else:   # 나
        mv = vid("32", vids["mask"])
        wf["33"] = {"class_type": "ImageToMask", "inputs": {"image": mv, "channel": "red"}}
        last = vace("20", ["4", 0], ["5", 0], vid("34", vids["inpaint"]), 1.0, ["33", 0])
    wf["11"] = {"class_type": "KSampler", "inputs": {"model": ["10", 0], "seed": seed, "steps": steps, "cfg": 6.0, "sampler_name": "uni_pc",
                                                     "scheduler": "simple", "positive": [last, 0], "negative": [last, 1], "latent_image": [last, 2], "denoise": 1.0}}
    wf["12"] = {"class_type": "TrimVideoLatent", "inputs": {"samples": ["11", 0], "trim_amount": [last, 3]}}
    wf["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}}
    wf["14"] = {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": "vace2/%s" % name}}
    return wf


def convert(name, bg, ref, txt, W, src):
    H = W * 3 // 4; H -= H % 16
    log("[%s] 변환 시작 — 배경 %s · 참고 %s · 지시 %s · %dx%d · 조건 %s" % (name, bg, ref, txt, W, H, src))
    if not comfy.start(): log("[%s] 그림 프로그램이 안 켜짐" % name); return 2
    vids = prepare(name, bg, src, W, H); refimg = ref_canvas(ref, W, H)
    comfy.free(); time.sleep(3)
    mw = V1.MemWatch(); base = mw.read(); mw.start()
    t0 = time.time(); err = None; outs = None
    try: outs = comfy.run(workflow(name, W, H, bg, ref, txt, vids, refimg, 1203), timeout=5400)
    except Exception as e: err = str(e)
    wall = time.time() - t0; mw.stop = True; time.sleep(1.2)
    rec = {"이름": name, "배경": bg, "참고": ref, "지시": txt, "크기": [W, H], "조건": src, "장수": LENGTH, "초당": FPS, "씨앗": 1203,
           "지시어": prompt_of(ref, txt), "걸린초": round(wall, 1), "시간나눔": dict(comfy.LAST), "카드메모리_시작MB": base, "카드메모리_최대MB": mw.mx, "오류": err}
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
    if bg == "나": overlay(name, src, W, H)
    measure([name]); movie(name)
    return 0


def overlay(name, src, W, H):
    """나: 나온 칸 위에 배경 원화면을 다시 덮음(가림 자리만 나온 그림, 가장자리 3화소 흐림) → <이름>_덮음_칸."""
    raw = sorted(glob.glob(os.path.join(OUT, "%s_칸" % name, "f*.png")))
    dst = os.path.join(OUT, "%s_덮음_칸" % name); shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    bgc = np.asarray(L(bg_cel(src), W, H), dtype=np.float32)
    for j, p in enumerate(raw):
        k = min(N_SRC, j // HOLD + 1)
        m = Image.fromarray((actor_mask(src, k, W, H, 8) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
        a = (np.asarray(m, dtype=np.float32) / 255.0)[..., None]
        g = np.asarray(Image.open(p).convert("RGB").resize((W, H)), dtype=np.float32)
        Image.fromarray(np.clip(g * a + bgc * (1 - a), 0, 255).astype(np.uint8)).save(os.path.join(dst, "f%03d.png" % j))


# ---------- 2. 재기(카드 안 씀) ----------
MW, MH = 640, 480


def static_mask():
    """가만히 있는 배경 자리 — 1차 조건과 점프 조건(있으면) 둘 다에서 24칸 깊이 변화 2 이하, 둘레 15화소 넓혀 뺌."""
    mv = np.zeros((MH, MW), bool)
    for d in [COND0] + ([COND_J] if os.path.exists(os.path.join(COND_J, "가_m24_깊이8.png")) else []):
        st = np.stack([np.asarray(L(os.path.join(d, "가_m%02d_깊이8.png" % k), MW, MH, "L", Image.BILINEAR), dtype=np.int16) for k in range(1, N_SRC + 1)])
        mv |= (st.max(0) - st.min(0)) > 2
    return ~grow(mv, 7)


def edges(img):
    g = np.asarray(img.convert("L").resize((MW, MH), Image.BILINEAR), dtype=np.float32)
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return np.hypot(gx, gy) > 24


def set_match(paths, smask):
    """세트 일치: 블렌더 배경 윤곽(배경 원화면 셀에서 같은 방법으로 뽑은 선) 중 결과 그림 선이 3화소 안에 있는 비율(겹침) · 결과 선 중 블렌더 선 3화소 안 비율(정확) · 배경 색 차이."""
    ref_e = edges(Image.open(bg_cel("원"))) & smask
    ref_near = grow(ref_e, 3)
    bgc = np.asarray(L(bg_cel("원"), MW, MH), dtype=np.float32)
    rc, pr, cd = [], [], []
    for p in paths:
        im = Image.open(p).convert("RGB"); e = edges(im) & smask
        rc.append(float((grow(e, 3) & ref_e).sum() / max(1, ref_e.sum())))
        pr.append(float((e & ref_near).sum() / max(1, e.sum())))
        a = np.asarray(im.resize((MW, MH)), dtype=np.float32); cd.append(float(np.abs(a - bgc).mean(-1)[smask].mean()))
    r, q = float(np.mean(rc)), float(np.mean(pr))
    return {"윤곽겹침": round(r, 3), "선정확": round(q, 3), "세트일치": round(2 * r * q / max(1e-9, r + q), 3), "배경색차": round(float(np.mean(cd)), 1)}


def jitter(paths, smask):
    g = [np.asarray(Image.open(p).convert("L").resize((MW, MH), Image.BILINEAR), dtype=np.float32) for p in paths]
    d = [float(np.abs(g[i + 1] - g[i])[smask].mean()) for i in range(len(g) - 1)]
    return round(float(np.mean(d)), 2), [round(x, 2) for x in d]


def run_frames(name):
    """이름 → 원래 24칸 자리 그림 경로(나는 덮은 판). 1차·블렌더·칸별정지도 같은 이름으로 부름."""
    if name == "블렌더": return [os.path.join(COND0, "가_m%02d_셀.png" % k) for k in range(1, N_SRC + 1)]
    if name == "블렌더배경": return [bg_cel("원")] * N_SRC
    if name == "칸별정지": return [os.path.join(FAIL, "시험움직임1202-가-m%02d.png" % k) for k in range(1, N_SRC + 1)]
    d = os.path.join(OUT1, "1차_칸") if name == "1차" else (os.path.join(OUT, name[:-3] + "_칸") if name.endswith("_날것") else
                                                         (os.path.join(OUT, name + "_덮음_칸") if os.path.isdir(os.path.join(OUT, name + "_덮음_칸")) else os.path.join(OUT, name + "_칸")))
    fr = []
    for p in sorted(glob.glob(os.path.join(d, "f*.png"))):
        try: Image.open(p).verify(); fr.append(p)
        except Exception: pass
    return [fr[min(len(fr) - 1, k * HOLD)] for k in range(N_SRC)] if fr else []


def measure(names):
    sm = static_mask(); tbl_p = os.path.join(OUT, "잰값_모음.json")
    am = np.zeros((MH, MW), bool)                       # 세트 일치는 인물 가림 자리(24칸·두 조건 모두, 8화소 넓힘)를 뺀 순수 배경 자리에서
    for src in ["원"] + (["점프"] if os.path.exists(os.path.join(COND_J, "나_m24_가림.png")) else []):
        for k in range(1, N_SRC + 1): am |= actor_mask(src, k, MW, MH, 8)
    bm = sm & ~am
    tbl = json.load(open(tbl_p, encoding="utf-8")) if os.path.exists(tbl_p) else {}
    tbl["_방법"] = {"배경자리": "1차·점프 조건 깊이 24칸 변화 2 이하(둘레 7화소 넓혀 뺌), 640×480, 화면의 %.1f%%" % (sm.mean() * 100),
                  "세트일치_자리": "배경 자리에서 인물 가림 자리를 모두 뺀 곳, 화면의 %.1f%%" % (bm.mean() * 100),
                  "떨림": "배경 자리 회색 앞뒤 칸 절대차 평균(원래 24칸 자리, 0~255)",
                  "윤곽겹침": "블렌더 배경 원화면의 선(밝기 기울기>24) 중 결과 그림 선이 3화소 안에 있는 비율(1에 가까울수록 세트 선을 따름)",
                  "선정확": "결과 그림 배경 자리 선 중 블렌더 선 3화소 안 비율(낮으면 세트에 없는 것을 그려 넣음)", "세트일치": "윤곽겹침과 선정확의 조화평균",
                  "배경색차": "배경 자리 RGB 평균 절대차(블렌더 배경 원화면 대비, 0~255)"}
    for n in names:
        ps = run_frames(n)
        if len(ps) < N_SRC: log("재기: %s 칸 없음" % n); continue
        j, jl = jitter(ps, sm); s = set_match(ps, bm)
        tbl[n] = dict(떨림=j, **s, 떨림_칸별=jl)
        if os.path.isdir(os.path.join(OUT, n + "_덮음_칸")):
            raw = run_frames(n + "_날것"); j2, _ = jitter(raw, sm); s2 = set_match(raw, bm); tbl[n + "_날것"] = dict(떨림=j2, **s2)
    json.dump(tbl, open(tbl_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for n in names:
        if n in tbl: log("재기 %s — 떨림 %s · 세트일치 %s(윤곽겹침 %s · 선정확 %s) · 배경색차 %s" % (n, tbl[n]["떨림"], tbl[n]["세트일치"], tbl[n]["윤곽겹침"], tbl[n]["선정확"], tbl[n]["배경색차"]))
    return tbl


def all_frames(name):
    d = os.path.join(OUT1, "1차_칸") if name == "1차" else (os.path.join(OUT, name + "_덮음_칸") if os.path.isdir(os.path.join(OUT, name + "_덮음_칸")) else os.path.join(OUT, name + "_칸"))
    fr = []
    for p in sorted(glob.glob(os.path.join(d, "f*.png"))):
        try: Image.open(p).verify(); fr.append(p)
        except Exception: pass
    return fr[:N_SRC * HOLD]


def movie(name):
    """<이름>: 1440×1080 영상(3번 반복) + 24칸 모음."""
    fr = all_frames(name)
    if not fr: return
    tmp = os.path.join(OUT, "_임시_묶기_" + name); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    for i, p in enumerate(fr * 3): shutil.copyfile(p, os.path.join(tmp, "a%04d.png" % i))
    V1.make_mp4(os.path.join(tmp, "a%04d.png"), os.path.join(OUT, "영상째변환_2차_%s.mp4" % name), FPS, ["-vf", "scale=1440:1080:flags=lanczos"])
    shutil.rmtree(tmp, ignore_errors=True)
    at = [fr[min(len(fr) - 1, k * HOLD)] for k in range(N_SRC)]
    tw, th = 320, 240; sheet = Image.new("RGB", (tw * 6, th * 4))
    for i, p in enumerate(at): sheet.paste(V1.label(Image.open(p).convert("RGB").resize((tw, th)), "%d" % (i + 1)), ((i % 6) * tw, (i // 6) * th))
    sheet.save(os.path.join(OUT, "모음_%s.jpg" % name), quality=90)


def compare(best, src="원"):
    """비교 영상: 블렌더 원화면 · 1차 · 2차 최선판(같은 시간축, 각 640×480 → 1920×480, 3번 반복)."""
    W, H = 640, 480
    one = all_frames("1차"); two = all_frames(best)
    cel = [os.path.join(cond_dir(src), "가_m%02d_셀.png" % k) for k in range(1, N_SRC + 1)]
    tmp = os.path.join(OUT, "_임시_비교"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); i = 0
    for rep in range(3):
        for j in range(N_SRC * HOLD):
            k = j // HOLD
            a = V1.label(L(cel[k], W, H), "블렌더 원화면(인형)" + (" — 점프 다시 찍음" if src == "점프" else ""))
            b = V1.label(L(one[min(j, len(one) - 1)], W, H), "1차(깊이만)")
            c = V1.label(L(two[min(j, len(two) - 1)], W, H), "2차 최선판(%s)" % best)
            row = Image.new("RGB", (W * 3, H)); row.paste(a, (0, 0)); row.paste(b, (W, 0)); row.paste(c, (W * 2, 0))
            row.save(os.path.join(tmp, "a%04d.png" % i)); i += 1
    dst = os.path.join(OUT, "비교_3단_2차.mp4"); V1.make_mp4(os.path.join(tmp, "a%04d.png"), dst, FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    best_mp4 = os.path.join(OUT, "영상째변환_2차.mp4"); shutil.copyfile(os.path.join(OUT, "영상째변환_2차_%s.mp4" % best), best_mp4)
    os.makedirs(DESK, exist_ok=True)
    for f in (dst, best_mp4): shutil.copyfile(f, os.path.join(DESK, os.path.basename(f)))
    log("비교 영상 끝 — 최선판 %s, 바탕화면 복사" % best)
    return 0


# ---------- 3. 점프 다시 찍기(블렌더) ----------
def lifts():
    """동작 기록 13_39 의 24칸(15칸마다) 발 높이 → 인형 바닥높이 올림(미터). 땅 = 발 높이 가운데값, 인형 엉덩이 높이로 눈금."""
    import set_rig_core as RC
    f = os.path.join(B, "자세", "동작_원본", "13_39.bvh"); mp = RC.default_map()
    foot, hips = [], []
    for i in range(N_SRC):
        J = RC.yup_to_zup(RC.bvh_joints(f, i * 15))
        foot.append(min(J[k][2] for k in J if ("Foot" in k or "Toe" in k))); hips.append(J["Hips"][2])
    g = float(np.median(foot)); hip_u = float(np.median(hips)) - g
    s = RC.solve_person({"키": RC.height_of(mp, "sin", {}), "등신": RC.dungsin_of(mp), "자세": {"종류": "동작", "파일": f, "칸": 0, "숙임": 0, "이름": "x", "앉음": False}}, mp)
    hip_m = -float(s["sole"])
    return [round(max(0.0, (x - g)) / hip_u * hip_m, 3) for x in foot], {"땅_기록단위": round(g, 2), "엉덩이높이_기록단위": round(hip_u, 2), "인형엉덩이높이m": round(hip_m, 3)}


def shoot():
    import set_build as SB
    import 시험_움직임 as M
    M.OUT = OUT; M.MAPS = MAPS_J; M.COND = COND_J          # 모듈 값만 바꿔 부름(파일은 그대로)
    up, info = lifts(); log("점프 올림(m) 칸별: %s · %s" % (up, info))
    sp = os.path.join(B, "세트", "%s_%s.json" % (M.EP, M.PLACE)); S = SB._load(sp)
    act = SB._load(os.path.join(B, "배치_동작", "%s_%s.json" % (M.EP, M.PLACE)))
    base = next(s for s in act["장"] if s["id"] == M.PIC); c = S["컷카메라"][M.PIC]
    scenes, cams = [], []
    for i in range(N_SRC):
        s = json.loads(json.dumps(base)); s["id"] = "%s_m%02d" % (M.PIC, i + 1)
        for p in s["인물"]:
            if p["누구"] == "sin":
                p["자세"] = {"동작파일": M.BVH, "칸": i * M.STEP}
                p["바닥높이"] = float(p.get("바닥높이") or 0.0) + up[i]        # 엉덩이 높이 살리기: 발이 뜬 만큼 받침면을 올림
        scenes.append(s)
        cams.append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [SB.W0, SB.H0], "id": M.cid(i),
                     "각도": "컷 %s" % M.PIC, "컷": s["id"], "배치인물": [dict(p) for p in s["인물"]], "보는대상": list((base.get("카메라") or {}).get("보는대상") or [])})
    act_p = os.path.join(OUT, "배치_점프.json"); M._dump(act_p, {"설명": "2차 — k03f 24칸, 엉덩이 높이 살림", "공통": act.get("공통"), "장": scenes})
    J = SB.shoot_order(S, ["중간"], ["sae"], M.T); J["배우표시"] = ["sae"]; J["카메라"] = cams
    os.makedirs(MAPS_J, exist_ok=True); jp = os.path.join(MAPS_J, "촬영.json"); SB._dump(jp, J)
    led = os.path.join(B, "자산창고", "자산창고_대장.json"); t0 = time.time()
    r = SB.shoot(sp, jp, MAPS_J, "블렌더", led if os.path.exists(led) else None, {"맵핑표": None, "배치": act_p})
    sec = round(time.time() - t0, 1)
    log("점프 다시 찍기 끝 — %s %s초, 건너뜀 %s, 끝코드 %s" % (r.get("엔진"), sec, len(r.get("건너뛴컷") or []), r.get("블렌더끝코드")))
    json.dump({"올림m": up, "눈금": info, "엔진": r.get("엔진"), "초": sec}, open(os.path.join(OUT, "잰값_점프찍기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if r.get("엔진") != "블렌더": return 1
    M.maps()
    return 0


def main(a):
    if not a: print(__doc__); return 1
    try:
        if a[0] == "변환":
            name = a[1]; bg = a[2] if len(a) > 2 else "깊이"; ref = a[3] if len(a) > 3 else "옛"; txt = a[4] if len(a) > 4 else "기본"
            W = int(a[5]) if len(a) > 5 else 640; src = a[6] if len(a) > 6 else "원"
            return convert(name, bg, ref, txt, W, src)
        if a[0] == "찍기": return shoot()
        if a[0] == "재기": measure(a[1:]); return 0
        if a[0] == "영상": movie(a[1]); return 0
        if a[0] == "비교": return compare(a[1], a[2] if len(a) > 2 else "원")
    except Exception as e:
        import traceback; log("오류(%s): %s" % (" ".join(a[:2]), str(e)[:300]))
        open(os.path.join(OUT, "오류_%s.txt" % "_".join(a[:2])), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
