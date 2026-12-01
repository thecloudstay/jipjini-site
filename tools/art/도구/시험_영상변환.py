# -*- coding: utf-8 -*-
r"""영상째 변환 시험(완 2.1 VACE 1.3B) — 감독, 2026-12-02. 대표 승인 02:29.
블렌더 인형 컷(부동산앞 k03f, 24칸) 깊이 지도를 영상 하나로 묶어 넣고, 새신랑 설정 그림을 참고 그림으로 삼아
영상째 90년대 셀 애니 그림체로 바꾼다. 칸마다 따로 그린 실패판(시험움직임1202 「가」)과 떨림을 같은 방법으로 잰다.

  요청 줄로만(그래픽 카드):  {"작업":"실행","파일":"시험_영상변환","인자":["변환","1","1.0","기본"],"새치기":true}
      인자: 변환 <차수> <참고세기 0~2> <지시판 기본|설정그림|강조> [가로 640|832] [걸음 20]
  카드 안 쓰는 일(직접 돌려도 됨):  python 시험_영상변환.py 묶기 <차수>   ← 영상·비교 영상·잰값만 다시
내는 것: D:\art_train\결과\시험_영상변환\영상째변환_<차수>차.mp4 (1440×1080), 비교_3단.mp4, 잰값_<차수>차.json, 모음_<차수>차.jpg
         바탕화면 움직임시험 폴더에 두 영상 복사."""
import glob, json, os, shutil, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, CODE)
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import comfy

B = r"D:\art_train"
OUT = os.path.join(B, "결과", "시험_영상변환")
MAP = os.path.join(B, "결과", "시험_움직임", "조건")          # 인형이 들어간 조건 지도(가_mNN_깊이8 · 셀)
FAIL = os.path.join(B, "결과", "시험움직임1202", "완성")       # 칸별 정지 그림판(실패판)
REF = os.path.join(B, "규격서", "인물", "sin_기준.png")         # 새신랑 설정 그림(정면)
DESK = r"C:\Users\thecl\Desktop\움직임시험"
LOG = os.path.join(OUT, "진행.txt")
N_SRC = 24; HOLD = 2; FPS = 16          # 24칸(원래 초당 8장) → 한 칸 2번 = 초당 16장, 3초
LENGTH = N_SRC * HOLD + 1               # 완 길이는 4n+1 → 49
UNET = "wan2.1_vace_1.3B_fp16.safetensors"; TE = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"; VAE = "wan_2.1_vae.safetensors"
NOWIN = 0x08000000 if os.name == "nt" else 0

STYLE = "1990s retro cel animation, anime style, thick black outlines, flat color, simple two-tone cel shading, round face, big round eyes, pastel colors"
SCENE = "a quiet street in front of a small real estate agency shop, bright daylight, static camera"
SIN = {"기본": "a young man with black short swept-up hair, rectangular black-framed glasses, navy blue hoodie, grey sweatpants, black slippers",
       "설정그림": "a young man with black short swept-up hair, glasses, light green hoodie, dark grey pants, white shoes, same character as the reference image",
       "강조": "a young man (same face and hairstyle as the reference image), black short swept-up hair, (rectangular black-framed glasses), navy blue hoodie, grey sweatpants, black slippers"}
SAE = "a young woman with brown bob cut and blunt bangs, thick eyebrows, cream cable-knit sweater, mint green pants, pink slippers"
NEG = ("realistic, photo, 3d render, cgi, gradient, soft shading, sketch, blurry, low quality, worst quality, jpeg artifacts, deformed, "
       "extra fingers, bad hands, bad anatomy, flickering, changing clothes, changing face, text, watermark, 色调艳丽，过曝，静态，细节模糊不清，字幕，"
       "最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合")


def log(m):
    os.makedirs(OUT, exist_ok=True)
    open(LOG, "a", encoding="utf-8").write(time.strftime("%H:%M ") + m + "\n")


def ff():
    try:
        import layer_motion
        e = layer_motion.ffmpeg_exe()
        if e: return e
    except Exception: pass
    return shutil.which("ffmpeg")


def src_frames(kind):
    """kind: 깊이8 | 셀 → 칸 번호 1..24 의 조건 그림 경로."""
    return [os.path.join(MAP, "가_m%02d_%s.png" % (k, kind)) for k in range(1, N_SRC + 1)]


def fail_frames():
    out = {}
    for k in range(1, N_SRC + 1):
        p = os.path.join(FAIL, "시험움직임1202-가-m%02d.png" % k)
        if os.path.exists(p): out[k] = p
    return out


def make_mp4(pattern, dst, fps, extra=None):
    cmd = [ff(), "-y", "-loglevel", "error", "-framerate", str(fps), "-i", pattern] + (extra or []) + \
          ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12", "-preset", "medium", dst]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NOWIN)
    if r.returncode: raise RuntimeError("ffmpeg 실패: " + (r.stderr or "")[-400:])


