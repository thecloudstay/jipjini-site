# -*- coding: utf-8 -*-
r"""시사판에서 영상째 변환으로 다시 만든 컷만 화면을 바꿔 끼운다 — 감독 지시 기록\영상째_11컷_지시.md 4·5번 (2026-12-02).
시사조립.py 는 고치지 않고 함수만 가져다 쓴다(카메라·자막 글꼴·바랜색 계산이 시사판과 같게).

  py 영상째_바꿔끼우기.py            ← 결과\영상째_11컷\<컷>.mp4 가 있는 컷을 모두 바꿔 끼움
  py 영상째_바꿔끼우기.py 03-8 04-4  ← 그 컷만

원본: D:\art_train\결과\s01L_시사용\s01L_시사용_3단.mp4 (가장 최근 시사 영상)
  - 소리: 원본 소리 줄을 다시 누르지 않고 그대로 복사(-c:a copy) → 효과음 길이·시각이 한 칸도 안 바뀜
  - 화면: 바꿀 컷 구간(컷표 시작초 × 24 반올림 ~ 다음 컷 시작)만 새 컷 영상 칸으로. 원본 화면에 박혀 있던 자막·제목·왼쪽 위 표시·바랜색은
          시사조립과 같은 함수(text_rgba·blend·fade_amount)로 같은 시각에 다시 얹음. 나머지 칸은 원본 칸 그대로(다시 압축만).
내는 것: D:\art_train\결과\s01L_시사용\s01L_시사용_영상째.mp4 · C:\Users\thecl\Desktop\움직임시험\1화_영상째판.mp4
         D:\art_train\결과\영상째_11컷\바꿔끼우기_기록.json
"""
import json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import 시사조립 as SJ

B = r"D:\art_train"
ORIG = os.path.join(B, "결과", "s01L_시사용", "s01L_시사용_3단.mp4")
DST = os.path.join(B, "결과", "s01L_시사용", "s01L_시사용_영상째.mp4")
DESK = os.path.join(r"C:\Users\thecl\Desktop\움직임시험", "1화_영상째판.mp4")
NEW = os.path.join(B, "결과", "영상째_11컷")
LOCK = os.path.join(NEW, "_바꿔끼우기.lock")
NOWIN = 0x08000000 if os.name == "nt" else 0
W, H, FPS = SJ.W, SJ.H, SJ.FPS
FB = W * H * 3


