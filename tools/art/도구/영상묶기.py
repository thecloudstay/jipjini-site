# -*- coding: utf-8 -*-
r"""영상 인코딩(처리 장치만) — 둘째 줄 「영상인코딩」. 칸 그림 폴더 → mp4(H.264, yuv420p, crf 18).

  python 영상묶기.py <칸 폴더 또는 영상 파일> <출력 mp4> [초당칸=24]
ffmpeg 는 layer_motion.ffmpeg_exe() 로 찾음(PATH → imageio_ffmpeg → wan_flf). 창 없이·계산 줄 JJ_THREADS 개.
칸 이름이 들쭉날쭉해도 되게 이름 차례 목록 파일(concat)로 넣음. 입력이 영상 파일이면 같은 규격으로 다시 인코딩.
"""
import glob, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))


def main(src, dst, fps=24):
    import layer_motion
    exe = layer_motion.ffmpeg_exe()
    if not exe: print("ffmpeg 없음"); sys.exit(2)
    os.makedirs(os.path.dirname(dst), exist_ok=True); th = os.environ.get("JJ_THREADS", "2")
    tail = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium", "-threads", th, "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", dst]
    if os.path.isdir(src):
        fr = sorted(glob.glob(os.path.join(src, "*.png")) + glob.glob(os.path.join(src, "*.jpg")))
        if not fr: print("칸 그림 없음"); sys.exit(2)
        lst = dst + ".칸목록.txt"
        with open(lst, "w", encoding="utf-8") as f:
            for p in fr: f.write(f"file '{os.path.abspath(p).replace(chr(92), '/')}'\nduration {1 / fps:.6f}\n")
            f.write(f"file '{os.path.abspath(fr[-1]).replace(chr(92), '/')}'\n")
        cmd = [exe, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-r", str(fps)] + tail
    else:
        cmd = [exe, "-y", "-loglevel", "error", "-i", src] + tail
    r = subprocess.run(cmd, creationflags=0x08000000 if os.name == "nt" else 0)
    if os.path.isdir(src):
        try: os.remove(lst)
        except Exception: pass
    print("영상", dst, "결과", r.returncode); sys.exit(r.returncode)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 24)
