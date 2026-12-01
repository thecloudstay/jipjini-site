# -*- coding: utf-8 -*-
r"""열쇠 그림 한 장 → 층 나눠 움직이기(본 공정, 2026-12-01 대표 확정 「다」). 컷 목록(움직임표 json)을 받아 일괄로 돈다.
조사: art/점검/조사_배우움직임.md. 첫 판 컷 k05a.

2판(2026-12-01 대표 「하나도 안 움직이네」): 1판은 가닥 끝 4.5화소(1152 화면)라 사람 눈에 안 보였다. 원인은 셋 —
  ① 폭 상한이 너무 작았다(머리카락 8화소) ② 계속 미세하게 떠는 바람 하나뿐이라 「사건」이 없었다 ③ 판정이 「변해도 되는 곳만 변했나」만 보고
  「보이나」를 안 봤다. → 상한을 머리 폭 기준으로 다시 잡고, 90년대식 「연기 지시」(바람 한 번·끄덕·갸웃·까딱·들썩·숨)를 시간표로 넣고,
  머리카락을 가닥 무리로 나눠 서로 다른 늦음으로 따라오게, 「보이나」 판정을 넣었다.

층(뒤에서 앞으로)
  배경판   주문 「배경판」(+ 열쇠 그림 옆 <id>_인물자리.png)이 있으면 그것, 없으면 열쇠 그림에서 인물 자리를 둘레 색으로 메운 판
  몸·얼굴  인물에서 머리카락을 뺀 층(앞머리 밑 이마는 피부색으로 메움). 숨·들썩(어깨·가슴 오르내림 + 몸통 아주 약한 늘임),
           머리 전체 회전·끄덕(목 둘레는 부드럽게 이어짐), 눈·입 판 바꿔 끼우기, 옷자락·소품 흔들림
  머리카락 가닥 무리(앞머리·옆머리 왼·오른·뒷머리·삐침)마다 다른 용수철 — 머리가 움직이면 늦게 따라오고 지나쳤다 돌아옴, 바람 한 번이면 쓸렸다 2~3번 잦아듦
  드러난 자리는 아래 층이 보이므로 구멍·늘어짐이 없다.

연기 지시(컷 「연기」 목록, 없으면 움직임주문.py 가 각본·심리표 「겉」에서 정함)
  {"동작": "바람", "초": 0.4, "방향": 1}   한쪽으로 쓸렸다 되돌아오며 2~3번 잦아듦(실내 컷엔 넣지 않음)
  {"동작": "끄덕", "초": 1.0}             머리 아래로 까딱 크게 → 되돌아옴(머리카락 늦게)
  {"동작": "갸웃", "초": 2.4, "방향": -1, "길이초": 0.8}   머리 2~4도 기울였다 돌아옴
  {"동작": "까딱", "초": 0.9}             말 시작마다 작은 끄덕(대사 컷은 입 순서에서 자동)
  {"동작": "들썩", "초": 0.3}             어깨가 빠르게 올라갔다 내려앉음(으쓱·놀람)
  세기(「세기」: 약 0.5 · 중 1.0 · 강 1.6)를 곱하고, 「상한」으로 깎는다. 기본 3칸 잡기(숨은 6칸).

명령(대표 컴퓨터: art_jobs 「실행」 → 도구\움직임.py. 창 없음·회차 잠금·기록은 요청\기록\<요청이름>.txt + 결과 폴더 판정 json)
  python layer_motion.py 판 <회차>     주문\<회차>.json 컷마다 큐원 편집으로 눈 2장·입 3장 판(그래픽 카드, 이미 있는 판은 건너뜀)
  python layer_motion.py 영상 <회차>   칸 그림 + mp4 + 칸 붙임 + 판정(그래픽 카드 없이). 컷 하나가 실패해도 다음 컷으로
  python layer_motion.py 한컷 <열쇠그림> <출력폴더> [검수json|-] [대사] [인물id] [설정json]   이 작업 공간 시험
  python layer_motion.py 세기비교 <열쇠그림> <출력폴더> [검수json|-] [설정json]   약·중·강 나란히 mp4
  python layer_motion.py 자체검사
움직임표(주문\<회차>.json):
  {"회차", "칸수": 96, "기본": {"잡기": 3, "세기": "중", "상한": {...}, "층": {...}}, "판지시문": {판이름: 영어}, "컷": [
    {"id", "인물", "열쇠그림후보": [...], "배치검수", "배경판", "인물자리", "대사", "대사종류": "대사|속말|해설", "대사시작초", "소리", "실내": true,
     "부위상자": {"눈": [x0,y0,x1,y1], "입": [...]}, "판": [...], "씨앗", "멈춤": false, "세기": "중",
     "연기": [{"동작": "들썩", "초": 0.3}, ...], "연기근거": "각본·심리표 글",
     "층": {"머리카락": {}, "숨": {"px": 5}, "눈": {"깜빡칸": [42]}, "입": {}, "옷자락": [{"상자": [...], "고정쪽": "위", "세기px": 12}], "소품": [...]}}]}
  층 값을 false 로 주면 그 층을 끔. 컷 「층」은 「기본」 「층」 위에 덮어씀.
결과: 결과\<회차>_평가용\완성\<id>_<판>.png(판) · 결과\<회차>_평가용\움직임\<id>\칸\0000.png… · <id>.mp4 · <id>_칸붙임.jpg · 판정.json · 움직임_요약.json
편집(리모션) 연결(sh-series tools/s01L/move_link.py): edit_build.py 가 결과\s01L움직임*_평가용\움직임\<id>\칸\ 의 서로 다른 칸만 public/s01L/edit/move/<id>/ 로
  옮기고 시간표 「움직임」에 차례를 적음 → S01LEdit.tsx 의 Pic 이 컷 안 칸 번호대로 갈아 끼움. 칸 폴더가 없거나 멈춤·「안 보임」·다른 그림에서 나온 움직임이면 정지 그림.
허가: 우리 코드. 판은 큐원 그림 2.1(qwen_edit EP_LIC 와 같음). ffmpeg 은 따로 실행만(창 없이).
"""
import copy, json, math, os, shutil, subprocess, sys, time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("JJ_ART", r"D:\art_train")
NOWIN = 0x08000000 if os.name == "nt" else 0
FPS = 24
N_FRAMES = 96
HAIR_HOLD = 3
BREATH_HOLD = 6
MOUTH_HOLD = 3
BLINK = ("눈반", "눈감음", "눈반")
LEVEL = {"약": 0.5, "중": 1.0, "강": 1.6}
VIEW_W = 720        # 「보이나」 판정은 보통 크기(가로 720)로 줄였을 때의 화소로 잰다

