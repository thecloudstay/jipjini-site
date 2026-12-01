# -*- coding: utf-8 -*-
r"""열쇠 그림 한 장 → 층 나눠 움직이기(본 공정, 2026-12-01 대표 확정 「다」). 컷 목록(움직임표 json)을 받아 일괄로 돈다.
조사: art/점검/조사_배우움직임.md. 첫 판 컷 k05a.

층 종류(컷마다 「층」에서 켜고 끔·세기 지정, 「멈춤」: true 면 움직임 없음)
  머리카락  정수리(머리 덩어리 안쪽)는 고정, 덩어리 밖으로 삐친 가닥 끝으로 갈수록 크게 — 바람 받는 감쇠 용수철, 끝은 늦게 따라옴(물결)
  숨        인물 전체 1~2화소 위아래(정수 화소만 — 선이 흐려지지 않게), 6칸 잡기
  눈        반–감음–반(3칸씩). 큐원 「눈 부위만」 판(눈반·눈감음)에서 원본과 다른 곳만 오려 끼움
  입        닫음·반·벌림(3칸마다). 대사 소리 크기 → 소리 파일 없으면 각본 대사 글자 수로 가짜 순서. 속말·해설 컷은 끔
  옷자락    상자 안 옷(끈·치맛단·소매 끝)을 고정쪽에서 멀수록 크게 흔듦
  소품      손에 든 물건을 상자 안에서 손 쪽 고정으로 작게 흔듦
  기본 3칸 잡기(초당 8장). 폭 상한은 「상한」(과하면 90년대 제한 작화 맛이 깨짐) — 컷 설정이 상한을 넘으면 상한으로 깎고 판정에 적음.

입력 차례(컷마다)
  - 열쇠 그림: 「열쇠그림」 또는 「열쇠그림후보」(앞에서부터 있는 것 — 본편4 다시 그린 판 → 본편3 판)
  - 인물 층: 열쇠 그림 옆 <id>_인물자리.png(qwen_edit.ep_whitecomp 가 남기는 합성 인물 자리) + 「배경판」 → 층 방식(드러난 곳을 배경판으로).
    없으면 그물 방식(색·윤곽으로 머리카락·피부·인물을 가르고 드러난 곳은 주변을 살짝 늘림).
  - 머리 자리: 3D 배치 검수(scene3d.py <id>_검수.json 「인물」 → 「머리가운데」「머리폭px」). 인형층 색 구분은 그린 그림과 자리가 어긋나 부위 경계로는 안 씀.

명령(대표 컴퓨터: art_jobs 「실행」 → 도구\움직임.py. 창 없음·회차 잠금·기록은 요청\기록\<요청이름>.txt + 결과 폴더 판정 json)
  python layer_motion.py 판 <회차>     주문\<회차>.json 컷마다 큐원 편집으로 눈 2장·입 3장 판(그래픽 카드, 이미 있는 판은 건너뜀)
  python layer_motion.py 영상 <회차>   칸 그림 + mp4 + 칸 붙임 + 판정(그래픽 카드 없이). 컷 하나가 실패해도 다음 컷으로
  python layer_motion.py 한컷 <열쇠그림> <출력폴더> [검수json|-] [대사] [인물id] [설정json]   이 작업 공간 시험(그물 방식)
  python layer_motion.py 자체검사
움직임표(주문\<회차>.json):
  {"회차", "칸수": 96, "기본": {"잡기": 3, "상한": {...}, "층": {...}}, "판지시문": {판이름: 영어}, "컷": [
    {"id", "인물", "열쇠그림후보": [...], "배치검수", "배경판", "인물자리", "대사", "대사종류": "대사|속말|해설", "대사시작초", "소리",
     "부위상자": {"눈": [x0,y0,x1,y1], "입": [...]}, "판": [...], "씨앗", "멈춤": false,
     "층": {"머리카락": {"세기px": 6}, "숨": {"px": 1}, "눈": {"깜빡칸": [42]}, "입": {}, "옷자락": [{"상자": [...], "고정쪽": "위", "세기px": 3}],
            "소품": [{"상자": [...], "고정쪽": "왼", "세기px": 2}]}}]}
  층 값을 false 로 주면 그 층을 끔. 컷 「층」은 「기본」 「층」 위에 덮어씀.
결과: 결과\<회차>_평가용\완성\<id>_<판>.png(판) · 결과\<회차>_평가용\움직임\<id>\칸\0000.png… · <id>.mp4 · <id>_칸붙임.jpg · 판정.json · 움직임_요약.json
편집(리모션) 연결: edit_build.py 가 움직임\<id>\칸\ 을 public/s01L/edit/move/<id>/ 로 복사하고, S01LEdit.tsx 의 Pic 을
  그 폴더가 있으면 <Img src={staticFile(`s01L/edit/move/${id}/${String(useCurrentFrame() % 칸수).padStart(4,'0')}.png`)}/> 로 바꿔 씀(칸이 1장이면 멈춤 컷 = 정지 그림).
허가: 우리 코드. 판은 큐원 그림 2.1(qwen_edit EP_LIC 와 같음 — 대표 판단 사항). ffmpeg 은 따로 실행만(창 없이).
"""
import copy, json, math, os, shutil, subprocess, sys, time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
FPS = 24
N_FRAMES = 96
HAIR_HOLD = 3      # 머리카락 3칸 잡기(초당 8장)
BREATH_HOLD = 6    # 숨쉬기 6칸 잡기
MOUTH_HOLD = 3
BLINK = ("눈반", "눈감음", "눈반")   # 반–감음–반, 3칸씩

# 기본 설정 — 90년대 제한 작화: 3칸 잡기, 작은 폭. 상한은 컷 설정이 넘어도 이 값으로 깎음.
DEFAULT = {
    "잡기": 3,
    "상한": {"머리카락px": 8.0, "옷자락px": 4.0, "소품px": 3.0, "숨px": 2},
    "층": {"머리카락": {"세기px": None, "바람": 1.0, "늦음초": 0.14}, "숨": {"px": 1, "주기초": 3.2, "잡기": 6},
           "눈": {"깜빡칸": [42]}, "입": {}, "옷자락": [], "소품": []},
}

# 판 지시문(영어 — 큐원 입력). 이름·작품·작가 없음. 「부위만」을 앞뒤로 못 박음.
KEEP = ("Keep everything in <image1> exactly the same: same person, same pose, same hair, same glasses, same clothes, same hands, "
        "same background, same framing, same colors, same line weight and art style. ")
PLATE_SAY = {
    "눈반": KEEP + "Only change the eyes: the upper eyelids come halfway down, half-closed eyes in the middle of a blink. Do not change anything else.",
    "눈감음": KEEP + "Only change the eyes: fully closed eyes drawn as simple curved closed-eye lines, as in a blink. Do not change anything else.",
    "입닫음": KEEP + "Only change the mouth: the mouth is closed in a gentle closed-mouth smile, lips together. Do not change anything else.",
    "입반": KEEP + "Only change the mouth: the mouth is slightly open, a small opening as if softly saying a word. Do not change anything else.",
    "입벌림": KEEP + "Only change the mouth: the mouth is wide open as if saying 'ah' loudly. Do not change anything else.",
}
PLATES = ("눈반", "눈감음", "입닫음", "입반", "입벌림")
EYE_PLATES, MOUTH_PLATES = PLATES[:2], PLATES[2:]
MOUTH_OF = {0: "입닫음", 1: "입반", 2: "입벌림"}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _ap(p, art=None):
    if not p: return None
    return p if (os.path.isabs(p) or p.startswith("/")) else os.path.join(art or ART, p)


