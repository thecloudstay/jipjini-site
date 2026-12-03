# -*- coding: utf-8 -*-
r"""기법합성 — 0등급 기법(그리기 0, 합성만)으로 같은 그림을 새 컷처럼 보이게 하는 처리기. (재사용구조설계 2026-12-03, 15번)
그림을 새로 그리지 않는다. 처리 장치로 합성하고 영상 압축은 1050(엔비디아 1번 카드, h264_nvenc -gpu 1), 안 되면 처리 장치(libx264).

  python 기법합성.py 미리보기 [출력폴더]     ← 1화 통과 그림 4컷에 기법 변주 6개 + 비교판 한 장
  python 기법합성.py 자체검사

층: 배경(1152x864) · 인물(흰 바탕 → 가장자리에서 이어진 흰색만 투명) · 앞 가림(합성 도형 또는 다른 배경의 일부).
규칙: 인물 그림은 통째 줄이기만(0.5~1.0, 나안) · 늘이기 금지. 카메라 밀기는 화면 전체 1.08배 안(가안·나안 같음, 「밀기 ±15% 안」보다 좁게).
기법(촬영기법 표 0등급과 같은 이름): 느린 밀기 · 느린 당기기 · 팬 · 흔들림 · 화면 분할 · 다중 평면 밀기 · 앞 가림 층 · 색 바꾸기(밤·회상·충격)
  · 얼굴 반 그림자 · 실루엣 · 정지+집중선 · 무늬 배경 교체 · 좌우 뒤집기 · 일부만 보여 주기(인서트, 큰 원판의 일부를 1.0배 이하로)
"""
import os, sys, json, math, subprocess, shutil, time
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = os.environ.get("JJ_ART", r"D:\art_train")
W, H, FPS = 1152, 864, 24
R = os.path.join(ROOT, "결과")
SRC = {
    "bg_식탁": R + r"\s01L배경판_E바로그릴_화그림_평가용\완성\k08e_배경_E식탁-씨2.png",
    "bg_부동산": R + r"\s01L배경판_새틀다시_화그림_평가용\완성\k03a_배경_새틀다시.png",
    "bg_거실": R + r"\s01L배경판_E바로그릴_화그림_평가용\완성\k10b_배경_E거실-씨1.png",
    "sae_k08d": R + r"\s01L배우층_D방향_화그림_평가용\완성\k08d_배우_D방향-씨1_흰바탕.png",
    "sae_k12c": R + r"\s01L배우층_F다시_화그림_평가용\완성\k12c_배우_F다시-씨1_흰바탕.png",
    "sae_k06d": R + r"\s01L배우층_개편나_화그림_평가용\완성\k06d_배우_개편나sae만크게-씨1_흰바탕.png",
    "부부_k03a": R + r"\깊이1차_인물_화그림_평가용\완성\k03a_배우_깊120끝100-씨1_흰바탕.png",
}


def ffmpeg():
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 시사조립 as S; return S.ffmpeg()
    except Exception:
        return shutil.which("ffmpeg")


# ── 층 ───────────────────────────────────────────────
def rgb(p): return Image.open(p).convert("RGB")