# ---------- 1. 준비 ----------
def prepare(n, W, H):
    tmp = os.path.join(OUT, "_임시_조건%d" % n); os.makedirs(tmp, exist_ok=True)
    i = 0
    srcs = src_frames("깊이8")
    for p in srcs:
        im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
        for _ in range(HOLD):
            im.save(os.path.join(tmp, "c%04d.png" % i)); i += 1
    Image.open(srcs[-1]).convert("RGB").resize((W, H), Image.LANCZOS).save(os.path.join(tmp, "c%04d.png" % i))   # 49번째 = 마지막 칸 한 번 더
    vid = "vace_depth_%d.mp4" % n
    make_mp4(os.path.join(tmp, "c%04d.png"), os.path.join(comfy.COMFY, "input", vid), FPS)
    # 참고 그림: 흰 바탕 W×H 에 높이 맞춰 가운데
    ref = Image.open(REF).convert("RGBA"); s = (H * 0.95) / ref.height
    ref = ref.resize((max(1, int(ref.width * s)), max(1, int(ref.height * s))), Image.LANCZOS)
    can = Image.new("RGB", (W, H), (255, 255, 255)); can.paste(ref, ((W - ref.width) // 2, (H - ref.height) // 2), ref)
    os.makedirs(os.path.join(comfy.COMFY, "input", "jj"), exist_ok=True)
    can.save(os.path.join(comfy.COMFY, "input", "jj", "vace_ref_sin_%dx%d.png" % (W, H)))
    return vid, "jj/vace_ref_sin_%dx%d.png" % (W, H)


def prompt_of(var):
    return "%s. On the right, %s, jumps in place with both arms raised. On the left, %s, stands and watches him. %s." % (
        STYLE, SIN.get(var, SIN["기본"]), SAE, SCENE)


def workflow(n, W, H, strength, var, steps, vid, ref, seed):
    return {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": UNET, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": TE, "type": "wan"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_of(var), "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": NEG, "clip": ["2", 0]}},
        "6": {"class_type": "LoadImage", "inputs": {"image": ref}},
        "7": {"class_type": "LoadVideo", "inputs": {"file": vid}},
        "8": {"class_type": "GetVideoComponents", "inputs": {"video": ["7", 0]}},
        "9": {"class_type": "WanVaceToVideo", "inputs": {"positive": ["4", 0], "negative": ["5", 0], "vae": ["3", 0], "width": W, "height": H,
                                                       "length": LENGTH, "batch_size": 1, "strength": strength,
                                                       "control_video": ["8", 0], "reference_image": ["6", 0]}},
        "10": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
        "11": {"class_type": "KSampler", "inputs": {"model": ["10", 0], "seed": seed, "steps": steps, "cfg": 6.0, "sampler_name": "uni_pc",
                                                  "scheduler": "simple", "positive": ["9", 0], "negative": ["9", 1], "latent_image": ["9", 2], "denoise": 1.0}},
        "12": {"class_type": "TrimVideoLatent", "inputs": {"samples": ["11", 0], "trim_amount": ["9", 3]}},
        "13": {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}},
        "14": {"class_type": "SaveImage", "inputs": {"images": ["13", 0], "filename_prefix": "vace_test/n%d" % n}},
    }


class MemWatch(threading.Thread):
    """3060 의 쓰는 메모리(MB)를 1초마다 재서 최댓값(카드 전체 — 다른 프로그램 몫 포함)."""
    def __init__(self):
        super().__init__(daemon=True); self.mx = 0; self.base = None; self.stop = False
    def read(self):
        o = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                           timeout=20, creationflags=NOWIN).stdout
        for l in o.splitlines():
            if "3060" in l: return int(l.rsplit(",", 1)[1])
        return 0
    def run(self):
        while not self.stop:
            try:
                v = self.read(); self.mx = max(self.mx, v)
                if self.base is None: self.base = v
            except Exception: pass
            time.sleep(1)