def _rgb(p):
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float32)


class Lock:
    """같은 회차가 두 번 동시에 돌지 않게(한 시간 넘은 잠금은 죽은 것으로 보고 넘김)."""
    def __init__(self, folder, name):
        os.makedirs(folder, exist_ok=True); self.p = os.path.join(folder, name + ".잠금")
    def __enter__(self):
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) < 3600:
            raise RuntimeError("이미 도는 중: " + self.p)
        open(self.p, "w").write(str(os.getpid())); return self
    def __exit__(self, *a):
        try: os.remove(self.p)
        except Exception: pass


# ── 머리·인물 자리 ───────────────────────────────────────────────────────────
def head_from_check(chk_path, who=None, W=1152, H=864):
    """3D 배치 검수 → (머리 가운데 x, y, 반지름) 그림 좌표. 없으면 None."""
    if not chk_path or not os.path.exists(chk_path): return None
    try: c = json.load(open(chk_path, encoding="utf-8"))
    except Exception: return None
    sw, sh = (c.get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh
    best = None
    for pid, q in (c.get("인물") or {}).items():
        hc, hw = q.get("머리가운데"), q.get("머리폭px")
        if not hc or not hw: continue
        if not (0 <= hc[0] * kx < W and 0 <= hc[1] * ky < H): continue
        score = (2 if who and pid == who else 0) + float(q.get("화면점유") or 0)
        if best is None or score > best[0]: best = (score, (hc[0] * kx, hc[1] * ky, hw * kx / 2))
    return best[1] if best else None


def _hsv(rgb):
    return np.asarray(Image.fromarray(rgb.astype(np.uint8)).convert("HSV")).astype(np.int32)


def segment(img, head=None, person_alpha=None):
    """→ dict(hair, face, person, head=(cx,cy,r)). 색·윤곽만(그래픽 카드 없음).
    머리카락 = 어둡고 채도 낮은 덩어리(굵은 덩어리를 씨앗으로, 머리 둘레 안) + 감싸인 밝은 갈색 하이라이트(문틀 같은 진한 갈색은 뺌).
    얼굴 = 머리 둘레 안 피부색(눈·안경 구멍 메움). 인물 = person_alpha(인물자리)가 있으면 그것, 없으면 옷·피부 색 덩어리 메움."""
    from scipy import ndimage as nd
    H, W = img.shape[:2]
    if head is None: head = (W * 0.5, H * 0.38, min(W, H) * 0.25)
    cx, cy, r = head
    yy, xx = np.mgrid[0:H, 0:W]
    zone = ((xx - cx) ** 2 + (yy - cy) ** 2 < (1.45 * r) ** 2) & (yy < cy + 0.3 * r)
    mx = img.max(2); R, G, B = img[..., 0], img[..., 1], img[..., 2]
    k = max(5, int(round(0.04 * r)) | 1)
    op = nd.binary_opening((mx < 80) & zone, structure=np.ones((k, k)))
    lab, n = nd.label(op)
    if n == 0: raise RuntimeError("머리카락 덩어리를 못 찾음(머리 둘레·색 확인)")
    core = lab == (np.argmax(nd.sum(op, lab, range(1, n + 1))) + 1)
    near = nd.binary_dilation(core, iterations=max(4, int(0.15 * r)))
    # 가는 가닥 끝: 머리카락 바탕색(어둡고 초록빛 회색, G ≥ R) 화소가 씨앗 덩어리에 이어진 것 + 그 둘레 3화소의 검은 윤곽선.
    # 검은 선만 이어진 것(선반·문틀 윤곽, 얼굴 윤곽, 안경다리)은 바탕색이 없어서 안 딸려 옴. 눈썹은 눈높이 아래라 뺌.
    fill = (mx < 90) & (G >= R - 3) & ((R - B) < 25) & near & (yy < cy - 0.1 * r)
    lab, n = nd.label(fill | core)
    fill = np.isin(lab, np.unique(lab[core])) & fill if n else fill & False
    line = (mx < 70) & nd.binary_dilation(fill, iterations=3) & near
    hair = nd.binary_fill_holes(nd.binary_closing(core | fill | line, structure=np.ones((5, 5)))) & zone   # 감싸인 밝은 하이라이트는 구멍 메움으로
    # 밝은 갈색 하이라이트가 머리 바깥 테두리에 닿아 구멍으로 안 메워진 것(문틀 갈색은 R-B 가 커서 뺌)
    hl = (mx < 165) & ((R - B) < 45) & (R - B > 15) & near & (yy < cy - 0.1 * r)
    lab, n = nd.label(hl | hair)
    hair = (np.isin(lab, np.unique(lab[hair])) & (hl | hair)) if n else hair
    lab, n = nd.label(hair)
    if n > 1: hair = lab == (np.argmax(nd.sum(hair, lab, range(1, n + 1))) + 1)
    hsv = _hsv(img); h_, s_, v_ = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    skin = (h_ >= 6) & (h_ <= 28) & (s_ > 50) & (s_ < 160) & (v_ > 170)
    face = skin & nd.binary_dilation(zone, iterations=int(0.3 * r)) & ~hair
    lab, n = nd.label(face)
    if n:
        sz = nd.sum(face, lab, range(1, n + 1)); keep = np.isin(lab, 1 + np.nonzero(sz > 0.02 * r * r)[0])
        face = nd.binary_fill_holes(nd.binary_closing(keep, structure=np.ones((15, 15)))) & ~hair
    if person_alpha is not None:
        person = person_alpha > 0.5
    else:
        cloth = (h_ >= 38) & (h_ <= 140) & (s_ > 45)
        seed = cloth | skin | hair
        m = nd.binary_closing(seed | ((mx < 125) & nd.binary_dilation(seed, iterations=6)), structure=np.ones((7, 7)))
        m = nd.binary_fill_holes(m); lab, n = nd.label(m)
        person = lab == (np.argmax(nd.sum(m, lab, range(1, n + 1))) + 1) if n else hair | face
        person |= hair | face
    return {"hair": hair, "face": face, "person": person, "head": (float(cx), float(cy), float(r)), "core": core}


# ── 머리카락 흔들림 ───────────────────────────────────────────────────────────
def hair_weight(seg):
    """머리카락 화소마다 흔들림 세기 w(0~1)와 방향(단위 벡터).
    정수리 고정: 머리 덩어리(굵게 깎아 남은 큰 몸통)는 0. 덩어리 밖으로 삐친 가닥은 덩어리에서 멀수록 1 에 가까움.
    덩어리 바깥 테두리도 정수리에서 먼 아래쪽(옆머리 끝)만 조금(최대 0.3) 움직임. 얼굴(피부) 둘레는 0."""
    from scipy import ndimage as nd
    hair, face = seg["hair"], seg["face"]; cx, cy, r = seg["head"]
    H, W = hair.shape
    e = max(4, int(round(0.055 * r)))
    bulk = nd.binary_erosion(hair, iterations=e)
    lab, n = nd.label(bulk)
    if n: bulk = lab == (np.argmax(nd.sum(bulk, lab, range(1, n + 1))) + 1)
    bulk = nd.binary_dilation(bulk, iterations=e) & hair
    d = nd.distance_transform_edt(~bulk)
    w_tip = np.clip(d / max(8.0, 0.16 * r), 0, 1)
    ys, xs = np.nonzero(hair)
    top = float(ys.min()); crown = (float(np.median(xs[ys < top + 0.2 * (ys.max() - top)])), top + 0.35 * r)
    yy, xx = np.mgrid[0:H, 0:W]
    rad = np.hypot(xx - crown[0], yy - crown[1])
    w_rad = np.clip((rad - 0.55 * r) / (0.6 * r), 0, 1) * 0.3
    w = np.where(hair, np.maximum(w_tip, w_rad), 0.0)
    fz = nd.binary_dilation(face, iterations=max(3, int(0.03 * r)))
    fd = nd.distance_transform_edt(~fz)
    w *= np.clip(fd / max(6.0, 0.12 * r), 0, 1)        # 얼굴에 닿은 앞머리는 거의 안 움직임(눈썹·안경 안 건드림)
    w = w ** 1.2
    # 방향: 바람(왼→오른) 가로 + 머리 둘레를 도는 접선(옆 가닥은 위아래로 까딱)
    vx, vy = xx - cx, yy - cy; nn = np.hypot(vx, vy) + 1e-6
    tx, ty = -vy / nn, vx / nn          # 시계 방향 접선(화면 좌표)
    dx, dy = 1.0 + 0.6 * tx, 0.6 * ty
    m = np.hypot(dx, dy) + 1e-6
    return w.astype(np.float32), (dx / m).astype(np.float32), (dy / m).astype(np.float32), crown


def spring_signal(n=N_FRAMES, fps=FPS, f0=1.4, zeta=0.22, seed=7, wind=1.0):
    """바람(돌풍 두 겹)을 받는 감쇠 용수철. 0칸은 멈춘 상태(열쇠 그림 그대로)에서 시작. → 칸별 -1~1."""
    rng = np.random.default_rng(seed); ph = rng.uniform(0, 2 * np.pi, 3)
    dt = 1.0 / fps; w0 = 2 * np.pi * f0; x = v = 0.0; out = []
    for i in range(n + 24):
        t = i * dt
        F = 0.55 + 0.45 * math.sin(2 * math.pi * 0.31 * t + ph[0]) + 0.3 * math.sin(2 * math.pi * 0.83 * t + ph[1]) + 0.15 * math.sin(2 * math.pi * 1.7 * t + ph[2])
        F *= wind * min(1.0, t / 0.4)          # 첫 0.4초에 바람이 들어옴
        a = w0 * w0 * (F - x) - 2 * zeta * w0 * v
        v += a * dt; x += v * dt; out.append(x)
    s = np.array(out[:n]); s -= s[0]
    return s / (np.abs(s).max() + 1e-6)


def hair_disp(wf, sig, frame, amp, lag_s=0.14, fps=FPS, hold=HAIR_HOLD):
    """3칸 잡기 시각의 머리카락 변위장(dx, dy). 가닥 끝(w 큼)은 lag 만큼 늦게 따라옴."""
    w, ux, uy = wf[0], wf[1], wf[2]
    t0 = (frame // hold) * hold
    tt = np.arange(len(sig))
    idx = np.nonzero(w > 1e-3)
    s = np.interp(t0 - lag_s * fps * w[idx], tt, sig, left=0.0)
    mag = np.zeros_like(w); mag[idx] = amp * w[idx] * s
    return mag * ux, mag * uy


def spread(dx, dy, src_mask, reach, keep_out=None):
    """머리카락 변위를 둘레 바깥(reach 화소)까지 가장 가까운 머리카락 값으로 넓힘 — 뒤로 당겨 그리기(역사상)에 필요.
    keep_out(얼굴 등)은 0."""
    from scipy import ndimage as nd
    dist, (iy, ix) = nd.distance_transform_edt(~src_mask, return_indices=True)
    fall = np.clip(1.0 - dist / max(1.0, reach), 0, 1)
    ox, oy = dx[iy, ix] * fall, dy[iy, ix] * fall
    ox = nd.gaussian_filter(ox, 1.2); oy = nd.gaussian_filter(oy, 1.2)
    if keep_out is not None: ox[keep_out] = 0; oy[keep_out] = 0
    return ox, oy


# ── 숨쉬기 ───────────────────────────────────────────────────────────────
def breath_offset(frame, period_s=3.0, px=2, fps=FPS, hold=BREATH_HOLD):
    """6칸 잡기, 정수 화소(0~px) 위로. 0칸은 0."""
    t = (frame // hold) * hold / fps
    return int(round(px * 0.5 * (1 - math.cos(2 * math.pi * t / period_s))))


# ── 입·눈 순서 ─────────────────────────────────────────────────────────────
def mouth_from_wav(path, n=N_FRAMES, fps=FPS, hold=MOUTH_HOLD):
    """소리 크기(3칸 창마다 RMS) → 0 닫음·1 반·2 벌림."""
    import wave
    with wave.open(path, "rb") as f:
        sr, ch, sw = f.getframerate(), f.getnchannels(), f.getsampwidth(); raw = f.readframes(f.getnframes())
    a = np.frombuffer(raw, dtype={1: np.uint8, 2: np.int16, 4: np.int32}[sw]).astype(np.float32)
    if sw == 1: a -= 128
    a = a.reshape(-1, ch).mean(1)
    win = int(sr * hold / fps); out = []
    rms = [float(np.sqrt(np.mean(a[i * win:(i + 1) * win] ** 2))) if i * win < len(a) else 0.0 for i in range(math.ceil(n / hold))]
    top = max(rms) or 1.0
    for v in rms:
        q = v / top; st = 2 if q > 0.55 else 1 if q > 0.2 else 0
        out += [st] * hold
    return out[:n], "소리크기"


def mouth_from_text(text, start_s=0.9, n=N_FRAMES, fps=FPS, hold=MOUTH_HOLD, syl_s=0.16):
    """소리 파일이 없을 때: 대사 글자(한글 음절) 수로 가짜 순서. 음절마다 벌림·반을 번갈아, 쉼표·끝에서 닫음."""
    seq = [0] * n
    if not text: return seq, "대사없음"
    t = start_s; pat = 0
    for ch in text:
        if "가" <= ch <= "힣" or ch.isalnum():
            a, b = int(t * fps), int((t + syl_s) * fps)
            # 받침 있는 음절은 벌림, 없는 음절은 반(가짜지만 같은 대사면 늘 같은 순서)
            st = 2 if ("가" <= ch <= "힣" and (ord(ch) - 0xAC00) % 28) else (1 if pat % 2 else 2)
            for i in range(a, min(b, n)): seq[i] = st
            t += syl_s; pat += 1
        elif ch in ",.!?…": t += 0.22
        elif ch == " ": t += 0.04
    # 3칸 잡기로 묶음(구간 안 가장 많이 나온 모양)
    out = []
    for i in range(0, n, hold):
        blk = seq[i:i + hold]; out += [max(set(blk), key=blk.count)] * len(blk)
    return out[:n], "대사길이"


def blink_plan(n=N_FRAMES, at=(42,), hold=3):
    """→ 칸별 None·「눈반」·「눈감음」. at 칸마다 반–감음–반(3칸 단위). 기본 4초에 1번."""
    plan = [None] * n
    for a in ([at] if isinstance(at, int) else at):
        a = int(a) // hold * hold
        for k, nm in enumerate(BLINK):
            for i in range(a + k * hold, min(n, a + (k + 1) * hold)): plan[i] = nm
    return plan


# ── 부위 바꿔 끼우기 ─────────────────────────────────────────────────────────
def part_patch(orig, plate, box, thr=28.0, shift=6):
    """판에서 원본과 다른 곳만(부위 상자 안) 오려 낼 (색, 투명도). 큐원이 몇 화소 밀어 그렸으면 상자 둘레가 가장 잘 맞는 자리로 옮김.
    → (patch RGB, alpha) 그림 전체 크기, 또는 None."""
    from scipy import ndimage as nd
    H, W = orig.shape[:2]
    if plate.shape != orig.shape:
        plate = np.asarray(Image.fromarray(plate.astype(np.uint8)).resize((W, H), Image.LANCZOS)).astype(np.float32)
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(shift, x0), max(shift, y0), min(W - shift, x1), min(H - shift, y1)
    ring = np.ones((y1 - y0, x1 - x0), bool); ring[8:-8, 8:-8] = False
    o = orig[y0:y1, x0:x1]; best = (1e18, 0, 0)
    for sy in range(-shift, shift + 1):
        for sx in range(-shift, shift + 1):
            p = plate[y0 + sy:y1 + sy, x0 + sx:x1 + sx]
            e = float(np.abs(p - o)[ring].mean())
            if e < best[0]: best = (e, sx, sy)
    _, sx, sy = best
    p = plate[y0 + sy:y1 + sy, x0 + sx:x1 + sx].copy()
    p += (o[ring].mean(0) - p[ring].mean(0))            # 색 기울기 맞춤(큐원이 전체 색을 살짝 바꾸는 것)
    diff = np.abs(p - o).max(2) > thr
    diff = nd.binary_opening(diff, iterations=1)
    if diff.sum() < 20: return None
    m = nd.binary_dilation(nd.binary_closing(diff, iterations=3), iterations=4)
    m[:3] = m[-3:] = False; m[:, :3] = m[:, -3:] = False
    a = nd.gaussian_filter(m.astype(np.float32), 2.0)
    A = np.zeros((H, W), np.float32); A[y0:y1, x0:x1] = a
    P = orig.copy(); P[y0:y1, x0:x1] = np.clip(p, 0, 255)
    return P, A, {"옮김": [sx, sy], "둘레차": round(best[0], 2), "바뀐화소": int(diff.sum())}


# ── 그리기 ────────────────────────────────────────────────────────────────
def remap(img, dx, dy):
    """out(p) = img(p - d(p)). 변위 0 인 곳은 원본 화소 그대로."""
    H, W = img.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    mx, my = xx - dx.astype(np.float32), yy - dy.astype(np.float32)
    try:
        import cv2
        out = cv2.remap(img.astype(np.float32), mx, my, interpolation=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        from scipy import ndimage as nd
        out = np.dstack([nd.map_coordinates(img[..., c], [my, mx], order=3, mode="nearest") for c in range(img.shape[2])])
    still = (np.abs(dx) < 1e-3) & (np.abs(dy) < 1e-3)
    out[still] = img[still]
    return np.clip(out, 0, 255)




# ── 옷자락·소품: 상자 안 매달린 것 흔들기 ───────────────────────────────────────
ANCHOR = {"위": (0, 1), "아래": (0, -1), "왼": (1, 0), "오른": (-1, 0)}   # 고정쪽 → 멀어지는 방향(x, y)


def sway_field(box, anchor, base_mask, W, H):
    """상자 안 화소의 세기(고정쪽 0 → 반대쪽 1)와 흔들림 방향(고정 축에 수직). 상자 옆 가장자리 6화소는 부드럽게 0으로."""
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    ax, ay = ANCHOR.get(anchor, (0, 1))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if ay: t = (yy - y0) / max(1, y1 - y0) if ay > 0 else (y1 - yy) / max(1, y1 - y0)
    else: t = (xx - x0) / max(1, x1 - x0) if ax > 0 else (x1 - xx) / max(1, x1 - x0)
    inbox = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
    side = np.minimum(xx - x0, x1 - 1 - xx) if ay else np.minimum(yy - y0, y1 - 1 - yy)
    w = np.clip(t, 0, 1) ** 1.3 * np.clip(side / 6.0, 0, 1)
    m = inbox & (base_mask if base_mask is not None else True)
    w = np.where(m, w, 0).astype(np.float32)
    ux, uy = (1.0, 0.0) if ay else (0.0, 1.0)
    return w, m, ux, uy, (x0, y0, x1, y1)


def on(v):
    """층 값이 켜져 있는가(빈 설정 {} 도 켜짐, false·null 은 꺼짐)."""
    return v is not None and v is not False


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict): out[k] = _merge(out[k], v)
        else: out[k] = copy.deepcopy(v)
    return out


def cut_settings(c, table_default=None):
    """기본(DEFAULT) ← 움직임표 「기본」 ← 컷 「층」. 상한을 넘는 폭은 깎고 기록."""
    s = _merge(DEFAULT, table_default or {})
    s["층"] = _merge(s["층"], c.get("층") or {})
    cap, cut_down = s["상한"], []
    h = s["층"].get("머리카락")
    if h and h.get("세기px") is not None and h["세기px"] > cap["머리카락px"]: cut_down.append(f"머리카락 {h['세기px']}→{cap['머리카락px']}"); h["세기px"] = cap["머리카락px"]
    b = s["층"].get("숨")
    if b and b.get("px", 0) > cap["숨px"]: cut_down.append(f"숨 {b['px']}→{cap['숨px']}"); b["px"] = cap["숨px"]
    for kind, key in (("옷자락", "옷자락px"), ("소품", "소품px")):
        for it in s["층"].get(kind) or []:
            it.setdefault("세기px", 3.0 if kind == "옷자락" else 2.0)
            if it["세기px"] > cap[key]: cut_down.append(f"{kind} {it['세기px']}→{cap[key]}"); it["세기px"] = cap[key]
    if str(c.get("대사종류") or "대사") != "대사": s["층"]["입"] = False     # 속말·해설: 입 안 움직임
    s["깎음"] = cut_down
    return s


class Cut:
    def __init__(self, key_png, out_dir, cfg=None, settings=None, plates=None, n=N_FRAMES, art=None):
        """cfg: 움직임표 컷 항목(경로는 이미 풀린 것). settings: cut_settings 결과."""
        self.t0 = time.time(); cfg = cfg or {}; S = settings or cut_settings(cfg)
        self.S, self.L = S, S["층"]
        self.key_png, self.out, self.n = key_png, out_dir, n
        self.hold = int(S.get("잡기") or 3)
        self.img = _rgb(key_png); H, W = self.img.shape[:2]; self.W, self.H = W, H
        head = head_from_check(cfg.get("배치검수"), cfg.get("인물"), W, H)
        alpha = None; person = cfg.get("인물자리")
        if person and os.path.exists(person):
            alpha = np.asarray(Image.open(person).convert("L").resize((W, H), Image.NEAREST)).astype(np.float32) / 255.0
        self.bg = None
        if cfg.get("배경판") and os.path.exists(cfg["배경판"]) and alpha is not None:
            self.bg = np.asarray(Image.open(cfg["배경판"]).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
        self.mode = "층(인물자리+배경판)" if self.bg is not None else "그물(한 장)"
        from scipy import ndimage as nd
        self.seg = segment(self.img, head, alpha)
        r = self.seg["head"][2]
        # 머리카락
        hl = self.L.get("머리카락")
        self.amp = 0.0
        if on(hl):
            hl = hl if isinstance(hl, dict) else {}
            self.amp = float(min(hl.get("세기px") or max(3.0, 0.03 * r), S["상한"]["머리카락px"]))   # 머리 반지름 215 → 약 6.5
            self.wf = hair_weight(self.seg)
            self.sig = spring_signal(n, wind=float(hl.get("바람", 1.0)))
            self.lag = float(hl.get("늦음초", 0.14))
        self.face_keep = nd.binary_dilation(self.seg["face"], iterations=2) & ~self.seg["hair"]
        self.reach = int(math.ceil(self.amp * 1.6 + 3))
        # 숨
        br = self.L.get("숨")
        br = (br if isinstance(br, dict) else {}) if on(br) else None
        self.breath = (int(br.get("px", 1)), float(br.get("주기초", 3.2)), int(br.get("잡기", 6))) if br is not None else (0, 3.2, 6)
        self.person_soft = nd.gaussian_filter(nd.binary_dilation(self.seg["person"], iterations=2).astype(np.float32), 1.5)
        # 옷자락·소품
        self.sways = []
        for kind in ("옷자락", "소품"):
            for i, it in enumerate(self.L.get(kind) or []):
                if not it or not it.get("상자"): continue
                base = self.seg["person"] if (kind == "옷자락" and not it.get("상자전체")) else None
                w, m, ux, uy, bx = sway_field(it["상자"], it.get("고정쪽", "위" if kind == "옷자락" else "왼"), base, W, H)
                sig = spring_signal(n, f0=float(it.get("빠르기", 1.8 if kind == "옷자락" else 1.2)), seed=11 + 7 * i + (0 if kind == "옷자락" else 50))
                self.sways.append({"종류": kind, "w": w, "m": m, "u": (ux, uy), "box": bx, "amp": float(it["세기px"]), "sig": sig,
                                   "잡기": int(it.get("잡기", self.hold)), "늦음초": float(it.get("늦음초", 0.1))})
        # 입·눈
        mo = self.L.get("입")
        if mo is False or mo is None: self.mouth, self.mouth_how = [0] * n, "끔"
        elif cfg.get("소리") and os.path.exists(cfg["소리"]): self.mouth, self.mouth_how = mouth_from_wav(cfg["소리"], n)
        else: self.mouth, self.mouth_how = mouth_from_text(cfg.get("대사") or "", float(cfg.get("대사시작초") or 0.9), n)
        ey = self.L.get("눈")
        ey = (ey if isinstance(ey, dict) else {}) if on(ey) else None
        self.blink = blink_plan(n, at=tuple(ey.get("깜빡칸") or (42,))) if on(ey) else [None] * n
        self.patches, self.patch_info = {}, {}
        boxes = dict(auto_boxes(self.seg), **(cfg.get("부위상자") or {}))
        self.boxes = boxes
        for nm, p in (plates or {}).items():
            if not (p and os.path.exists(p)): continue
            if (nm in EYE_PLATES and not on(ey)) or (nm in MOUTH_PLATES and not on(mo)): continue
            why = plate_mismatch(p, key_png)
            if why: self.patch_info[nm] = why; continue
            part = "눈" if nm in EYE_PLATES else "입"
            box = boxes.get(part)
            if not box: self.patch_info[nm] = "부위 상자 없음 — 안 씀"; continue
            got = part_patch(self.img, _rgb(p), box)
            if got is None: self.patch_info[nm] = "원본과 다른 곳이 없음 — 안 씀"; continue
            self.patches[nm] = got[:2]; self.patch_info[nm] = got[2]
        
    # 칸마다의 상태(같으면 같은 그림 — 다시 안 그림)
    def state(self, f):
        hs = (f // self.hold) if self.amp else 0
        b = breath_offset(f, self.breath[1], self.breath[0], hold=self.breath[2]) if self.breath[0] else 0
        sw = tuple(f // s["잡기"] for s in self.sways)
        return (hs, b, sw, self.blink[f], self.mouth[f])

    def disp(self, f):
        H, W = self.H, self.W
        dx = np.zeros((H, W), np.float32); dy = np.zeros((H, W), np.float32)
        if self.amp:
            hx, hy = hair_disp(self.wf, self.sig, f, self.amp, self.lag, hold=self.hold)
            hx, hy = spread(hx, hy, self.seg["hair"], self.reach, keep_out=self.face_keep)
            dx += hx; dy += hy
        for s in self.sways:
            t0 = (f // s["잡기"]) * s["잡기"]; w = s["w"]; idx = np.nonzero(w > 1e-3)
            if not len(idx[0]): continue
            v = np.interp(t0 - s["늦음초"] * FPS * w[idx], np.arange(len(s["sig"])), s["sig"], left=0.0)
            mag = np.zeros_like(w); mag[idx] = s["amp"] * w[idx] * v
            sx, sy = spread(mag * s["u"][0], mag * s["u"][1], s["m"], int(s["amp"] * 1.6 + 3), keep_out=None)
            x0, y0, x1, y1 = s["box"]; lim = np.zeros((H, W), bool); g = int(s["amp"] * 1.6 + 3)
            lim[max(0, y0 - g):y1 + g, max(0, x0 - g):x1 + g] = True
            dx += np.where(lim, sx, 0); dy += np.where(lim, sy, 0)
        b = self.state(f)[1]
        if b: dy -= b * self.person_soft     # 위로 b 화소(인물 안은 정수 — 선이 안 흐려짐)
        return dx, dy, b

    def source(self, f):
        src = self.img; tag = []
        e = self.blink[f]
        if e and e in self.patches:
            P, A = self.patches[e]; src = src * (1 - A[..., None]) + P * A[..., None]; tag.append(e)
        mname = MOUTH_OF[self.mouth[f]]
        if mname in self.patches:
            P, A = self.patches[mname]; src = src * (1 - A[..., None]) + P * A[..., None]; tag.append(mname)
        return src, tuple(tag)

    def render(self, f):
        src, tag = self.source(f)
        dx, dy, b = self.disp(f)
        out = remap(src, dx, dy)
        if self.bg is not None:   # 층 방식: 인물 테두리가 움직여 드러난 곳은 배경판으로
            a0 = self.seg["person"].astype(np.float32)
            a1 = remap(np.repeat(a0[..., None], 3, 2), dx, dy)[..., 0]
            hole = (a0 > 0.5) & (a1 < 0.5)
            out[hole] = self.bg[hole]
        return out, tag, (dx, dy, b)

    def _allowed(self):
        """변해도 되는 곳: 머리카락 둘레 + 인물(숨) 둘레 + 옷자락·소품 상자 둘레 + 부위 판."""
        from scipy import ndimage as nd
        a = nd.binary_dilation(self.seg["hair"], iterations=self.reach + 2) if self.amp else np.zeros((self.H, self.W), bool)
        if self.breath[0]: a |= nd.binary_dilation(self.seg["person"], iterations=self.breath[0] + 4)
        for s in self.sways:
            x0, y0, x1, y1 = s["box"]; g = int(s["amp"] * 1.6 + 6); a[max(0, y0 - g):y1 + g, max(0, x0 - g):x1 + g] = True
        for P, A in self.patches.values(): a |= A > 0.01
        return a

    def run(self, save_frames=True, mp4=None, sheet=None):
        fr_dir = os.path.join(self.out, "칸")
        if os.path.isdir(fr_dir): shutil.rmtree(fr_dir, ignore_errors=True)
        os.makedirs(fr_dir, exist_ok=True)
        cache, frames, hmag, maxd, crown_mv = {}, [], {}, 0.0, 0.0
        if self.amp:
            cx, cy = self.wf[3]; ci, cj = int(min(max(cy, 0), self.H - 1)), int(min(max(cx, 0), self.W - 1))
        base = self.img.round().astype(np.int16)
        allowed = self._allowed()
        out_change, fringe, used = 0.0, 0, set()
        for f in range(self.n):
            ky = self.state(f)
            if ky not in cache:
                im, tag, (dx, dy, b) = self.render(f)
                used.update(tag)
                mag = np.hypot(dx, dy + b * self.person_soft)          # 숨을 뺀 흔들림 크기
                if self.amp:
                    maxd = max(maxd, float(mag[self.seg["hair"]].max()))
                    crown_mv = max(crown_mv, float(mag[max(0, ci - 6):ci + 7, max(0, cj - 6):cj + 7].max()))
                hmag[ky] = mag
                u8 = im.round().astype(np.uint8)
                ch = np.abs(u8.astype(np.int16) - base).max(2) > 12
                out_change = max(out_change, float((ch & ~allowed).mean()))
                wnew = (u8.min(2) > 235) & ~(base.min(2) > 235) & ch
                fringe = max(fringe, int(wnew.sum()))
                cache[ky] = u8
            frames.append(cache[ky])
            if save_frames: Image.fromarray(cache[ky]).save(os.path.join(fr_dir, f"{f:04d}.png"))
        blinks = sum(1 for i in range(self.n) if self.blink[i] == "눈감음" and (i == 0 or self.blink[i - 1] != "눈감음")) if "눈감음" in self.patches else 0
        mouth_sw = sum(1 for i in range(1, self.n) if self.mouth[i] != self.mouth[i - 1]) if any(m in self.patches for m in MOUTH_OF.values()) else 0
        vid = make_mp4(fr_dir, mp4) if mp4 else None
        sh = contact_sheet(frames, self.seg, sheet, [hmag[self.state(f)] for f in range(self.n)], self.hold) if sheet else None
        J = {"머리·몸 밖 변화비율": round(out_change, 6), "머리·몸 밖 변화": "통과" if out_change < 1e-4 else "걸림",
             "흰테화소_최대": fringe, "흰테": "통과" if fringe < 30 else "걸림",
             "깜빡임수": blinks, "깜빡임": ("통과" if blinks >= 1 else "판 없음 — 못 함") if on(self.L.get("눈")) else "끔",
             "입바뀜수": mouth_sw, "입순서": self.mouth_how,
             "가닥끝최대이동px": round(maxd, 2), "정수리이동px": round(crown_mv, 2),
             "정수리": ("통과" if crown_mv < 0.5 else "걸림") if self.amp else "끔",
             "걸린초": round(time.time() - self.t0, 1)}
        rep = {"방식": self.mode, "칸수": self.n, "초당": FPS, "서로다른칸": len(cache), "잡기": self.hold,
               "층": {"머리카락px": round(self.amp, 2), "숨px": self.breath[0], "옷자락": sum(s["종류"] == "옷자락" for s in self.sways),
                     "소품": sum(s["종류"] == "소품" for s in self.sways), "눈": on(self.L.get("눈")), "입": on(self.L.get("입"))},
               "상한깎음": self.S.get("깎음", []), "머리": [round(v, 1) for v in self.seg["head"]], "머리카락화소": int(self.seg["hair"].sum()),
               "판정": J, "판": self.patch_info, "쓴판": sorted(used), "부위상자": self.boxes,
               "입순서": "".join("닫반벌"[m] for m in self.mouth[::MOUTH_HOLD]),
               "깜빡임칸": [i for i, e in enumerate(self.blink) if e], "영상": vid, "칸붙임": sh, "열쇠그림": self.key_png}
        json.dump(rep, open(os.path.join(self.out, "판정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return rep


def auto_boxes(seg):
    """부위 상자를 주지 않았을 때: 얼굴(피부) 덩어리 테두리로 눈(위 20~60%)·입(아래 55~100%) 상자."""
    f = seg["face"]
    if not f.any(): return {}
    ys, xs = np.nonzero(f); x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max()); h = y1 - y0
    return {"눈": [x0, y0 + int(0.2 * h), x1, y0 + int(0.6 * h)], "입": [x0, y0 + int(0.55 * h), x1, y1 + int(0.05 * h)]}


def plate_mismatch(plate, key):
    """판 기록(.json 「기준」)이 지금 열쇠 그림과 다르면 까닭(다시 그린 판 위에 옛 판을 끼우지 않게)."""
    j = plate[:-4] + ".json"
    if not os.path.exists(j): return None
    try: ref = json.load(open(j, encoding="utf-8")).get("기준")
    except Exception: return None
    if ref and os.path.normcase(os.path.abspath(ref)) != os.path.normcase(os.path.abspath(key)):
        return f"판이 다른 열쇠 그림에서 나옴({os.path.basename(os.path.dirname(os.path.dirname(ref)))}) — 안 씀"
    return None


# ── 내보내기 ──────────────────────────────────────────────────────────────
def ffmpeg_exe():
    p = shutil.which("ffmpeg")
    if p: return p
    try:
        import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception: pass
    try:
        sys.path.insert(0, HERE); import wan_flf
        return wan_flf.ffmpeg_exe(None)
    except Exception: return None


def make_mp4(fr_dir, dst, fps=FPS):
    exe = ffmpeg_exe()
    if not exe: log("  ffmpeg 없음 — 칸 그림만 남김"); return None
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(fr_dir, "%04d.png"),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", "-movflags", "+faststart", dst]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=900, creationflags=NOWIN)
    if r.returncode: log("  ffmpeg 실패", r.stderr[-400:]); return None
    return dst


def _font(sz):
    for p in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
              os.path.join(HERE, "..", "..", "art", "글꼴", "IBMPlexSansKR-Regular.ttf")):
        try: return ImageFont.truetype(p, sz)
        except Exception: continue
    return ImageFont.load_default()


def contact_sheet(frames, seg, dst, mags, hold=3):
    """칸 6장 붙임: 위 줄 = 전체(작게), 가운데 = 머리 확대, 아래 = 흔들림 크기(숨 1~2화소는 뺌, 진할수록 많이 움직임).
    맨 왼쪽은 0칸(원본), 나머지는 흔들림이 큰 잡기 칸 위주."""
    n = len(frames)
    holds = list(range(0, n, hold))
    score = [float(mags[h].max()) for h in holds]
    order = sorted(holds[1:], key=lambda h: -score[holds.index(h)])
    pick = [0] + sorted(order[:5])
    while len(pick) < 6: pick.append(holds[-1])
    ys, xs = np.nonzero(seg["hair"]) if seg["hair"].any() else np.nonzero(np.ones_like(seg["hair"]))
    H, W = frames[0].shape[:2]; pad = 30
    x0, x1, y0, y1 = max(0, xs.min() - pad), min(W, xs.max() + pad), max(0, ys.min() - pad), min(H, ys.max() + pad)
    cw = 384; th = int(cw * H / W); zh = int(cw * (y1 - y0) / (x1 - x0)); lab = 30
    sheet = Image.new("RGB", (cw * 6, lab + th + zh * 2 + 8), (255, 255, 255)); d = ImageDraw.Draw(sheet); ft = _font(18)
    for k, f in enumerate(pick):
        im = Image.fromarray(frames[f])
        sheet.paste(im.resize((cw, th), Image.LANCZOS), (k * cw, lab))
        sheet.paste(im.crop((x0, y0, x1, y1)).resize((cw, zh), Image.LANCZOS), (k * cw, lab + th + 4))
        m = np.clip(mags[f] / 4.0, 0, 1)
        g = (frames[f].astype(np.float32).mean(2, keepdims=True) * 0.3 + 170).repeat(3, 2)
        g = g * (1 - m[..., None]) + np.array([200, 30, 30], np.float32) * m[..., None]
        sheet.paste(Image.fromarray(g.astype(np.uint8)).crop((x0, y0, x1, y1)).resize((cw, zh), Image.LANCZOS), (k * cw, lab + th + zh + 8))
        d.text((k * cw + 8, 4), f"{f}칸 ({f / FPS:.2f}초)" + (" 원본" if f == 0 else f" 최대 {mags[f].max():.1f}화소"), fill=(28, 31, 27), font=ft)
        d.line([(k * cw, 0), (k * cw, sheet.height)], fill=(220, 223, 216))
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    sheet.save(dst, quality=90); return dst


# ── 대표 컴퓨터 명령 ─────────────────────────────────────────────────────────
def _order(rn, art=None):
    p = os.path.join(art or ART, "주문", rn + ".json")
    if not os.path.exists(p): raise RuntimeError("주문 파일 없음: " + p)
    return json.load(open(p, encoding="utf-8"))


def pick_key(c, art=None, exists=os.path.exists):
    """열쇠 그림: 「열쇠그림」 또는 「열쇠그림후보」 중 앞에서부터 있는 것."""
    cands = c.get("열쇠그림후보") or [c.get("열쇠그림")]
    for p in cands:
        q = _ap(p, art)
        if q and exists(q): return q
    return _ap(cands[0], art) if cands and cands[0] else None


def resolve(c, art=None):
    """컷 항목의 상대 경로 → 실제 경로(열쇠 그림 옆 인물자리 자동)."""
    r = dict(c); key = pick_key(c, art); r["열쇠그림"] = key
    for k in ("배치검수", "배경판", "인물자리", "소리"): r[k] = _ap(c.get(k), art)
    if not r.get("인물자리") and key: r["인물자리"] = key[:-4] + "_인물자리.png"
    return r


def plate_jobs(order, rn, art=None, exists=os.path.exists):
    """큐원 판 일감(qwen_edit._ep_batch 형식 — 「변형」 방식이라 열쇠 그림 크기 그대로 읽고 그림). 파일은 만들지 않음."""
    art = art or ART
    out = os.path.join(art, "결과", rn + "_평가용", "완성")
    say = dict(PLATE_SAY, **(order.get("판지시문") or {}))
    jobs, skip = [], []
    for c in order.get("컷") or []:
        if c.get("멈춤"): continue
        key = pick_key(c, art, exists)
        if not key or not exists(key): skip.append(c["id"]); continue
        names = c.get("판") or (PLATES if str(c.get("대사종류") or "대사") == "대사" else EYE_PLATES)
        for i, nm in enumerate(names):
            jobs.append({"이름": f"{c['id']}_{nm}", "dst": os.path.join(out, f"{c['id']}_{nm}.png"), "ref": key, "pose": None,
                         "prompt": say[nm], "seed": int(c.get("씨앗") or 20003) + i,
                         "기록": {"인물": c.get("인물"), "뼈대": None, "원본": c["id"], "방식": "변형", "판": nm, "용도": "움직임 부위 판"}})
    return out, jobs, skip


def main_plates(rn):
    order = _order(rn)
    out, jobs, skip = plate_jobs(order, rn)
    os.makedirs(out, exist_ok=True)
    with Lock(os.path.join(ART, "결과", rn + "_평가용"), "판"):
        if skip: log("  열쇠 그림 없음 — 건너뜀:", skip)
        todo = [j for j in jobs if not os.path.exists(j["dst"])]
        log(f"  판 {len(jobs)}장 중 새로 {len(todo)}장")
        if not todo: return
        sys.path.insert(0, HERE)
        import comfy, qwen_edit as Q, art_setup
        Q._put_node()
        if not comfy.start(): log("  그림 프로그램이 켜지지 않음"); return
        fast = art_setup.step_qwen21_fast().get("4걸음")
        log(f"  4걸음 {fast or '없음(25걸음)'}")
        t = time.time(); n = Q._ep_batch(todo, fast, "움직임 판")
        comfy.free()
        log(f"  판 끝 {n}장 {time.time() - t:.0f}초")


def run_cut(c, od, n, table_default=None, plates_dir=None, mp4_name=None):
    """컷 하나(경로 풀린 항목) → 판정. 멈춤이면 0000.png 한 장만."""
    gid = c["id"]; key = c["열쇠그림"]
    os.makedirs(od, exist_ok=True)
    if c.get("멈춤"):
        fr = os.path.join(od, "칸"); shutil.rmtree(fr, ignore_errors=True); os.makedirs(fr)
        shutil.copyfile(key, os.path.join(fr, "0000.png"))
        rep = {"방식": "멈춤", "칸수": 1, "판정": {"멈춤": True}, "열쇠그림": key}
        json.dump(rep, open(os.path.join(od, "판정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); return rep
    S = cut_settings(c, table_default)
    names = c.get("판") or PLATES
    plates = {nm: os.path.join(plates_dir, f"{gid}_{nm}.png") for nm in names} if plates_dir else {}
    cut = Cut(key, od, c, S, plates, n)
    return cut.run(mp4=os.path.join(od, (mp4_name or gid) + ".mp4"), sheet=os.path.join(od, gid + "_칸붙임.jpg"))


def main_video(rn, art=None):
    art = art or ART
    order = _order(rn, art)
    root = os.path.join(art, "결과", rn + "_평가용"); done = os.path.join(root, "완성")
    n = int(order.get("칸수") or N_FRAMES); rows = []
    with Lock(root, "영상"):
        for c0 in order.get("컷") or []:
            c = resolve(c0, art); gid = c["id"]
            if not c["열쇠그림"] or not os.path.exists(c["열쇠그림"]): log(f"  {gid}: 열쇠 그림 없음"); rows.append({"id": gid, "실패": "열쇠 그림 없음"}); continue
            log(f"  {gid}: 시작 · {os.path.relpath(c['열쇠그림'], art)} · 인물자리 {'있음' if os.path.exists(c['인물자리'] or '') else '없음'}")
            try:
                rep = run_cut(c, os.path.join(root, "움직임", gid), n, order.get("기본"), done)
                log(f"  {gid}: {rep['방식']} · {json.dumps(rep['판정'], ensure_ascii=False)}")
                rows.append(dict(id=gid, **rep))
            except Exception as e:
                import traceback; log(f"  {gid}: 실패 {e}"); traceback.print_exc(); rows.append({"id": gid, "실패": str(e)[:300]})
        json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "컷": rows}, open(os.path.join(root, "움직임_요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main_one(key, out, chk=None, line="", who=None, cfg_path=None):
    """이 작업 공간 시험: 열쇠 그림 한 장(그물 방식). cfg_path 는 컷 항목 json(층·부위상자 등)."""
    c = json.load(open(cfg_path, encoding="utf-8")) if cfg_path else {}
    c.update({"id": c.get("id") or os.path.splitext(os.path.basename(key))[0], "열쇠그림": key, "배치검수": chk or c.get("배치검수"),
              "인물": who or c.get("인물"), "대사": line or c.get("대사", "")})
    rep = run_cut(c, out, int(c.get("칸수") or N_FRAMES), mp4_name=c["id"] + "_머리숨")
    print(json.dumps(rep["판정"], ensure_ascii=False, indent=1))
    return rep


# ── 자체 검사(그림 프로그램·실제 그림 없이) ─────────────────────────────────────
def self_test():
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    H, W = 240, 320
    im = np.full((H, W, 3), (248, 217, 96), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    face = ((xx - 160) ** 2 / 55 ** 2 + (yy - 130) ** 2 / 65 ** 2) <= 1; im[face] = (253, 205, 157)
    hair = (((xx - 160) ** 2 / 70 ** 2 + (yy - 95) ** 2 / 55 ** 2) <= 1) & (yy < 105); im[hair] = (42, 47, 40)
    tip = (xx > 212) & (xx < 262) & (abs(yy - 70 - (xx - 225) * 0.2) < 3); im[tip] = (42, 47, 40)   # 옆으로 삐친 가닥
    im[200:, 90:230] = (190, 197, 123); im[205:235, 150:154] = (120, 130, 80)                          # 옷 + 끈
    d = tempfile.mkdtemp(); key = os.path.join(d, "k.png"); Image.fromarray(im.astype(np.uint8)).save(key)
    pl = im.copy(); pl[120:126, 130:190] = (30, 30, 30); Image.fromarray(pl.astype(np.uint8)).save(os.path.join(d, "k_눈감음.png"))
    pm = im.copy(); pm[160:172, 140:180] = (120, 40, 40); Image.fromarray(pm.astype(np.uint8)).save(os.path.join(d, "k_입벌림.png"))
    c = {"id": "k", "열쇠그림": key, "대사": "괜찮아, 되지!", "부위상자": {"눈": [110, 105, 210, 145], "입": [120, 150, 200, 185]},
         "층": {"머리카락": {"세기px": 30}, "눈": {"깜빡칸": [12]}, "옷자락": [{"상자": [140, 203, 165, 240], "고정쪽": "위", "세기px": 9}]}}
    S = cut_settings(c)
    must(S["층"]["머리카락"]["세기px"] == 8.0 and S["층"]["옷자락"][0]["세기px"] == 4.0 and len(S["깎음"]) == 2, f"상한 깎음 {S['깎음']}")
    cut = Cut(key, os.path.join(d, "o"), c, S, {"눈감음": os.path.join(d, "k_눈감음.png"), "입벌림": os.path.join(d, "k_입벌림.png")}, n=48)
    s = cut.seg
    must(s["hair"][73, 240] and not s["hair"][130, 160], f"머리카락: 삐친 가닥은 머리카락, 얼굴 가운데는 아님 (머리카락 {int(s['hair'].sum())}화소)")
    w = cut.wf[0]
    must(w[73, 240] > 0.5 and w[60, 160] < 0.05, f"세기: 가닥 끝 {w[73, 240]:.2f} · 정수리 {w[60, 160]:.2f}")
    rep = cut.run(save_frames=True, mp4=None, sheet=os.path.join(d, "o", "붙임.jpg"))
    J = rep["판정"]
    must(J["머리·몸 밖 변화"] == "통과", f"머리·몸 밖은 안 변함 {J['머리·몸 밖 변화비율']}")
    must(J["흰테"] == "통과", f"흰 테 없음 {J['흰테화소_최대']}")
    must(J["깜빡임수"] == 1 and "눈감음" in rep["쓴판"], f"깜빡임 1번 {J['깜빡임수']}")
    must("입벌림" in rep["쓴판"] and J["입바뀜수"] >= 2, f"입 판(빈 설정 {{}} 도 켜짐): 벌림 끼움 {J['입바뀜수']}번 바뀜")
    must(J["가닥끝최대이동px"] > 3 and J["정수리"] == "통과", f"가닥 끝 {J['가닥끝최대이동px']}px · 정수리 {J['정수리이동px']}px")
    must(rep["층"]["옷자락"] == 1 and len(os.listdir(os.path.join(d, "o", "칸"))) == 48, "옷자락 층 1개 · 칸 48장")
    sw = cut.sways[0]; mag = [float(np.abs(cut.disp(f)[0])[220:240, 140:165].max()) for f in (0, 30)]
    must(mag[0] == 0 and mag[1] > 0.3, f"옷자락: 0칸 멈춤 → 뒤에 흔들림 {mag}")
    sq, how = mouth_from_text("괜찮아, 인테리어 하면 되지!", 0.9, 96)
    must(how == "대사길이" and sq[0] == 0 and max(sq) == 2 and sq[-1] == 0 and all(len(set(sq[i:i + 3])) == 1 for i in range(0, 96, 3)), "입 순서: 0.9초 정적 → 대사 → 끝 닫음, 3칸 단위")
    must([breath_offset(f, px=2) for f in (0, 5)] == [0, 0] and max(breath_offset(f, px=2) for f in range(96)) == 2, "숨: 6칸 잡기·정수 2화소까지")
    must(cut_settings({"대사종류": "속말"})["층"]["입"] is False, "속말 컷은 입 끔")
    rs = run_cut({"id": "m", "열쇠그림": key, "멈춤": True}, os.path.join(d, "m"), 96)
    must(rs["방식"] == "멈춤" and os.listdir(os.path.join(d, "m", "칸")) == ["0000.png"], "멈춤 컷: 정지 그림 한 장")
    json.dump({"기준": os.path.join(d, "다른.png")}, open(os.path.join(d, "k_눈감음.json"), "w"))
    must(plate_mismatch(os.path.join(d, "k_눈감음.png"), key) is not None, "다른 열쇠 그림에서 나온 판은 안 씀")
    o, js, sk = plate_jobs({"컷": [{"id": "k05a", "인물": "sin", "열쇠그림후보": ["결과/b4/k05a.png", "결과/a/완성/k05a.png"]},
                                 {"id": "k05f", "대사종류": "속말", "열쇠그림": "결과/a/완성/k05f.png"}, {"id": "x", "멈춤": True, "열쇠그림": "y"}]},
                           "움직임1", art=d, exists=lambda p: "b4" not in p)
    must(len(js) == 7 and js[0]["ref"].endswith(os.path.join("a", "완성", "k05a.png")) and js[0]["기록"]["방식"] == "변형"
         and all("Only change the" in j["prompt"] for j in js), "판 일감: 대사 컷 5장 + 속말 컷 눈 2장, 후보 중 있는 열쇠 그림, 멈춤 컷 없음")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else "자체검사"
    t = time.time()
    try:
        if cmd == "자체검사": sys.exit(0 if self_test() else 1)
        elif cmd == "판": main_plates(a[1])
        elif cmd == "영상": main_video(a[1])
        elif cmd == "한컷": main_one(a[1], a[2], a[3] if len(a) > 3 and a[3] != "-" else None, a[4] if len(a) > 4 else "",
                                     a[5] if len(a) > 5 else None, a[6] if len(a) > 6 else None)
        else: print("모르는 명령:", cmd); sys.exit(2)
    except RuntimeError as e:
        log("  멈춤:", e); sys.exit(1)
    log(f"  끝 {time.time() - t:.0f}초")