def log(m):
    os.makedirs(NEW, exist_ok=True)
    with open(os.path.join(NEW, "진행.txt"), "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + "[바꿔끼우기] " + m + "\n")
    print(m, flush=True)


def decoder(path):
    return subprocess.Popen([SJ.ffmpeg(), "-loglevel", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-"],
                            stdout=subprocess.PIPE, creationflags=NOWIN, bufsize=FB * 2)


def read(pr):
    b = pr.stdout.read(FB)
    return b if b and len(b) == FB else None


def lock():
    t0 = time.time()
    while os.path.exists(LOCK) and time.time() - t0 < 1800:
        try:
            pid = int(open(LOCK).read().strip() or 0)
            import lanes
            if not lanes.pid_alive(pid): break
        except Exception: break
        time.sleep(10)
    open(LOCK, "w").write(str(os.getpid()))


def run(sel=None):
    t = SJ.load_table(); cs = t["컷"]; total = int(round(t["총초"] * FPS))
    starts = [int(round(c["시작초"] * FPS)) for c in cs] + [total]
    rep = {}
    for i, c in enumerate(cs):
        p = os.path.join(NEW, c["컷"] + ".mp4")
        if os.path.exists(p) and (not sel or c["컷"] in sel): rep[i] = p
    if not rep: log("바꿀 컷 영상 없음"); return 1
    po = SJ.probe(ORIG)
    if not po.get("영상"): log("원본 영상 못 읽음: " + ORIG); return 2
    subs = t["자막"]; tmp = DST + ".tmp.mp4"; t_start = time.time()
    cmd = [SJ.ffmpeg(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
           "-i", ORIG, "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
           "-threads", "6", "-c:a", "copy", "-movflags", "+faststart", "-t", "%.4f" % (po["길이"]), tmp]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
    dec = decoder(ORIG); ci = 0; cur = None; cur_last = None; sub_cache = {}; lab = {}; used = {}; f = 0
    try:
        while True:
            ob = read(dec)
            if ob is None: break
            while ci + 1 < len(cs) and f >= starts[ci + 1]: ci += 1
            if ci in rep:
                c = cs[ci]; fi = f - starts[ci]; nf = max(1, starts[ci + 1] - starts[ci])
                if fi == 0 or cur is None or cur[0] != ci:
                    if cur: cur[1].kill()
                    cur = (ci, decoder(rep[ci])); cur_last = None; used[c["컷"]] = {"칸": nf, "새영상칸": 0}
                nb = read(cur[1])
                if nb is None: nb = cur_last; used[c["컷"]]["모자라_채움"] = used[c["컷"]].get("모자라_채움", 0) + 1
                else: used[c["컷"]]["새영상칸"] += 1
                cur_last = nb
                fr = np.frombuffer(nb, dtype=np.uint8).reshape(H, W, 3).copy()
                sec = f / FPS
                title = c.get("제목") if (c.get("제목") and c["제목"]["시작초"] <= sec < c["제목"]["끝초"]) else None
                if title: SJ.blend(fr, SJ.text_rgba([title["글"]], 120, [(255, 236, 170, 255)], 7), 0, 380)
                for i in (i for i, s in enumerate(subs) if s["시작초"] <= sec < s["끝초"]):
                    if i not in sub_cache:
                        s = subs[i]; sub_cache[i] = SJ.text_rgba(s["행"], 52, [SJ.KIND_COL.get(s["종류"], SJ.KIND_COL["대사"])] * len(s["행"]), 5)
                    ov = sub_cache[i]; SJ.blend(fr, ov, 0, H - ov.shape[0] - 40)
                mul, gray = SJ.fade_amount(c, fi, nf)
                if gray > 0:
                    g = fr.mean(axis=2, keepdims=True); fr = (fr * (1 - gray) + g * gray).astype(np.uint8)
                if mul < 1.0: fr = (fr.astype(np.float32) * mul).astype(np.uint8)
                if ci not in lab:
                    lab[ci] = (SJ.text_rgba(["%s 영상째" % c["컷"]], 22, [(255, 255, 255, 230)], 3, w=None, pad=6),
                               SJ.text_rgba(["시사용"], 22, [(255, 255, 255, 230)], 3, w=None, pad=6))
                Lw, Rw = lab[ci]; SJ.blend(fr, Lw, 16, 12); SJ.blend(fr, Rw, W - Rw.shape[1] - 16, 12)
                enc.stdin.write(fr.tobytes())
            else:
                if cur: cur[1].kill(); cur = None
                enc.stdin.write(ob)
            f += 1
        enc.stdin.close(); err = enc.stderr.read().decode("utf-8", "replace"); rc = enc.wait()
    finally:
        try: dec.kill()
        except Exception: pass
        if cur:
            try: cur[1].kill()
            except Exception: pass
    if rc: log("압축 실패: " + err[-300:]); return 3
    pn = SJ.probe(tmp)
    bad = []
    if abs(pn["길이"] - po["길이"]) > 0.05: bad.append("길이 %.3f ≠ 원본 %.3f" % (pn["길이"], po["길이"]))
    if pn.get("크기") != [W, H]: bad.append("크기 %s" % pn.get("크기"))
    if po.get("소리") and not pn.get("소리"): bad.append("소리 없음")
    os.replace(tmp, DST)
    try:
        os.makedirs(os.path.dirname(DESK), exist_ok=True); shutil.copyfile(DST, DESK); desk = DESK
    except Exception as e:
        desk = DESK.replace(".mp4", "_%s.mp4" % time.strftime("%H%M"))
        try: shutil.copyfile(DST, desk)
        except Exception: desk = "복사 실패: %s" % e
    rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "원본": ORIG, "원본길이": po["길이"], "결과": DST, "결과길이": pn["길이"], "바탕화면": desk, "칸": f,
           "바꾼컷": used, "걸린초": round(time.time() - t_start, 1), "문제": bad, "소리": "원본 소리 줄 그대로 복사(-c:a copy)"}
    json.dump(rec, open(os.path.join(NEW, "바꿔끼우기_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("끝 — 바꾼 컷 %d(%s) · 칸 %d · %.2f초(원본 %.2f) · %.0f초 걸림%s" % (len(used), ",".join(used), f, pn["길이"], po["길이"], time.time() - t_start,
                                                                   (" · 문제: " + "; ".join(bad)) if bad else ""))
    return 0 if not bad else 4


def main(a):
    os.makedirs(NEW, exist_ok=True)
    if "--대표허락" not in a:      # 대표 확정(12-02 09:27) 「시사판 안 만들기, 절대」 — 대표가 다시 허락할 때만 --대표허락 을 붙여 돌림
        log("막힘 — 대표 확정(12-02 09:27) 시사판 안 만들기. 대표 허락 시에만 --대표허락"); return 0
    a = [x for x in a if x != "--대표허락"]
    lock()
    try: return run(a or None)
    except Exception as e:
        import traceback; log("오류: %s" % str(e)[:300]); open(os.path.join(NEW, "오류_바꿔끼우기.txt"), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    finally:
        try: os.remove(LOCK)
        except Exception: pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