def convert(n, strength, var, W, steps):
    H = W * 3 // 4; H -= H % 16
    os.makedirs(OUT, exist_ok=True)
    log("%d차 변환 시작 — %dx%d, %d장(초당 %d), 참고세기 %.2f, 지시판 %s, 걸음 %d" % (n, W, H, LENGTH, FPS, strength, var, steps))
    if not comfy.start(): log("%d차: 그림 프로그램이 안 켜짐" % n); return 2
    miss = [c for c in ("WanVaceToVideo", "TrimVideoLatent", "LoadVideo", "GetVideoComponents") if not comfy.has_node(c)]
    if miss: log("%d차: 마디 없음 %s — 멈춤" % (n, miss)); return 3
    vid, ref = prepare(n, W, H)
    comfy.free(); time.sleep(3)
    mw = MemWatch(); base = mw.read(); mw.start()
    t0 = time.time(); err = None; outs = None
    try: outs = comfy.run(workflow(n, W, H, strength, var, steps, vid, ref, 1202 + n), timeout=5400)
    except Exception as e: err = str(e)
    wall = time.time() - t0; mw.stop = True; time.sleep(1.2)
    rec = {"차수": n, "크기": [W, H], "장수": LENGTH, "초당": FPS, "참고세기": strength, "지시판": var, "걸음": steps,
           "지시어": prompt_of(var), "걸린초_넣고받기까지": round(wall, 1), "시간나눔": dict(comfy.LAST),
           "카드메모리_시작MB": base, "카드메모리_최대MB": mw.mx, "오류": err}
    if err:
        rec["그림프로그램_기록끝"] = comfy.log_tail(30)
        json.dump(rec, open(os.path.join(OUT, "잰값_%d차.json" % n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log("%d차 실패(%.0f초): %s" % (n, wall, err[:200])); return 4
    files = []
    for v in outs.values():
        for it in v.get("images", []) or []:
            if it.get("type", "output") == "output" and str(it.get("filename", "")).startswith("n%d_" % n): files.append(comfy.out_path(it))   # 미리보기(임시) 그림 빼기
    files.sort()
    if os.path.isdir(os.path.join(OUT, "%d차_칸" % n)): shutil.rmtree(os.path.join(OUT, "%d차_칸" % n), ignore_errors=True)
    dst = os.path.join(OUT, "%d차_칸" % n); os.makedirs(dst, exist_ok=True)
    for i, f in enumerate(files): shutil.copyfile(f, os.path.join(dst, "f%03d.png" % i))
    rec["나온장수"] = len(files)
    comfy.free()
    json.dump(rec, open(os.path.join(OUT, "잰값_%d차.json" % n), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("%d차 변환 끝 — %.0f초(실행 %s초), 카드 최대 %dMB(시작 %dMB), %d장" % (n, wall, comfy.LAST.get("실행초"), mw.mx, base, len(files)))
    return pack(n)


# ---------- 2. 묶기·재기(카드 안 씀) ----------
def font(sz):
    for p in (r"C:\Windows\Fonts\malgunbd.ttf", r"C:\Windows\Fonts\malgun.ttf"):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def label(im, text):
    d = ImageDraw.Draw(im); f = font(max(14, im.height // 22))
    x, y = 8, 6; bb = d.textbbox((x, y), text, font=f)
    d.rectangle((bb[0] - 4, bb[1] - 3, bb[2] + 4, bb[3] + 3), fill=(0, 0, 0)); d.text((x, y), text, font=f, fill=(255, 255, 255))
    return im


def static_mask(W, H):
    """가만히 있는 배경 자리: 24칸 깊이 지도에서 칸 사이 변화가 거의 없는 곳(인형이 지나간 자리·그 둘레 빼고)."""
    st = np.stack([np.asarray(Image.open(p).convert("L").resize((W, H), Image.BILINEAR), dtype=np.int16) for p in src_frames("깊이8")])
    moving = (st.max(0) - st.min(0)) > 2
    m = Image.fromarray((moving * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter", fromlist=["MaxFilter"]).MaxFilter(15))
    return np.asarray(m) == 0


def jitter(paths, mask, W, H):
    """앞뒤 칸 차이 평균(회색 0~255, 가만히 있는 배경 자리만)."""
    g = [np.asarray(Image.open(p).convert("L").resize((W, H), Image.BILINEAR), dtype=np.float32) for p in paths]
    d = [float(np.abs(g[i + 1] - g[i])[mask].mean()) for i in range(len(g) - 1)]
    return (round(float(np.mean(d)), 2) if d else None), [round(x, 2) for x in d]


def pack(n):
    rec_p = os.path.join(OUT, "잰값_%d차.json" % n)
    rec = json.load(open(rec_p, encoding="utf-8")) if os.path.exists(rec_p) else {"차수": n}
    fr = []
    for p in sorted(glob.glob(os.path.join(OUT, "%d차_칸" % n, "f*.png"))):
        try: Image.open(p).verify(); fr.append(p)
        except Exception: pass          # 그림 아닌 것(불러오기 마디 미리보기 영상이 섞였던 일) 빼기
    if not fr: log("%d차 묶기: 칸 없음" % n); return 5
    W, H = 640, 480
    # 잰다
    mask = static_mask(W, H)
    at = [fr[min(len(fr) - 1, k * HOLD)] for k in range(N_SRC)]          # 원래 24칸 자리
    v_j, v_list = jitter(at, mask, W, H)
    v_all, _ = jitter(fr[:N_SRC * HOLD], mask, W, H)
    fl = fail_frames(); keys = sorted(fl)
    f_j, f_list = jitter([fl[k] for k in keys], mask, W, H) if len(keys) > 1 else (None, [])
    c_j, _ = jitter(src_frames("셀"), mask, W, H)
    rec["떨림"] = {"방법": "인형이 지나간 자리를 뺀 가만히 있는 배경 자리(깊이 지도 24칸 변화 2 이하, 둘레 15화소 넓힘)에서 640×480 회색 앞뒤 칸 절대차 평균",
                 "배경자리_비율": round(float(mask.mean()), 3),
                 "영상째변환_24칸": v_j, "영상째변환_48장": v_all, "칸별정지그림_가": f_j, "칸별정지그림_칸수": len(keys),
                 "블렌더원화면_셀": c_j, "영상째변환_칸별": v_list, "칸별정지그림_칸별": f_list}
    json.dump(rec, open(rec_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # 모음 그림(24칸 자리)
    tw, th = 320, 240; sheet = Image.new("RGB", (tw * 6, th * 4), (0, 0, 0))
    for i, p in enumerate(at):
        sheet.paste(label(Image.open(p).convert("RGB").resize((tw, th)), "%d" % (i + 1)), ((i % 6) * tw, (i // 6) * th))
    sheet.save(os.path.join(OUT, "모음_%d차.jpg" % n), quality=90)
    # 영상째변환_N차.mp4 (1440×1080, 초당 16, 세 번 반복)
    tmp = os.path.join(OUT, "_임시_묶기%d" % n); os.makedirs(tmp, exist_ok=True)
    for f in glob.glob(os.path.join(tmp, "*.png")): os.remove(f)
    seq = fr[:N_SRC * HOLD] * 3
    for i, p in enumerate(seq): shutil.copyfile(p, os.path.join(tmp, "a%04d.png" % i))
    one = os.path.join(OUT, "영상째변환_%d차.mp4" % n)
    make_mp4(os.path.join(tmp, "a%04d.png"), one, FPS, ["-vf", "scale=1440:1080:flags=lanczos"])
    # 비교_3단.mp4 — 같은 시간축(초당 16, 원래 한 칸 = 2장), 각 칸 640×480 → 1920×480
    for f in glob.glob(os.path.join(tmp, "*.png")): os.remove(f)
    cel = src_frames("셀"); i = 0
    blank = Image.new("RGB", (W, H), (40, 40, 40))
    for rep in range(3):
        for j in range(N_SRC * HOLD):
            k = j // HOLD + 1
            a = label(Image.open(cel[k - 1]).convert("RGB").resize((W, H)), "블렌더 원화면(인형)")
            b = label(Image.open(fl[k]).convert("RGB").resize((W, H)) if k in fl else blank.copy(), "칸별 정지 그림(가)" + ("" if k in fl else " — 아직 없음"))
            c = label(Image.open(fr[j]).convert("RGB").resize((W, H)), "영상째 변환 %d차" % n)
            row = Image.new("RGB", (W * 3, H)); row.paste(a, (0, 0)); row.paste(b, (W, 0)); row.paste(c, (W * 2, 0))
            row.save(os.path.join(tmp, "a%04d.png" % i)); i += 1
    cmp_ = os.path.join(OUT, "비교_3단.mp4")
    make_mp4(os.path.join(tmp, "a%04d.png"), cmp_, FPS)
    shutil.copyfile(cmp_, os.path.join(OUT, "비교_3단_%d차.mp4" % n))
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(os.path.join(OUT, "_임시_조건%d" % n), ignore_errors=True)
    try:
        os.makedirs(DESK, exist_ok=True)
        for f in (one, cmp_): shutil.copyfile(f, os.path.join(DESK, os.path.basename(f)))
    except Exception as e: log("바탕화면 복사 실패: %s" % e)
    log("%d차 묶기 끝 — 떨림 영상째 %s · 칸별정지 %s(%d칸) · 원화면 %s" % (n, v_j, f_j, len(keys), c_j))
    return 0


def main(a):
    if not a: print(__doc__); return 1
    if a[0] == "변환":
        n = int(a[1]) if len(a) > 1 else 1
        s = float(a[2]) if len(a) > 2 else 1.0
        var = a[3] if len(a) > 3 else "기본"
        W = int(a[4]) if len(a) > 4 else 640
        steps = int(a[5]) if len(a) > 5 else 20
        try: return convert(n, s, var, W, steps)
        except Exception as e:
            import traceback; log("%d차 오류: %s" % (n, str(e)[:300])); open(os.path.join(OUT, "오류_%d차.txt" % n), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    if a[0] == "묶기": return pack(int(a[1]) if len(a) > 1 else 1)
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