# 상한(2판) — 머리카락 끝은 머리 폭 비율(6~10%, 20~40화소), 옷자락·끈 10~20, 숨 4~6(+몸통 약한 늘임), 들썩·끄덕·갸웃.
DEFAULT = {
    "잡기": 3, "세기": "중",
    "상한": {"머리카락폭비": 0.10, "머리카락px": 40.0, "옷자락px": 20.0, "소품px": 12.0, "숨px": 6, "들썩px": 14.0, "끄덕px": 12.0, "갸웃도": 4.0},
    "중값": {"머리카락폭비": 0.07, "숨px": 5, "들썩px": 10.0, "끄덕px": 8.0, "까딱px": 3.0, "갸웃도": 3.0, "옷자락px": 12.0, "소품px": 6.0},
    "층": {"머리카락": {}, "숨": {"주기초": 3.2, "잡기": 6}, "눈": {"깜빡칸": [42]}, "입": {}, "옷자락": [], "소품": []},
}
EVENTS = ("바람", "끄덕", "갸웃", "까딱", "들썩")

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
    # 2026-12-01 고침(대표 컴퓨터 자체검사 실패 원인): 주문의 「결과/…」 사이 글자가 「/」라 윈도에서 「\」와 섞여 경로 비교가 어긋남 → 늘 정규화
    q = p if (os.path.isabs(p) or p.startswith("/")) else os.path.join(art or ART, p)
    return os.path.normpath(q)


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
        # 인물 뒤에 붙은 진한 갈색 문틀·붉은 선반은 인물이 아님(1판 세기 시험에서 머리와 함께 들려 조각남). 얼굴 안(입 속 붉은색)은 남김
        fz = nd.binary_dilation(nd.binary_fill_holes(nd.binary_closing(face, iterations=8)), iterations=4)
        brown = ((R - B) > 40) & (v_ < 190) & ~skin
        red = ((h_ < 12) | (h_ > 235)) & (s_ > 70) & ~skin
        person &= ~((brown | red) & ~fz & ~hair)
        person = nd.binary_opening(person, iterations=2) | hair | face
        lab, n = nd.label(person)
        if n > 1: person = lab == (np.argmax(nd.sum(person, lab, range(1, n + 1))) + 1)
        person = nd.binary_fill_holes(nd.binary_closing(person, iterations=4)) | person
        # 메움으로 딸려 들어온 배경(엄지와 손가락 사이로 보이는 노란 벽·문틀)은 뺌 — 손과 함께 들려 「손에 벽 조각이 붙어 다님」(2판 세기 비교에서 봄).
        # 남기는 것: 옷·피부·머리카락·얼굴 둘레(눈 흰자·이·안경)·어두운 선. 벽 노랑(색상 29~37)·문틀 갈색은 빠짐
        wall = (h_ >= 29) & (h_ < 38) & (s_ > 60) & (v_ > 150)
        disc = (xx - cx) ** 2 + (yy - cy) ** 2 < (1.6 * r) ** 2
        mouth_zone = nd.binary_fill_holes(nd.binary_closing((skin & disc) | hair, iterations=6)) & disc & ~((skin & disc) | hair)   # 살·머리에 둘러싸인 곳 = 벌린 입·이·눈 흰자
        metal = disc & (s_ < 60) & (v_ > 110) & nd.binary_dilation(skin | hair, iterations=18)   # 귀고리·안경다리 같은 회색 소품
        keep = ((cloth | skin | hair | fz | metal | ((mx < 110) & ~brown)) & ~wall) | mouth_zone
        lost = person & ~keep
        thick = nd.binary_opening(lost, iterations=3)          # 손금·옷 주름 같은 가는 선, 소매 밝은 곳 작은 점은 남기고 굵은 배경 조각만
        if thick.any():
            big = nd.binary_propagation(thick, mask=lost)
            lab, n = nd.label(big)
            if n: big = np.isin(lab, 1 + np.nonzero(nd.sum(big, lab, range(1, n + 1)) > 60)[0])
            person &= ~big
        # 윤곽선까지 인물(2판 고침: 손이 움직일 때 검은 테두리가 배경에 남고 손은 테 없이 떠 보였음)
        person |= nd.binary_dilation(person, iterations=4) & (mx < 120) & ~(((R - B) > 40) & ~nd.binary_dilation(person, iterations=1))
    # 머리카락 둘레의 어두운 인물 화소(가는 가닥 끝·귀 옆 머리 윤곽)는 머리카락으로 — 몸 층에 남으면 머리카락이 늦게 따라올 때 조각이 떨어져 보임
    near_h = nd.binary_dilation(hair, iterations=max(6, int(0.06 * r)))
    fzz = nd.binary_dilation(nd.binary_fill_holes(nd.binary_closing(face, iterations=8)), iterations=2)
    hair = hair | (person & near_h & (mx < 90) & ~fzz & (yy < cy + 0.6 * r))
    return {"hair": hair, "face": face, "person": person, "head": (float(cx), float(cy), float(r)), "core": core}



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




# ── 머리 부위: 턱·목 기준점, 머리 층 무게, 가닥 무리 ──────────────────────────────
def head_parts(seg):
    """→ dict(chin, pivot, head_mask, hw(머리 회전 무게 0~1, 목 둘레 부드럽게), groups{이름: 무게}, crown, width).
    턱: 얼굴(피부) 덩어리의 가로 폭이 가장 넓은 줄 아래에서 처음으로 폭이 절반 밑으로 떨어지는 줄(목 시작)."""
    from scipy import ndimage as nd
    hair, face, person = seg["hair"], seg["face"], seg["person"]
    cx, cy, r = seg["head"]; H, W = hair.shape
    yy, xx = np.mgrid[0:H, 0:W]
    if face.any():
        rows = face.sum(1); top = int(np.nonzero(rows)[0][0]); peak = int(np.argmax(rows))
        chin = next((y for y in range(peak, H) if rows[y] < 0.5 * rows[peak]), int(np.nonzero(rows)[0][-1]))
        fx = np.nonzero(face[top:chin].any(0))[0]; fx0, fx1 = int(fx[0]), int(fx[-1])
        fcx = float(np.median(np.nonzero(face[peak])[0]))
    else:
        chin, fx0, fx1, fcx, top = int(cy + 0.8 * r), int(cx - 0.7 * r), int(cx + 0.7 * r), cx, int(cy - 0.3 * r)
    head = nd.binary_fill_holes(nd.binary_closing(hair | (face & (yy < chin)), structure=np.ones((15, 15)))) & (yy < chin + 4)
    hw = nd.gaussian_filter(head.astype(np.float32), 2.0)
    neck = face & (yy >= chin) & (yy < chin + 0.35 * r)          # 목 피부만(옷깃은 몸을 따름 — 세로 이음선이 생기지 않게)
    hw = np.maximum(hw, neck * np.clip(1 - (yy - chin) / (0.35 * r), 0, 1))        # 목: 턱에서 멀어질수록 몸을 따름(이음 늘임)
    pivot = (fcx, float(chin))
    ys, xs = np.nonzero(hair) if hair.any() else (np.array([cy - r]), np.array([cx]))
    crown = (float(np.median(xs[ys < ys.min() + 0.2 * r])), float(ys.min() + 0.4 * r))
    rad = np.hypot(xx - crown[0], yy - crown[1])
    wr = np.clip((rad - 0.35 * r) / (0.8 * r), 0, 1)
    # 삐침: 굵게 깎아 남은 덩어리 밖으로 삐친 가닥
    e = max(4, int(round(0.055 * r)))
    bulk = nd.binary_erosion(hair, iterations=e); lab, n = nd.label(bulk)
    if n: bulk = lab == (np.argmax(nd.sum(bulk, lab, range(1, n + 1))) + 1)
    bulk = nd.binary_dilation(bulk, iterations=e) & hair
    tip = np.clip(nd.distance_transform_edt(~bulk) / max(8.0, 0.16 * r), 0, 1) * hair
    fore = hair & (yy > top - 0.1 * r) & (xx >= fx0) & (xx <= fx1)
    left = hair & (xx < fx0 + 0.05 * r) & ~fore & (yy > crown[1] - 0.1 * r)
    right = hair & (xx > fx1 - 0.05 * r) & ~fore & (yy > crown[1] - 0.1 * r)
    back = hair & ~fore & ~left & ~right
    G = {"앞머리": (fore, 0.75, 2.1, 0.30), "옆머리왼": (left, 1.0, 1.55, 0.22), "옆머리오른": (right, 1.0, 1.7, 0.22),
         "뒷머리": (back, 0.45, 2.4, 0.32), "삐침": (tip > 0.25, 1.0, 1.25, 0.16)}
    groups = {}
    for k, (m, gain, f0, z) in G.items():
        w = (np.maximum(wr, tip) if k == "삐침" else wr) * gain * m
        if w.any(): groups[k] = {"w": w.astype(np.float32), "f0": f0, "zeta": z}
    return {"chin": chin, "pivot": pivot, "head": head, "hw": np.clip(hw, 0, 1).astype(np.float32), "groups": groups, "crown": crown,
            "width": float(fx1 - fx0) if face.any() else 2 * r, "face_box": (fx0, top, fx1, chin)}


