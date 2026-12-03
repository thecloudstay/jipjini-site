# -*- coding: utf-8 -*-
r"""움직임 시험 — 통째 변환(가) 24칸이 다 그려지면 바로 영상으로 묶는다(감독, 2026-12-02 02:22).
  pythonw 시험_움직임_영상.py   ← 그림이 다 나올 때까지 기다렸다가(최대 45분) 영상·모음 그림을 만들고 끝
내는 것: D:\art_train\결과\시험_움직임\통째변환_가.mp4 (24칸 · 한 칸 3번 유지 = 초당 8장 · 3초 · 반복 3번)
         D:\art_train\결과\시험_움직임\통째변환_가_원지도비교.mp4 (왼쪽 블렌더 원화면 · 오른쪽 덧칠)
         D:\art_train\결과\시험_움직임\통째변환_가_모음.jpg (24칸 한 장)
         바탕화면 C:\Users\thecl\Desktop\움직임시험\ 에도 같은 파일 복사"""
import glob, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
B = r"D:\art_train"; D = os.path.join(B, "결과", "시험_움직임"); RES = os.path.join(B, "결과", "시험움직임1202")
LOG = os.path.join(D, "영상_진행.txt")


def log(m):
    open(LOG, "a", encoding="utf-8").write(time.strftime("%H:%M:%S ") + m + "\n")


def ff():
    try:
        import layer_motion
        e = layer_motion.ffmpeg_exe()
        if e: return e
    except Exception: pass
    return shutil.which("ffmpeg")


def frames():
    out = {}
    for f in glob.glob(os.path.join(RES, "**", "시험움직임1202-가-m*.png"), recursive=True):
        n = os.path.basename(f)
        if "_" in n.replace("시험움직임1202", ""): continue
        k = n.rsplit("-m", 1)[1][:2]
        if k.isdigit(): out[int(k)] = f
    return out


def main():
    log("시작 — 가 24칸 기다림")
    end = time.time() + 45 * 60; fr = {}
    while time.time() < end:
        fr = frames()
        if len(fr) >= 24: break
        time.sleep(15)
    log("칸 %d 개" % len(fr))
    if not fr: return 1
    tmp = os.path.join(D, "_영상칸"); os.makedirs(tmp, exist_ok=True)
    keys = sorted(fr); W, H = Image.open(fr[keys[0]]).size
    W2, H2 = (W // 2) * 2, (H // 2) * 2
    # 원 화면(블렌더) 찾기
    src = {}
    for k in keys:
        c = glob.glob(os.path.join(D, "지도", "*_m%02d_색.png" % k))
        if c: src[k] = c[0]
    i = 0; j = 0
    for rep in range(3):
        for k in keys:
            im = Image.open(fr[k]).convert("RGB").resize((W2, H2))
            for _ in range(3):
                im.save(os.path.join(tmp, "a%04d.png" % i)); i += 1
            if rep == 0 and k in src:
                s = Image.open(src[k]).convert("RGB").resize((W2, H2)); pair = Image.new("RGB", (W2 * 2, H2)); pair.paste(s, (0, 0)); pair.paste(im, (W2, 0))
                for _ in range(3): pair.save(os.path.join(tmp, "b%04d.png" % j)); j += 1
    e = ff(); log("ffmpeg %s" % e)
    a = os.path.join(D, "통째변환_가.mp4"); b = os.path.join(D, "통째변환_가_원지도비교.mp4")
    flags = 0x08000000
    subprocess.run([e, "-y", "-framerate", "24", "-i", os.path.join(tmp, "a%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", a], capture_output=True, creationflags=flags)
    if j: subprocess.run([e, "-y", "-framerate", "24", "-i", os.path.join(tmp, "b%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", b], capture_output=True, creationflags=flags)
    th = 360; tw = int(W2 * th / H2); sheet = Image.new("RGB", (tw * 6, th * 4), "white")
    for n, k in enumerate(keys[:24]): sheet.paste(Image.open(fr[k]).convert("RGB").resize((tw, th)), ((n % 6) * tw, (n // 6) * th))
    sp = os.path.join(D, "통째변환_가_모음.jpg"); sheet.save(sp, quality=88)
    desk = r"C:\Users\thecl\Desktop\움직임시험"; os.makedirs(desk, exist_ok=True)
    for f in (a, b, sp):
        if os.path.exists(f): shutil.copyfile(f, os.path.join(desk, os.path.basename(f)))
    log("끝 — %s (%s바이트) · 비교 %s · 모음 %s · 바탕화면 복사" % (a, os.path.getsize(a) if os.path.exists(a) else "없음", os.path.exists(b), os.path.exists(sp)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