def cut_white(im, thr=236):
    """흰 바탕 → 투명. 가장자리에서 이어진 흰색만(눈 흰자·셔츠 흰색은 남김)."""
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    white = (a.min(-1) >= thr).astype(np.uint8) * 255
    m = Image.fromarray(white, "L").copy()   # 배열을 나눠 쓰면 floodfill 이 조용히 안 칠함
    h, w = white.shape
    for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (0, h // 2), (w - 1, h // 2)]:
        if m.getpixel((x, y)) == 255:
            ImageDraw.floodfill(m, (x, y), 128)
    bgm = (np.asarray(m) == 128)
    alpha = np.where(bgm, 0, 255).astype(np.uint8)
    al = Image.fromarray(alpha, "L").filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    out = im.convert("RGBA"); out.putalpha(al); return out


def shrink(layer, s):
    assert s <= 1.0 + 1e-9, "늘이기 금지"
    if abs(s - 1) < 1e-6: return layer
    return layer.resize((max(1, round(layer.width * s)), max(1, round(layer.height * s))), Image.LANCZOS)


def paste(base, layer, x, y):
    base.alpha_composite(layer, (int(round(x)), int(round(y))))


def cam_view(frame, zoom=1.0, cx=0.5, cy=0.5, dx=0, dy=0):
    """카메라: 화면 전체 1.0~1.08배 밀기·팬·흔들림(그림 각각은 늘이지 않음, 화면 촬영 배율)."""
    assert zoom <= 1.08 + 1e-9
    if zoom == 1.0 and dx == 0 and dy == 0: return frame
    vw, vh = W / zoom, H / zoom
    x0 = min(max(cx * W - vw / 2 + dx, 0), W - vw); y0 = min(max(cy * H - vh / 2 + dy, 0), H - vh)
    return frame.transform((W, H), Image.EXTENT, (x0, y0, x0 + vw, y0 + vh), resample=Image.BICUBIC)


# ── 색·효과 ───────────────────────────────────────────
def grade(im, kind):
    a = np.asarray(im.convert("RGB")).astype(np.float32) / 255
    if kind == "밤":
        a = a * np.array([0.55, 0.62, 0.95]) * 0.85 + np.array([0.02, 0.03, 0.10])
    elif kind == "회상":
        g = a.mean(-1, keepdims=True); a = g * np.array([1.05, 0.92, 0.72]) * 0.9 + 0.08
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]; r = np.hypot((xx - a.shape[1] / 2) / a.shape[1], (yy - a.shape[0] / 2) / a.shape[0])
        a = a * (1 - np.clip((r - 0.32) * 1.6, 0, 0.55))[..., None]
    elif kind == "충격":
        g = a.mean(-1, keepdims=True); a = np.concatenate([np.clip(g * 1.6, 0, 1), g * 0.35, g * 0.35], -1)
    elif kind == "노을":
        a = a * np.array([1.08, 0.86, 0.70]) + np.array([0.06, 0.02, 0.0])
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGB")


def speed_lines(size=(W, H), c=(0.5, 0.42), n=90, seed=1, col=(30, 26, 22, 210)):
    rnd = np.random.RandomState(seed); im = Image.new("RGBA", size, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx, cy = c[0] * size[0], c[1] * size[1]
    for i in range(n):
        ang = rnd.uniform(0, 2 * math.pi); r0 = rnd.uniform(0.30, 0.42) * size[0]; r1 = size[0] * 0.9
        w = int(rnd.uniform(2, 7))
        d.line([(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)), (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))], fill=col, width=w)
    return im