def clean_plate(img, person):
    """배경판이 없을 때: 인물 자리를 둘레 배경 색으로 메움(움직여 드러나는 좁은 틈만 보이므로 충분). cv2 가 있으면 글씨 메우기, 없으면 가장 가까운 배경 색."""
    from scipy import ndimage as nd
    m = nd.binary_dilation(person, iterations=5)
    try:
        import cv2
        soft = cv2.inpaint(img.astype(np.uint8), m.astype(np.uint8) * 255, 6, cv2.INPAINT_TELEA).astype(np.float32)
    except Exception:
        _, (iy, ix) = nd.distance_transform_edt(m, return_indices=True)
        soft = np.where(m[..., None], nd.gaussian_filter(img[iy, ix], (3, 3, 0)), img)
    # 2판 고침: 글씨 메우기만 쓰면 인물 뒤 문틀·선반 같은 곧은 선이 번져 「갈색 얼룩」이 됨(세기 비교 강 72칸).
    # 구멍 화소마다 위·아래·왼·오른 네 쪽의 가장 가까운 배경 화소를 보고, 그 바깥으로 같은 색이 곧게 이어지는 쪽(= 그 방향으로 뻗은 선·면)을
    # 골라 그 색을 곧게 끌어옴(가까울수록 우선). 움직여 드러나는 곳은 인물 테두리에서 수십 화소 안이라 이것으로 충분.
    out = soft.copy()
    best = np.full(m.shape, 1e9, np.float32)
    for axis in (0, 1):
        A = np.moveaxis(img, axis, 0); M = np.moveaxis(m, axis, 0); n = M.shape[0]
        cols = np.broadcast_to(np.arange(M.shape[1])[None, :], M.shape); pos = np.arange(n)[:, None]
        idx = np.where(~M, pos, -1); lo = np.maximum.accumulate(idx, axis=0)
        idx2 = np.where(~M, pos, n); hi = np.flip(np.minimum.accumulate(np.flip(idx2, 0), axis=0), 0)
        for e, step in ((lo, -1), (hi, 1)):
            ok = M & (e >= 0) & (e < n)
            ec = np.clip(e, 0, n - 1)
            a = A[ec, cols]
            f1 = A[np.clip(ec + step * 6, 0, n - 1), cols]; f2 = A[np.clip(ec + step * 14, 0, n - 1), cols]
            cons = np.maximum(np.abs(a - f1).max(-1), np.abs(a - f2).max(-1))      # 바깥으로 곧게 같은 색인가
            cost = np.where(ok, cons + 0.6 * np.abs(pos - e), 1e9).astype(np.float32)
            val, cost = np.moveaxis(a, 0, axis), np.moveaxis(cost, 0, axis)
            take = cost < best
            out[take] = val[take]; best = np.where(take, cost, best)
    try:
        import cv2
        out = np.where(m[..., None], cv2.medianBlur(np.clip(out, 0, 255).astype(np.uint8), 5).astype(np.float32), out)   # 방향이 갈린 경계의 잔 톱니 정리
    except Exception: pass
    return np.where(m[..., None], out, img)


def fill_under(img, hole, src):
    """hole 화소를 src 의 가장 가까운 화소 색으로(앞머리 밑 이마 = 피부색)."""
    from scipy import ndimage as nd
    if not hole.any() or not src.any(): return img
    _, (iy, ix) = nd.distance_transform_edt(~src, return_indices=True)
    out = img.copy(); out[hole] = img[iy[hole], ix[hole]]
    return out


# ── 연기 시간표(사건 → 칸별 값) ──────────────────────────────────────────────
def _ease(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def spring(u, f0, zeta, fps=FPS):
    """입력 u(칸별)를 따라가는 감쇠 용수철의 위치(늦게 따라오고 지나쳤다 돌아옴)."""
    w0 = 2 * np.pi * f0; dt = 1.0 / fps; x = v = 0.0; out = np.zeros(len(u))
    for i, ui in enumerate(u):
        for _ in range(4):   # 잘게 나눠 적분(빠른 용수철이 튀지 않게)
            a = w0 * w0 * (ui - x) - 2 * zeta * w0 * v; v += a * dt / 4; x += v * dt / 4
        out[i] = x
    return out


def timeline(events, n, k, cap, mid, fps=FPS):
    """사건 목록 → 칸별 {각도(도), 머리dy, 어깨dy(위=음), 바람}. k = 세기 배율. 상한으로 깎음."""
    t = np.arange(n) / fps
    ang = np.zeros(n); hdy = np.zeros(n); sdy = np.zeros(n); wind = np.zeros(n); notes = []
    for e in events or []:
        kind, t0 = e.get("동작"), float(e.get("초", 0)); s = float(e.get("세기", 1.0)) * k; d = int(e.get("방향", 1)) or 1
        if kind == "갸웃":
            L = float(e.get("길이초", 0.9)); a = min(mid["갸웃도"] * s, cap["갸웃도"])
            ang += d * a * (_ease((t - t0) / 0.25) - _ease((t - t0 - L) / 0.35))
        elif kind == "끄덕":
            a = min(mid["끄덕px"] * s, cap["끄덕px"])
            hdy += a * (_ease((t - t0) / 0.15) - _ease((t - t0 - 0.2) / 0.25)); ang += d * 0.8 * s * (_ease((t - t0) / 0.15) - _ease((t - t0 - 0.2) / 0.25))
        elif kind == "까딱":
            a = min(mid["까딱px"] * s, cap["끄덕px"])
            hdy += a * (_ease((t - t0) / 0.1) - _ease((t - t0 - 0.12) / 0.2))
        elif kind == "들썩":
            a = min(mid["들썩px"] * s, cap["들썩px"]); L = float(e.get("길이초", 0.45))
            sdy -= a * (_ease((t - t0) / 0.12) - _ease((t - t0 - L) / 0.35))
        elif kind == "바람":
            L = float(e.get("길이초", 0.5))
            wind += d * s * (_ease((t - t0) / 0.25) - _ease((t - t0 - L) / 0.3))
        else: notes.append(f"모르는 동작 {kind}")
    ang = np.clip(ang, -cap["갸웃도"], cap["갸웃도"])
    return {"각도": ang, "머리dy": hdy, "어깨dy": sdy, "바람": wind}, notes


def speech_bobs(mouth, hold=MOUTH_HOLD, fps=FPS):
    """입 순서에서 말 시작(0.25초 넘는 닫힘 뒤 열림)마다 「까딱」."""
    ev, closed = [], 99
    for i in range(0, len(mouth), hold):
        if mouth[i] == 0: closed += hold
        else:
            if closed >= int(0.25 * fps): ev.append({"동작": "까딱", "초": i / fps})
            closed = 0
    return ev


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




def cut_settings(c, table_default=None):
    """기본(DEFAULT) ← 움직임표 「기본」 ← 컷 「층」·「세기」. 상한을 넘는 폭은 깎고 기록."""
    s = _merge(DEFAULT, table_default or {})
    s["층"] = _merge(s["층"], c.get("층") or {})
    if c.get("세기") is not None: s["세기"] = c["세기"]
    cap, cut_down = s["상한"], []
    b = s["층"].get("숨")
    if isinstance(b, dict) and b.get("px") is not None and b["px"] > cap["숨px"]: cut_down.append(f"숨 {b['px']}→{cap['숨px']}"); b["px"] = cap["숨px"]
    h = s["층"].get("머리카락")
    if isinstance(h, dict) and h.get("세기px") is not None and h["세기px"] > cap["머리카락px"]:
        cut_down.append(f"머리카락 {h['세기px']}→{cap['머리카락px']}"); h["세기px"] = cap["머리카락px"]
    for kind, key in (("옷자락", "옷자락px"), ("소품", "소품px")):
        for it in s["층"].get(kind) or []:
            if it.get("세기px") is not None and it["세기px"] > cap[key]: cut_down.append(f"{kind} {it['세기px']}→{cap[key]}"); it["세기px"] = cap[key]
    if str(c.get("대사종류") or "대사") != "대사": s["층"]["입"] = False     # 속말·해설: 입 안 움직임
    s["깎음"] = cut_down
    return s


def level_of(v):
    return float(LEVEL.get(v, v)) if v is not None else 1.0


class Cut:
    def __init__(self, key_png, out_dir, cfg=None, settings=None, plates=None, n=N_FRAMES):
        from scipy import ndimage as nd
        self.t0 = time.time(); cfg = cfg or {}; S = settings or cut_settings(cfg)
        self.S, self.L, self.cfg = S, S["층"], cfg
        self.key_png, self.out, self.n = key_png, out_dir, n
        self.hold = int(S.get("잡기") or 3); self.k = level_of(S.get("세기"))
        cap, mid = S["상한"], S["중값"]
        self.img = _rgb(key_png); H, W = self.img.shape[:2]; self.W, self.H = W, H
        head = head_from_check(cfg.get("배치검수"), cfg.get("인물"), W, H)
        alpha = None; person = cfg.get("인물자리")
        if person and os.path.exists(person):
            alpha = np.asarray(Image.open(person).convert("L").resize((W, H), Image.NEAREST)).astype(np.float32) / 255.0
        self.seg = segment(self.img, head, alpha)
        self.P = head_parts(self.seg)
        hair, face, per = self.seg["hair"], self.seg["face"], self.seg["person"]
        if cfg.get("배경판") and os.path.exists(cfg["배경판"]) and alpha is not None:
            self.plate = np.asarray(Image.open(cfg["배경판"]).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32); self.mode = "층(인물자리+배경판)"
        else:
            self.plate = clean_plate(self.img, per); self.mode = "층(배경 메움)"
        # 몸·얼굴 층: 인물 − 머리카락 + 앞머리 밑 이마(피부색으로 메움)
        r = self.seg["head"][2]
        self.under = hair & nd.binary_dilation(face, iterations=max(4, int(0.15 * r)))
        # 머리카락 속(가장자리에서 깊은 곳)은 몸 층에도 남겨 둠 — 가닥이 늦게 따라올 때 머리 안쪽에 배경이 비쳐 노란 점이 생기지 않게(2판 고침)
        inner = nd.binary_erosion(hair, iterations=max(6, int(0.1 * r)))
        self.a_base = nd.gaussian_filter(((per & ~hair) | self.under | inner).astype(np.float32), 0.7)
        self.a_hair = nd.gaussian_filter(hair.astype(np.float32), 0.7)
        _, (self.uy, self.ux) = nd.distance_transform_edt(~face, return_indices=True) if face.any() else (None, (None, None))
        # 세기·상한
        self.hair_cap = float(min(cap["머리카락폭비"] * self.P["width"], cap["머리카락px"]))
        hl = self.L.get("머리카락")
        self.hair_on = on(hl)
        hl = hl if isinstance(hl, dict) else {}
        self.hair_amp = float(min(hl.get("세기px") or mid["머리카락폭비"] * self.P["width"] * self.k, self.hair_cap))
        br = self.L.get("숨"); br = (br if isinstance(br, dict) else {}) if on(br) else None
        self.breath = (min(float(br.get("px") or mid["숨px"] * self.k), cap["숨px"]), float(br.get("주기초", 3.2)), int(br.get("잡기", 6))) if br is not None else (0.0, 3.2, 6)
        yy = np.arange(H, dtype=np.float32)[:, None]
        ysh = self.P["chin"] + 0.3 * r
        self.ramp = np.clip(1 - (yy - ysh) / max(1.0, H - ysh), 0.0, 1.0) * np.ones((1, W), np.float32)   # 어깨 위 1 → 화면 아래 끝 0(몸통 약한 늘임, 아래 끝에 틈이 안 생김)
        self.ramp = self.ramp * nd.gaussian_filter(nd.binary_dilation(per, iterations=3).astype(np.float32), 2.0)
        # 입·눈
        mo = self.L.get("입")
        if not on(mo): self.mouth, self.mouth_how = [0] * n, "끔"
        elif cfg.get("소리") and os.path.exists(cfg["소리"]): self.mouth, self.mouth_how = mouth_from_wav(cfg["소리"], n)
        else: self.mouth, self.mouth_how = mouth_from_text(cfg.get("대사") or "", float(cfg.get("대사시작초") or 0.9), n)
        ey = self.L.get("눈"); ey = (ey if isinstance(ey, dict) else {}) if on(ey) else None
        self.blink = blink_plan(n, at=tuple(ey.get("깜빡칸") or (42,))) if ey is not None else [None] * n
        # 연기 시간표
        ev = list(cfg.get("연기") or [])
        if on(mo) and not any(e.get("동작") == "까딱" for e in ev) and not cfg.get("까딱끔"): ev += speech_bobs(self.mouth)
        if cfg.get("실내", True) and any(e.get("동작") == "바람" for e in ev) and not cfg.get("실내바람허용"):
            ev = [e for e in ev if e.get("동작") != "바람"]; self.notes = ["실내 컷이라 바람을 뺌"]
        else: self.notes = []
        self.events = ev
        self.T, nt = timeline(ev, n, self.k, cap, mid); self.notes += nt
        pv = self.P["pivot"]
        self.head_dy_in = self.T["머리dy"] + self.T["어깨dy"]          # 머리는 어깨 위에 얹혀 있음(숨은 칸마다 따로 더함)
        self.gsig = {}
        for gname, g in self.P["groups"].items():
            self.gsig[gname] = {"각": spring(self.T["각도"], g["f0"], g["zeta"]), "dy": spring(self.head_dy_in, g["f0"], g["zeta"]),
                                "바람": spring(self.T["바람"], g["f0"] * 0.85, g["zeta"] * 0.9)}
        # 옷자락·소품
        self.sways = []
        for kind in ("옷자락", "소품"):
            for i, it in enumerate(self.L.get(kind) or []):
                if not it or not it.get("상자"): continue
                base = per if (kind == "옷자락" and not it.get("상자전체")) else None
                w, m, ux, uy, bx = sway_field(it["상자"], it.get("고정쪽", "위" if kind == "옷자락" else "왼"), base, W, H)
                amp = float(min(it.get("세기px") or mid[kind + "px"] * self.k, cap[kind + "px"]))
                drive = self.T["어깨dy"] * 0.0 + np.gradient(self.head_dy_in) * 3 + self.T["바람"]   # 몸이 움직이면 흔들림(+바람)
                drive = drive + 0.35 * np.sin(2 * np.pi * np.arange(n) / FPS / 2.2 + i)           # 숨에 딸린 작은 흔들림
                sig = spring(drive, 1.6 if kind == "옷자락" else 1.1, 0.18)
                sig = sig / (np.abs(sig).max() + 1e-6)
                self.sways.append({"종류": kind, "w": w, "m": m, "u": (ux, uy), "box": bx, "amp": amp, "sig": sig, "잡기": int(it.get("잡기", self.hold))})
        # 눈·입 판
        self.patches, self.patch_info = {}, {}
        self.boxes = dict(auto_boxes(self.seg), **(cfg.get("부위상자") or {}))
        for nm, p in (plates or {}).items():
            if not (p and os.path.exists(p)): continue
            if (nm in EYE_PLATES and ey is None) or (nm in MOUTH_PLATES and not on(mo)): continue
            why = plate_mismatch(p, key_png)
            if why: self.patch_info[nm] = why; continue
            box = self.boxes.get("눈" if nm in EYE_PLATES else "입")
            if not box: self.patch_info[nm] = "부위 상자 없음 — 안 씀"; continue
            got = part_patch(self.img, _rgb(p), box)
            if got is None: self.patch_info[nm] = "원본과 다른 곳이 없음 — 안 씀"; continue
            self.patches[nm] = got[:2]; self.patch_info[nm] = got[2]
        yy2, xx2 = np.mgrid[0:H, 0:W].astype(np.float32)
        self.rx, self.ry = xx2 - pv[0], yy2 - pv[1]

    def _breath(self, f):
        px, per, hold = self.breath
        if not px: return 0.0
        t = (f // hold) * hold / FPS
        return float(round(px * 0.5 * (1 - math.cos(2 * math.pi * t / per)) * 2) / 2)   # 반 화소 단위

    def state(self, f):
        fh = (f // self.hold) * self.hold
        return (fh, self._breath(f), tuple(f // s["잡기"] for s in self.sways), self.blink[f], self.mouth[f])

    def fields(self, f):
        """→ (몸·얼굴 층 변위, 머리카락 층 변위) 각 (dx, dy). 뒤로 당겨 그리기(out(p) = src(p − d))."""
        from scipy import ndimage as nd
        fh = (f // self.hold) * self.hold; b = self._breath(f)
        th = math.radians(self.T["각도"][fh]); body = self.T["어깨dy"][fh] - b
        hdy = self.T["머리dy"][fh] + body
        c, s = math.cos(th), math.sin(th)
        # 머리 강체: src = pivot + R(−θ)(p − pivot − (0, hdy))
        qx, qy = self.rx, self.ry - hdy
        sx = c * qx + s * qy; sy = -s * qx + c * qy
        hx, hy = self.rx - sx, self.ry - sy
        bdy = body * self.ramp
        hw = self.P["hw"]
        bx_ = hw * hx; by_ = hw * hy + (1 - hw) * bdy
        for sw in self.sways:
            t0 = (f // sw["잡기"]) * sw["잡기"]; v = sw["sig"][min(t0, self.n - 1)]
            mag = sw["amp"] * sw["w"] * v
            ox, oy = spread(mag * sw["u"][0], mag * sw["u"][1], sw["m"], int(sw["amp"] * 1.5 + 3))
            x0, y0, x1, y1 = sw["box"]; g = int(sw["amp"] * 1.5 + 3); lim = np.zeros_like(hw, bool); lim[max(0, y0 - g):y1 + g, max(0, x0 - g):x1 + g] = True
            bx_ = bx_ + np.where(lim, ox, 0); by_ = by_ + np.where(lim, oy, 0)
        # 머리카락: 머리 강체 + 가닥 무리별 늦음(용수철 − 입력) + 바람
        hair = self.seg["hair"]
        if self.hair_on and self.P["groups"]:
            sxh = np.zeros_like(hw); syh = np.zeros_like(hw)
            for gname, g in self.P["groups"].items():
                G = self.gsig[gname]; w = g["w"]
                dth = math.radians(G["각"][fh] - self.T["각도"][fh])
                ddy = G["dy"][fh] - self.head_dy_in[fh]
                wv = G["바람"][fh] * self.hair_amp
                sxh += w * (-self.ry * dth + wv)
                syh += w * (self.rx * dth + ddy - 0.25 * abs(wv))
            m = np.hypot(sxh, syh); k = np.minimum(1.0, self.hair_cap / (m + 1e-6)); sxh *= k; syh *= k
            self.sec_max = max(getattr(self, 'sec_max', 0.0), float((m * k).max()))
            hf = nd.gaussian_filter(hair.astype(np.float32), 4) + 1e-6
            sxh = nd.gaussian_filter(sxh, 4) / hf * hair; syh = nd.gaussian_filter(syh, 4) / hf * hair   # 무리 경계 이음(찢김 없게)
            reach = int(self.hair_cap * 1.3 + 4)
            sxh, syh = spread(sxh, syh, hair, reach)
            hrx, hry = hx + sxh, hy + syh
        else: hrx, hry = hx, hy
        return (bx_, by_), (hrx, hry)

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
        (bx, by), (hx, hy) = self.fields(f)
        base = src.copy()
        if self.uy is not None: base[self.under] = src[self.uy[self.under], self.ux[self.under]]
        rgba_b = remap(np.dstack([base, self.a_base * 255]), bx, by)
        rgba_h = remap(np.dstack([src, self.a_hair * 255]), hx, hy)
        ab, ah = rgba_b[..., 3:] / 255.0, rgba_h[..., 3:] / 255.0
        out = self.plate * (1 - ab) + rgba_b[..., :3] * ab
        out = out * (1 - ah) + rgba_h[..., :3] * ah
        still = (np.abs(bx) < 1e-3) & (np.abs(by) < 1e-3) & (np.abs(hx) < 1e-3) & (np.abs(hy) < 1e-3)
        out[still] = src[still]
        mag = np.where(self.seg["hair"], np.hypot(hx, hy), np.where(self.seg["person"], np.hypot(bx, by), 0.0))
        return np.clip(out, 0, 255), tag, mag

    def run(self, save_frames=True, mp4=None, sheet=None):
        from scipy import ndimage as nd
        fr_dir = os.path.join(self.out, "칸")
        if save_frames:
            shutil.rmtree(fr_dir, ignore_errors=True); os.makedirs(fr_dir, exist_ok=True)
        cache, frames, mags, used = {}, [], {}, set()
        base = self.img.round().astype(np.int16)
        maxd = 0.0
        for f in range(self.n):
            ky = self.state(f)
            if ky not in cache:
                im, tag, mag = self.render(f); used.update(tag)
                cache[ky] = im.round().astype(np.uint8); mags[ky] = mag.astype(np.float32); maxd = max(maxd, float(mag.max()))
            frames.append(cache[ky])
            if save_frames: Image.fromarray(cache[ky]).save(os.path.join(fr_dir, f"{f:04d}.png"))
        allowed = nd.binary_dilation(self.seg["person"], iterations=int(maxd + 6))
        # 흰 테는 층 경계 둘레에서만 센다(얼굴 안 흰자·이·안경 반사가 머리와 함께 옮겨 간 것은 테가 아님)
        g = int(maxd + 4); per, hr = self.seg["person"], self.seg["hair"]
        band = (nd.binary_dilation(per, iterations=g) & ~nd.binary_erosion(per, iterations=3)) | (nd.binary_dilation(hr, iterations=g) & ~nd.binary_erosion(hr, iterations=3))
        band &= ~nd.binary_fill_holes(nd.binary_closing(self.seg["face"], iterations=6))
        out_change, fringe = 0.0, 0
        for u8 in cache.values():
            ch = np.abs(u8.astype(np.int16) - base).max(2) > 12
            out_change = max(out_change, float((ch & ~allowed).mean()))
            fringe = max(fringe, int(((u8.min(2) > 235) & ~(base.min(2) > 235) & ch & band).sum()))
        vis = visibility([mags[self.state(f)] for f in range(self.n)], frames, self.hold, self.W)
        blinks = sum(1 for i in range(self.n) if self.blink[i] == "눈감음" and (i == 0 or self.blink[i - 1] != "눈감음")) if "눈감음" in self.patches else 0
        mouth_sw = sum(1 for i in range(1, self.n) if self.mouth[i] != self.mouth[i - 1]) if any(m in self.patches for m in MOUTH_OF.values()) else 0
        vid = make_mp4(fr_dir, mp4) if (mp4 and save_frames) else None
        sh = contact_sheet(frames, self.seg, sheet, [mags[self.state(f)] for f in range(self.n)], self.hold) if sheet else None
        hm = [float(mags[self.state(f)][self.seg["hair"]].max()) if self.seg["hair"].any() else 0.0 for f in range(self.n)]
        J = dict(vis)
        J.update({"인물 밖 변화비율": round(out_change, 6), "인물 밖 변화": "통과" if out_change < 2e-4 else "걸림",
                  "흰테화소_최대": fringe, "흰테": "통과" if fringe < 40 else "걸림",
                  "깜빡임수": blinks, "깜빡임": ("통과" if blinks >= 1 else "판 없음 — 못 함") if any(self.blink) else "끔",
                  "입바뀜수": mouth_sw, "입순서": self.mouth_how, "머리카락최대px": round(max(hm), 1), "머리카락늦음최대px": round(getattr(self, 'sec_max', 0.0), 1), "전체최대px": round(maxd, 1),
                  "걸린초": round(time.time() - self.t0, 1)})
        rep = {"방식": self.mode, "칸수": self.n, "초당": FPS, "서로다른칸": len(cache), "잡기": self.hold, "세기": self.S.get("세기"),
               "상한": {"머리카락px": round(self.hair_cap, 1), **{k: v for k, v in self.S["상한"].items() if k != "머리카락px"}},
               "폭": {"머리카락px": round(self.hair_amp, 1), "숨px": self.breath[0], "옷자락·소품": [round(s["amp"], 1) for s in self.sways]},
               "연기": self.events, "메모": self.notes + self.S.get("깎음", []), "가닥무리": sorted(self.P["groups"]),
               "판정": J, "판": self.patch_info, "쓴판": sorted(used), "부위상자": self.boxes,
               "입순서": "".join("닫반벌"[m] for m in self.mouth[::MOUTH_HOLD]),
               "깜빡임칸": [i for i, e in enumerate(self.blink) if e], "영상": vid, "칸붙임": sh, "열쇠그림": self.key_png}
        os.makedirs(self.out, exist_ok=True)
        json.dump(rep, open(os.path.join(self.out, "판정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        self.frames = frames
        return rep


def visibility(mags, frames, hold, W):
    """사람 눈에 보이나 — 보통 크기(가로 720)로 줄였을 때의 화소로 잰다.
    평균이동: 움직이는 곳(720 기준 1화소 이상)의 평균 이동. 보이는칸비율: 잡기 칸이 바뀔 때 720 기준 1화소 넘게 바뀐 곳이 화면의 0.4% 이상인 비율.
    화면변화: 줄인 영상에서 앞 칸과 밝기 차 24 넘는 화소 비율의 평균. 걸림 기준: 보이는칸비율 < 0.35 또는 평균이동 < 2.5."""
    k = VIEW_W / W
    steps = list(range(0, len(mags), hold))
    moving = [m * k for m in mags]
    mean_mv = [float(m[m >= 1].mean()) if (m >= 1).any() else 0.0 for m in (moving[i] for i in steps)]
    vis_n = 0; chg = []
    small = [np.asarray(Image.fromarray(frames[i]).resize((VIEW_W, int(frames[i].shape[0] * k)), Image.BILINEAR)).astype(np.int16) for i in steps]
    for a in range(1, len(steps)):
        d = np.abs(moving[steps[a]] - moving[steps[a - 1]])
        if (d >= 1).mean() >= 0.004: vis_n += 1
        chg.append(float((np.abs(small[a] - small[a - 1]).max(2) > 24).mean()))
    ratio = vis_n / max(1, len(steps) - 1); mv = float(np.mean([x for x in mean_mv if x > 0])) if any(mean_mv) else 0.0
    return {"평균이동px_720": round(mv, 2), "최대이동px_720": round(float(max(m.max() for m in moving)), 1), "보이는칸비율": round(ratio, 2),
            "칸사이화면변화": round(float(np.mean(chg)) if chg else 0.0, 4),
            "보임": "통과" if (ratio >= 0.35 and mv >= 2.5) else "안 보임"}


def contact_sheet(frames, seg, dst, mags, hold=3):
    """칸 6장 붙임: 위 = 전체, 가운데 = 머리 확대, 아래 = 움직인 크기(진할수록 많이). 맨 왼쪽은 0칸(원본), 나머지는 많이 움직인 잡기 칸."""
    n = len(frames); holds = list(range(0, n, hold))
    score = {h: float(mags[h].max()) for h in holds}
    pick = [0] + sorted(sorted(holds[1:], key=lambda h: -score[h])[:5])
    while len(pick) < 6: pick.append(holds[-1])
    H, W = frames[0].shape[:2]
    ys, xs = np.nonzero(seg["hair"]) if seg["hair"].any() else (np.array([0, H - 1]), np.array([0, W - 1]))
    pad = 50; x0, x1, y0, y1 = max(0, xs.min() - pad), min(W, xs.max() + pad), max(0, ys.min() - pad), min(H, ys.max() + int(0.9 * (ys.max() - ys.min())))
    cw = 384; th = int(cw * H / W); zh = int(cw * (y1 - y0) / (x1 - x0)); lab = 30
    sheet = Image.new("RGB", (cw * 6, lab + th + zh * 2 + 8), (255, 255, 255)); d = ImageDraw.Draw(sheet); ft = _font(18)
    for k, f in enumerate(pick):
        im = Image.fromarray(frames[f])
        sheet.paste(im.resize((cw, th), Image.LANCZOS), (k * cw, lab))
        sheet.paste(im.crop((x0, y0, x1, y1)).resize((cw, zh), Image.LANCZOS), (k * cw, lab + th + 4))
        m = np.clip(mags[f] / 20.0, 0, 1)
        g = (frames[f].astype(np.float32).mean(2, keepdims=True) * 0.3 + 170).repeat(3, 2)
        g = g * (1 - m[..., None]) + np.array([200, 30, 30], np.float32) * m[..., None]
        sheet.paste(Image.fromarray(g.astype(np.uint8)).crop((x0, y0, x1, y1)).resize((cw, zh), Image.LANCZOS), (k * cw, lab + th + zh + 8))
        d.text((k * cw + 8, 4), f"{f}칸 ({f / FPS:.2f}초)" + (" 원본" if f == 0 else f" 최대 {mags[f].max():.0f}화소"), fill=(28, 31, 27), font=ft)
        d.line([(k * cw, 0), (k * cw, sheet.height)], fill=(220, 223, 216))
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    sheet.save(dst, quality=90); return dst


def run_cut(c, od, n, table_default=None, plates_dir=None, mp4_name=None, save=True):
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
    rep = cut.run(save_frames=save, mp4=os.path.join(od, (mp4_name or gid) + ".mp4"), sheet=os.path.join(od, gid + "_칸붙임.jpg"))
    rep["_frames"] = cut.frames
    return rep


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
                rep = run_cut(c, os.path.join(root, "움직임", gid), n, order.get("기본"), done); rep.pop("_frames", None)
                log(f"  {gid}: {rep['방식']} · {json.dumps(rep['판정'], ensure_ascii=False)}")
                rows.append(dict(id=gid, **rep))
            except Exception as e:
                import traceback; log(f"  {gid}: 실패 {e}"); traceback.print_exc(); rows.append({"id": gid, "실패": str(e)[:300]})
        json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "컷": rows}, open(os.path.join(root, "움직임_요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def _cfg_for(key, chk, line, who, cfg_path):
    c = json.load(open(cfg_path, encoding="utf-8")) if cfg_path else {}
    c.update({"id": c.get("id") or os.path.splitext(os.path.basename(key))[0], "열쇠그림": key, "배치검수": chk or c.get("배치검수"),
              "인물": who or c.get("인물"), "대사": line or c.get("대사", "")})
    return c


def main_one(key, out, chk=None, line="", who=None, cfg_path=None):
    """이 작업 공간 시험: 열쇠 그림 한 장. cfg_path 는 컷 항목 json(연기·층·부위상자 등)."""
    c = _cfg_for(key, chk, line, who, cfg_path)
    rep = run_cut(c, out, int(c.get("칸수") or N_FRAMES), mp4_name=c["id"] + "_움직임"); rep.pop("_frames", None)
    print(json.dumps(rep["판정"], ensure_ascii=False, indent=1))
    return rep


def main_compare(key, out, chk=None, cfg_path=None):
    """약·중·강 세 판을 각각 mp4 로, 그리고 가로로 나란히 붙인 비교 mp4(아래 한글 딱지)."""
    c0 = _cfg_for(key, chk, "", None, cfg_path); gid = c0["id"]; reps = {}; frs = {}
    for lv in ("약", "중", "강"):
        c = dict(c0, 세기=lv)
        rep = run_cut(c, os.path.join(out, lv), int(c.get("칸수") or N_FRAMES), mp4_name=f"{gid}_{lv}")
        frs[lv] = rep.pop("_frames"); reps[lv] = rep
        if rep.get("영상"): shutil.copyfile(rep["영상"], os.path.join(out, f"{gid}_{lv}.mp4"))
    cw = 480; H, W = frs["중"][0].shape[:2]; ch = int(cw * H / W); lab = 44; ft = _font(24)
    sd = os.path.join(out, "나란히"); shutil.rmtree(sd, ignore_errors=True); os.makedirs(sd)
    for f in range(len(frs["중"])):
        can = Image.new("RGB", (cw * 3, ch + lab), (255, 255, 255)); d = ImageDraw.Draw(can)
        for i, lv in enumerate(("약", "중", "강")):
            can.paste(Image.fromarray(frs[lv][f]).resize((cw, ch), Image.LANCZOS), (i * cw, 0))
            J = reps[lv]["판정"]
            d.text((i * cw + 12, ch + 8), f"{lv} ({LEVEL[lv]}배) · 머리카락 {reps[lv]['폭']['머리카락px']:.0f} · 숨 {reps[lv]['폭']['숨px']:.0f}화소 · {J['보임']}",
                   fill=(28, 31, 27), font=ft)
        can.save(os.path.join(sd, f"{f:04d}.png"))
    vid = make_mp4(sd, os.path.join(out, f"{gid}_세기비교.mp4"))
    summ = {lv: {"폭": reps[lv]["폭"], "판정": reps[lv]["판정"], "연기": reps[lv]["연기"]} for lv in reps}
    json.dump(summ, open(os.path.join(out, f"{gid}_세기비교_판정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({lv: summ[lv]["판정"] for lv in summ}, ensure_ascii=False, indent=1))
    return vid, summ


# ── 자체 검사(그림 프로그램·실제 그림·저장소 파일 없이 — 대표 컴퓨터에서도 그대로 돎) ─────────────
def self_test():
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    H, W = 240, 320
    im = np.full((H, W, 3), (248, 217, 96), np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    face = ((xx - 160) ** 2 / 55 ** 2 + (yy - 130) ** 2 / 65 ** 2) <= 1; im[face] = (253, 205, 157)
    im[((xx - 160) ** 2 / 22 ** 2 + (yy - 205) ** 2 / 30 ** 2) <= 1] = (253, 205, 157)   # 목
    hair = (((xx - 160) ** 2 / 70 ** 2 + (yy - 95) ** 2 / 55 ** 2) <= 1) & (yy < 105); im[hair] = (42, 47, 40)
    im[(xx > 90) & (xx < 112) & (yy > 95) & (yy < 150)] = (42, 47, 40)                    # 옆머리 왼
    tip = (xx > 212) & (xx < 262) & (abs(yy - 70 - (xx - 225) * 0.2) < 3); im[tip] = (42, 47, 40)
    im[200:, 70:250] = (190, 197, 123); im[205:235, 150:154] = (120, 130, 80)
    d = tempfile.mkdtemp(); key = os.path.join(d, "k.png"); Image.fromarray(im.astype(np.uint8)).save(key)
    pl = im.copy(); pl[120:126, 130:190] = (30, 30, 30); Image.fromarray(pl.astype(np.uint8)).save(os.path.join(d, "k_눈감음.png"))
    pm = im.copy(); pm[160:172, 140:180] = (120, 40, 40); Image.fromarray(pm.astype(np.uint8)).save(os.path.join(d, "k_입벌림.png"))
    c = {"id": "k", "열쇠그림": key, "대사": "괜찮아, 되지!", "부위상자": {"눈": [110, 105, 210, 145], "입": [120, 150, 200, 185]}, "실내": False,
         "연기": [{"동작": "바람", "초": 0.3}, {"동작": "갸웃", "초": 1.0}, {"동작": "들썩", "초": 0.2}],
         "층": {"숨": {"px": 30}, "눈": {"깜빡칸": [12]}, "옷자락": [{"상자": [140, 203, 165, 240], "고정쪽": "위", "세기px": 90}]}}
    S = cut_settings(c)
    must(S["층"]["숨"]["px"] == 6 and S["층"]["옷자락"][0]["세기px"] == 20.0 and len(S["깎음"]) == 2, f"상한 깎음 {S['깎음']}")
    cut = Cut(key, os.path.join(d, "o"), c, S, {"눈감음": os.path.join(d, "k_눈감음.png"), "입벌림": os.path.join(d, "k_입벌림.png")}, n=48)
    must(cut.seg["hair"][73, 240] and not cut.seg["hair"][130, 160], "머리카락: 삐친 가닥은 머리카락, 얼굴 가운데는 아님")
    must({"삐침", "옆머리왼"} <= set(cut.P["groups"]), f"가닥 무리 나눔 {sorted(cut.P['groups'])}")
    rep = cut.run(save_frames=True, mp4=None, sheet=os.path.join(d, "o", "붙임.jpg"))
    J = rep["판정"]
    must(J["인물 밖 변화"] == "통과" and J["흰테"] == "통과", f"인물 밖 안 변함 {J['인물 밖 변화비율']} · 흰 테 {J['흰테화소_최대']}")
    must(J["깜빡임수"] == 1 and "눈감음" in rep["쓴판"] and "입벌림" in rep["쓴판"], "눈·입 판 끼움")
    must(J["보임"] == "통과" and 0 < J["머리카락늦음최대px"] <= cut.hair_cap + 0.5, f"보임 {J['보임']} · 720기준 평균 {J['평균이동px_720']} · 보이는칸 {J['보이는칸비율']} · 머리카락 늦음 최대 {J['머리카락늦음최대px']} ≤ 상한 {cut.hair_cap:.1f}")
    f0 = np.asarray(Image.open(os.path.join(d, "o", "칸", "0000.png"))).astype(int)
    must(np.abs(f0 - im.round().astype(int)).max() <= 1, "0칸 = 열쇠 그림 그대로")
    c2 = dict(c, 연기=[], 층={"숨": False, "머리카락": False, "눈": False, "입": False})
    r2 = Cut(key, os.path.join(d, "o2"), c2, cut_settings(c2), None, n=24).run(save_frames=False)
    must(r2["판정"]["보임"] == "안 보임", "움직임을 다 끄면 「안 보임」으로 걸림")
    must("실내 컷이라 바람을 뺌" in Cut(key, os.path.join(d, "o3"), dict(c, 실내=True), None, None, n=6).notes, "실내 컷엔 이유 없는 바람을 넣지 않음")
    sq, how = mouth_from_text("괜찮아, 인테리어 하면 되지!", 0.9, 96)
    must(how == "대사길이" and sq[0] == 0 and max(sq) == 2 and sq[-1] == 0, "입 순서: 0.9초 정적 → 대사 → 끝 닫음")
    must(len(speech_bobs(sq)) >= 1 and abs(speech_bobs(sq)[0]["초"] - 0.875) < 0.2, "말 시작에 까딱")
    must(cut_settings({"대사종류": "속말"})["층"]["입"] is False, "속말 컷은 입 끔")
    rs = run_cut({"id": "m", "열쇠그림": key, "멈춤": True}, os.path.join(d, "m"), 96)
    must(rs["방식"] == "멈춤" and os.listdir(os.path.join(d, "m", "칸")) == ["0000.png"], "멈춤 컷: 정지 그림 한 장")
    json.dump({"기준": os.path.join(d, "다른.png")}, open(os.path.join(d, "k_눈감음.json"), "w"))
    must(plate_mismatch(os.path.join(d, "k_눈감음.png"), key) is not None, "다른 열쇠 그림에서 나온 판은 안 씀")
    # 판 일감: 경로 사이 글자(/·\)가 섞여도 같은 것으로 봄(대표 컴퓨터 실패 원인)
    o, js, sk = plate_jobs({"컷": [{"id": "k05a", "인물": "sin", "열쇠그림후보": ["결과/b4/k05a.png", "결과/a/완성/k05a.png"]},
                                 {"id": "k05f", "대사종류": "속말", "열쇠그림": "결과/a/완성/k05f.png"}, {"id": "x", "멈춤": True, "열쇠그림": "y"}]},
                           "움직임1", art=d, exists=lambda p: "b4" not in p)
    want = os.path.normpath(os.path.join(d, "결과", "a", "완성", "k05a.png"))
    must(len(js) == 7 and js[0]["ref"] == want and js[0]["기록"]["방식"] == "변형" and all("Only change the" in j["prompt"] for j in js),
         "판 일감: 대사 컷 5장 + 속말 컷 눈 2장, 후보 중 있는 열쇠 그림, 멈춤 컷 없음")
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
        elif cmd == "세기비교": main_compare(a[1], a[2], a[3] if len(a) > 3 and a[3] != "-" else None, a[4] if len(a) > 4 else None)
        else: print("모르는 명령:", cmd); sys.exit(2)
    except RuntimeError as e:
        log("  멈춤:", e); sys.exit(1)
    log(f"  끝 {time.time() - t:.0f}초")