def pattern_bg(kind="물방울", col1=(250, 214, 222), col2=(255, 240, 200)):
    """90년대 반응 컷 무늬 배경(합성 도형 — 그림 아님)."""
    im = Image.new("RGB", (W, H), col1); d = ImageDraw.Draw(im)
    if kind == "물방울":
        for y in range(-40, H + 80, 80):
            for x in range(-40 + (y // 80 % 2) * 40, W + 80, 80): d.ellipse([x, y, x + 34, y + 34], fill=col2)
    else:   # 사선
        for x in range(-H, W, 46): d.polygon([(x, 0), (x + 22, 0), (x + 22 + H, H), (x + H, H)], fill=col2)
    return im


def half_shadow(layer, side="left", amt=0.55):
    a = np.asarray(layer).astype(np.float32); h, w = a.shape[:2]
    xs = np.arange(w)[None, :]; box = np.asarray(layer.getchannel("A")) > 0
    cols = np.where(box.any(0))[0]; mid = (cols.min() + cols.max()) / 2 if cols.size else w / 2
    m = (xs < mid) if side == "left" else (xs >= mid)
    a[..., :3] = np.where(m[..., None], a[..., :3] * np.array([amt * 0.8, amt * 0.85, amt]), a[..., :3])
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def silhouette(layer, col=(40, 34, 60), k=1.0):
    a = np.asarray(layer).astype(np.float32)
    a[..., :3] = a[..., :3] * (1 - k) + np.array(col) * k
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def occluder(kind, t=0.0):
    """앞 가림 층(합성 도형): 노트북 뒷면·문틀·화분 잎. 그림이 아니라 단색 셀 도형(외곽선 먹색)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    ink = (27, 27, 27, 255)
    if kind == "노트북":
        d.rounded_rectangle([W * 0.56, H * 0.70, W * 1.05, H * 1.05], 18, fill=(150, 156, 168, 255), outline=ink, width=6)
        d.ellipse([W * 0.76, H * 0.80, W * 0.82, H * 0.86], fill=(200, 205, 214, 255), outline=ink, width=4)
    elif kind == "문틀":
        d.rectangle([-10, -10, W * 0.11, H + 10], fill=(122, 84, 58, 255), outline=ink, width=6)
        d.rectangle([W * 0.11, -10, W * 0.135, H + 10], fill=(96, 64, 44, 255), outline=ink, width=4)
    elif kind == "기둥":
        x = W * 0.86
        d.rectangle([x, -10, x + 70, H + 10], fill=(180, 176, 168, 255), outline=ink, width=6)
    return im


# ── 컷 만들기 ─────────────────────────────────────────
def compose(bg, people, occ=None, occ_dx=0):
    base = bg.convert("RGBA").copy()
    for lay, x, y in people: paste(base, lay, x, y)
    if occ is not None:
        o = Image.new("RGBA", (W, H), (0, 0, 0, 0)); o.alpha_composite(occ, (int(occ_dx), 0)); base.alpha_composite(o)
    return base.convert("RGB")


def place_bottom(layer, cx):
    return layer, cx - layer.width / 2, H - layer.height


def person_box(layer):
    a = np.asarray(layer.getchannel("A")) > 0; ys, xs = np.where(a)
    return xs.min(), ys.min(), xs.max(), ys.max()


def frames_for(spec, L):
    """spec = {이름, 기법, 길이초, ...} → (칸 목록, 칸단위)."""
    n = int(spec.get("길이초", 2.5) * FPS); out = []; nm = spec["기법"]
    if nm == "느린 밀기+앞 가림":
        bg = L["bg_식탁"]; p, x, y = place_bottom(L["sae_k08d"], W * 0.42)
        for i in range(n):
            u = i / (n - 1); z = 1.0 + 0.06 * u * u * (3 - 2 * u)
            fr = compose(bg, [(p, x, y)], occ=occluder("노트북"), occ_dx=-40 * u)
            out.append(cam_view(fr, z, 0.44, 0.40))
        return out, 2
    if nm == "정지+집중선+흔들림":
        p, x, y = place_bottom(L["sae_k08d"], W * 0.5)
        bgp = pattern_bg("사선", (252, 226, 160), (255, 246, 214))
        base = compose(bgp, [(p, x, y)]); lines = speed_lines(c=(0.5, 0.38))
        b2 = base.convert("RGBA"); b2.alpha_composite(lines); b2 = b2.convert("RGB")
        for i in range(n):
            sh = (6 * math.sin(i * 2.3), 5 * math.cos(i * 1.7)) if i < 8 else (0, 0)
            out.append(cam_view(b2, 1.02, 0.5, 0.5, *sh))
        return out, 1
    if nm == "밤 색+얼굴 반 그림자":
        bg = grade(L["bg_식탁"], "밤"); p = half_shadow(L["sae_k08d"], "left")
        p2 = Image.fromarray(np.asarray(p), "RGBA"); a = np.asarray(p2).astype(np.float32)
        a[..., :3] = a[..., :3] * np.array([0.78, 0.82, 1.0]); p2 = Image.fromarray(a.astype(np.uint8), "RGBA")
        lay, x, y = place_bottom(p2, W * 0.60)
        fr = compose(bg, [(lay, x, y)])
        return [fr] * n, 3
    if nm == "좌우 뒤집기+화면 분할":
        a = ImageOps.mirror(L["sae_k08d"]); b = L["sae_k12c"]
        left = compose(pattern_bg("물방울", (206, 226, 246), (236, 244, 252)), [place_bottom(shrink(a, 0.82), W * 0.5)])
        right = compose(pattern_bg("물방울", (250, 216, 222), (255, 238, 240)), [place_bottom(shrink(b, 0.82), W * 0.5)])
        fr = Image.new("RGB", (W, H), (27, 27, 27))
        lw = W // 2 - 4
        fr.paste(left.crop((W // 4, 0, W // 4 + lw, H)), (0, 0)); fr.paste(right.crop((W // 4, 0, W // 4 + lw, H)), (W // 2 + 4, 0))
        for i in range(n):
            k = min(1.0, i / 10)          # 오른쪽 칸이 10칸 늦게 미끄러져 들어옴
            f = Image.new("RGB", (W, H), (27, 27, 27)); f.paste(fr.crop((0, 0, W // 2, H)), (0, 0))
            f.paste(fr.crop((W // 2, 0, W, H)), (int(W // 2 + (1 - k) * W // 2), 0)); out.append(f)
        return out, 2
    if nm == "다중 평면 밀기+회상":
        bg = L["bg_부동산"]; pp = L["부부_k03a"]
        x0, y0, x1, y1 = person_box(pp); pp = pp.crop((x0 - 4, y0 - 4, x1 + 4, y1 + 4))
        for i in range(n):
            u = i / (n - 1)
            b = bg.transform((W, H), Image.EXTENT, (12 * u, 0, W - 24 + 12 * u, H - 18), resample=Image.BICUBIC)   # 배경 느리게(촬영 배율 1.02)
            fr = compose(b, [(pp, W * 0.36 - 40 * u, H - pp.height - 60)], occ=occluder("기둥"), occ_dx=-160 * u)
            out.append(grade(fr, "회상"))
        return out, 2
    if nm == "통째 줄이기+실루엣":
        bg = L["bg_거실"]; big = L["sae_k06d"]; s = spec.get("배율", 0.65)
        small = shrink(big, s); lay, x, y = place_bottom(small, W * 0.62)
        for i in range(n):
            k = 1.0 if i < n * 0.35 else max(0.0, 1 - (i - n * 0.35) / (n * 0.3))
            out.append(compose(bg, [(silhouette(lay, k=k), x, y)]))
        return out, 2
    raise ValueError(nm)


def hold(frames, unit):
    """칸단위(3칸=초당 8장): 같은 그림을 unit 칸씩 유지."""
    return [frames[(i // unit) * unit] for i in range(len(frames))]


def encode(frames, dst):
    ex = ffmpeg(); tmp = dst + ".frames"; os.makedirs(tmp, exist_ok=True)
    for i, f in enumerate(frames): f.save(os.path.join(tmp, f"{i:04d}.png"))
    used = None
    # 1050 압축: 함께 깔린 ffmpeg 9.0.2 는 드라이버 610 이상에서만 nvenc 가 열림(이 컴퓨터 581.57) → 드라이버에 맞는 옛 4.2.2 로(시사조립 12-02 19:05 같은 원인)
    old = os.path.join(ROOT, "도구", "ffmpeg_구판", "imageio_ffmpeg", "binaries", "ffmpeg-win64-v4.2.2.exe")
    tries = []
    if os.path.isfile(old): tries.append((old, ["-c:v", "h264_nvenc", "-gpu", "1", "-preset", "fast", "-rc", "vbr", "-cq", "23", "-b:v", "0"]))
    tries += [(ex, ["-c:v", "h264_nvenc", "-gpu", "1", "-preset", "p4", "-cq", "23"]), (ex, ["-c:v", "libx264", "-crf", "20", "-preset", "veryfast"])]
    for exe, enc in tries:
        cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "%04d.png"), *enc, "-pix_fmt", "yuv420p", dst]
        r = subprocess.run(cmd, capture_output=True, text=True, creationflags=(0x08000000 if os.name == "nt" else 0))
        if r.returncode == 0: used = enc[1] + (" 1050" if "nvenc" in enc[1] else ""); break
    shutil.rmtree(tmp, ignore_errors=True)
    return used


SPECS = [
    {"이름": "1_k08d_변주A", "컷": "k08d(1화 식탁, 새댁 가슴)", "기법": "느린 밀기+앞 가림", "길이초": 2.5, "의도": "여운·관찰"},
    {"이름": "2_k08d_변주B", "컷": "같은 그림 다시", "기법": "정지+집중선+흔들림", "길이초": 2.0, "의도": "웃음(개그 터짐)"},
    {"이름": "3_k08d_변주C", "컷": "같은 그림 세 번째", "기법": "밤 색+얼굴 반 그림자", "길이초": 2.0, "의도": "긴장"},
    {"이름": "4_k08d_k12c_분할", "컷": "k08d 뒤집기 + k12c", "기법": "좌우 뒤집기+화면 분할", "길이초": 2.0, "의도": "웃음(둘 반응 나란히)"},
    {"이름": "5_k03a_다중평면", "컷": "k03a(1화 부동산 앞, 부부)", "기법": "다중 평면 밀기+회상", "길이초": 2.5, "의도": "회상·여운"},
    {"이름": "6_k06d_줄이기", "컷": "k06d 큰 원판 → 0.65배(나안)", "기법": "통째 줄이기+실루엣", "길이초": 2.5, "배율": 0.65, "의도": "긴장→풀림"},
]


def preview(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    L = {k: (cut_white(rgb(p)) if not k.startswith("bg_") else rgb(p)) for k, p in SRC.items()}
    res = []; thumbs = []
    for sp in SPECS:
        t0 = time.time(); fr, unit = frames_for(sp, L); fr = hold(fr, unit)
        dst = os.path.join(out_dir, f"기법_{sp['이름']}.mp4"); enc = encode(fr, dst)
        res.append({**sp, "칸단위": unit, "칸수": len(fr), "새로만든칸": len(set(id(x) for x in fr)), "압축": enc, "파일": dst,
                    "초": round(time.time() - t0, 1), "그림새로그림": 0})
        for j in (0, len(fr) // 2, len(fr) - 1): thumbs.append((sp["이름"], j, fr[j]))
    # 비교판(긴 변 1600 안): 기법마다 처음·가운데·끝 세 칸
    tw, th = 384, 288; sheet = Image.new("RGB", (tw * 3 + 8, (th + 4) * len(SPECS)), "white")
    for i, (nm, j, f) in enumerate(thumbs):
        r, c = divmod(i, 3); sheet.paste(f.resize((tw, th), Image.LANCZOS), (c * (tw + 4), r * (th + 4)))
    sheet.save(os.path.join(out_dir, "기법_비교판.jpg"), quality=88)
    json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "미리보기": res}, open(os.path.join(out_dir, "기법합성_미리보기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return res


def selftest():
    ok = True
    def must(c, m):
        nonlocal ok; print(("통과 " if c else "실패 ") + m); ok &= bool(c)
    im = Image.new("RGB", (100, 100), "white"); d = ImageDraw.Draw(im); d.ellipse([30, 30, 70, 70], fill=(20, 20, 20)); d.ellipse([45, 45, 55, 55], fill="white")
    L = cut_white(im); a = np.asarray(L.getchannel("A"))
    must(a[0, 0] == 0 and a[50, 50] == 255, "가장자리 흰색만 투명, 안쪽 흰자는 남김")
    try: shrink(L, 1.2); must(False, "늘이기 막음")
    except AssertionError: must(True, "늘이기 막음")
    try: cam_view(Image.new("RGB", (W, H)), 1.2); must(False, "카메라 1.08배 넘음 막음")
    except AssertionError: must(True, "카메라 1.08배 넘음 막음")
    must(hold(list(range(7)), 3) == [0, 0, 0, 3, 3, 3, 6], "3칸 단위 유지")
    print("자체검사", "통과" if ok else "실패"); return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "미리보기":
        out = a[1] if len(a) > 1 else os.path.join(ROOT, "기록", "SDK작업", "재사용구조설계", "미리보기")
        for r in preview(out): print(r["이름"], r["기법"], r["칸단위"], r["압축"], r["초"])
    else:
        sys.exit(0 if selftest() else 1)
