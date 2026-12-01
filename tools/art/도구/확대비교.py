# -*- coding: utf-8 -*-
r"""확대 모델 비교 — 조정 컷 가운데 폭이 좁아 확대가 필요한 4컷(k08a k09g k06f k11c)을 같은 조건으로 키워 견준다.
(2026-12-01 기술 감독. 후보는 대표 확정 4종 + 대조군 바이큐빅)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "확대비교", "인자": ["자체검사"]}   ← 임시 폴더의 가짜 그림·가짜 모델로 전 과정 시험(대표 컴퓨터 폴더는 건드리지 않음)
  {"작업": "실행", "파일": "확대비교", "인자": ["받기"]}       ← 모델 4종(5파일)을 받고 허가 문구를 출처 쪽에서 다시 읽어 맞는지 확인
  {"작업": "실행", "파일": "확대비교", "인자": ["첫장"]}       ← 첫 컷(k08a)만 모든 모델로 돌려 기계 검사(작업방식 표준 2절 「첫 장 먼저」)
  {"작업": "실행", "파일": "확대비교", "인자": ["돌기"]}       ← 첫장 통과 표시가 있을 때만 4컷 전부 → 비교표 그림·점수표·기록

읽는 것
  검수표 D:\art_train\점검\검수_s01L_컷별.json 의 「조정」 글(가로·세로 범위) → 조정적용.py 의 parse_crop·fit_box 로 4:3 상자를 똑같이 잡는다.
  원본   D:\art_train\결과\<판 출처 폴더>\완성\<컷>.png (조정적용.find_src — 판 출처 뜻 끝의 「(첫 판)」 같은 풀이는 뗌)
  모델   D:\art_train\모델\확대\ (받기 단계가 받음. 출처.txt·허가확인.json 에 출처·허가·해시)
내놓는 것  D:\art_train\결과\확대모델비교\
  <컷>\<컷>_<판이름>.png   1440×1080 결과(판마다)
  확대비교표.png           컷×모델 세부 확대(1:1 화소) + 점수표 + 출처 표시 한 장(글꼴 맑은 고딕)
  확대비교_점수표.json     컷별·판별 수치, 평균, 판정, 종합 순위, 제외 모델과 까닭
  확대비교_기록.md         방법·수치 표·추천·허가·출처 표시 문구
  첫장_통과.json           첫장 검사 결과(돌기가 이 파일을 보고 걸린 판을 뺌)
  기록 D:\art_train\기록\확대비교.txt · 잠금 D:\art_train\기록\확대비교.lock

만드는 법(모든 판 같은 조건)
  1. 원본(1152×864)에서 4:3 상자를 자른다(예: k08a 폭 0.56 → 약 645×484).
  2. 판마다: 바이큐빅은 자른 그림을 바로 1440×1080 으로. 모델은 자기 배율(2배 또는 4배)로 키운 뒤 고운 늘림(란초스)으로 1440×1080.
     4배 모델만 있는 것(리얼에스간 애니·이스케일)은 「4배 후 축소」, 오므니에스알은 2배 판과 4배 판을 둘 다 돌려 한 줄로 견준다.
  3. 그래픽 카드(메모리가 가장 큰 카드 = 3060)에서 512 조각으로 나눠 돌림. 장당 초는 모델 불러오기·첫 데우기를 뺀 키우기+맞추기 시간.
재는 것(모두 파이썬 계산, 모델에게 묻지 않음)
  선 두께 비   검은 선(닫힘 연산으로 뽑은 가는 어두운 줄)의 평균 두께를, 원본을 최근접으로 같은 크기로 키운 그림(두께가 정확히 배율만큼)과 견준 값. 1에 가까울수록 좋음. 0.80~1.30 밖이면 걸림.
  평균색 차    결과를 원본 자른 크기로 줄여 원본과 견준 CIE Lab 평균색의 차(ΔE). 2.3 넘으면 「색 바뀜」. 색 흔들림 = 화소별 ΔE 평균.
  얼굴 구조    얼굴 찾기(face_yolov8m, 허가대장 4번)로 바이큐빅 결과에서 얼굴 상자를 잡고, 같은 자리를 원본 크기로 줄여 원본과 구조 닮음(SSIM). 얼굴 없으면 「얼굴 없음」.
  선명 배수    라플라스 분산(세부 양)을 바이큐빅=1 로 놓은 배수(얼굴이 있으면 얼굴 자리, 없으면 전체).
  뭉개짐 의심  얼굴 구조가 바이큐빅보다 0.05 넘게 낮거나, 얼굴 선명 배수가 1 미만.
  종합         「통과」 판끼리 순위 가중합(선 0.30 · 색 0.20 · 구조 0.25 · 선명 0.15 · 속도 0.10). 바이큐빅은 대조군이라 순위에서 뺌.
허가: 아래 MODELS 의 「판정」이 「가능」인 모델만 돈다. 받기 단계가 출처 쪽 글을 다시 읽어 허가 문구가 그대로인지 보고, 달라졌거나 못 읽으면 「확인 필요」로 내려 쓰지 않는다.
"""
import hashlib, json, os, re, sys, time, traceback, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import 조정적용 as J   # 같은 폴더 — 자르기 값 읽기·4:3 맞추기·원본 찾기·잠금·기록을 그대로 씀(조정본과 같은 상자)

ART = os.environ.get("JJ_ART", r"D:\art_train")
EP = "s01L"
CUTS = ["k08a", "k09g", "k06f", "k11c"]
OUT_W, OUT_H = 1440, 1080
TILE, PAD, MULT = 512, 16, 16
FACE_PT = os.environ.get("JJ_FACE_PT", r"C:\comfy\ComfyUI_windows_portable\ComfyUI\models\ultralytics\bbox\face_yolov8m.pt")
CC_WARN, LINE_LO, LINE_HI, FACE_DROP = 2.3, 0.80, 1.30, 0.05   # 선 두께 비 띠: 보간만 해도 반 깊이 폭이 1.1~1.2 로 늘어 띠를 이만큼 둠(자체 검사 가짜 그림 기준)
WEIGHT = {"선": 0.30, "색": 0.20, "구조": 0.25, "선명": 0.15, "속도": 0.10}
UA = {"User-Agent": "art-lane/1"}

# ── 모델 대장(허가대장 49·51·52·53번과 같은 내용. 확인일 2026-12-01) ─────────────────────────────
MODELS = {
    "리얼에스간애니": {
        "파일": "RealESRGAN_x4plus_anime_6B.pth", "배": 4, "최소": 10_000_000, "대장": 49, "판정": "가능",
        "주소": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
        "허가": "BSD 3조항(BSD-3-Clause)", "저자": "Xintao Wang 외(xinntao/Real-ESRGAN)",
        "확인": ("https://raw.githubusercontent.com/xinntao/Real-ESRGAN/master/LICENSE", ["BSD 3-Clause License", "Xintao Wang"]),
        "표시": "Real-ESRGAN (RealESRGAN_x4plus_anime_6B) — Copyright (c) 2021, Xintao Wang — BSD 3-Clause License",
        "설명": "애니 그림용 4배(ESRGAN 6블록)"},
    "오므니2": {
        "파일": "OmniSR_X2_DIV2K.safetensors", "배": 2, "최소": 1_000_000, "대장": 51, "판정": "가능",
        "주소": "https://huggingface.co/Acly/Omni-SR/resolve/main/OmniSR_X2_DIV2K.safetensors",
        "허가": "아파치 2.0(Apache-2.0)", "저자": "Hang Wang, Xuanhong Chen, Bingbing Ni, Yutian Liu, Jinfan Liu(Francis0625/Omni-SR) · 재포장 Acly",
        "확인": ("https://huggingface.co/Acly/Omni-SR/raw/main/README.md", ["apache-2.0", "Omni"]),
        "표시": "Omni-SR (OmniSR_X2_DIV2K) — Hang Wang et al. — Apache License 2.0 — fp16 safetensors mirror by Acly",
        "설명": "사진 자료(DIV2K)로 배운 가벼운 2배"},
    "오므니4": {
        "파일": "OmniSR_X4_DIV2K.safetensors", "배": 4, "최소": 1_000_000, "대장": 51, "판정": "가능",
        "주소": "https://huggingface.co/Acly/Omni-SR/resolve/main/OmniSR_X4_DIV2K.safetensors",
        "허가": "아파치 2.0(Apache-2.0)", "저자": "위와 같음",
        "확인": ("https://huggingface.co/Acly/Omni-SR/raw/main/README.md", ["apache-2.0", "Omni"]),
        "표시": "Omni-SR (OmniSR_X4_DIV2K) — Hang Wang et al. — Apache License 2.0 — fp16 safetensors mirror by Acly",
        "설명": "같은 계열 4배(4배 후 축소 비교용)"},
    "이스케일": {
        "파일": "4x_escale_100000_G.safetensors", "배": 4, "최소": 30_000_000, "대장": 52, "판정": "가능",
        "주소": "https://huggingface.co/halffried/gyre_upscalers/resolve/main/esrgan_escale_x4/4x_escale_100000_G.safetensors",
        "허가": "WTFPL", "저자": "katoumegumi_ (오픈모델디비 4x-escale) · 재포장 halffried",
        "확인": ("https://huggingface.co/halffried/gyre_upscalers/raw/main/README.md", ["escale", "WTFPL"]),
        "표시": "4x escale — katoumegumi_ — WTFPL (via OpenModelDB / halffried gyre_upscalers)",
        "설명": "애니·비주얼 노벨 그림용 4배(ESRGAN 23블록)"},
    "파므AI그림": {
        "파일": "2xLexicaRRDBNet.safetensors", "배": 2, "최소": 15_000_000, "대장": 53, "판정": "가능",
        "주소": "https://huggingface.co/Phips/2xLexicaRRDBNet/resolve/main/2xLexicaRRDBNet.safetensors",
        "허가": "CC BY 4.0(출처 표시 조건)", "저자": "Philip Hofmann(파므, Phhofm·Helaman)",
        "확인": ("https://huggingface.co/Phips/2xLexicaRRDBNet/raw/main/README.md", ["cc-by-4.0", "AI generated"]),
        "표시": "2xLexicaRRDBNet by Philip Hofmann (Phhofm), https://huggingface.co/Phips/2xLexicaRRDBNet , licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). No changes were made to the model.",
        "설명": "인공지능 생성 그림을 더 키우는 용도로 배운 2배(파므 계열, ESRGAN)"},
}
# 판(돌리는 줄): 이름 → (모델 키 또는 None=바이큐빅, 보이는 이름)
VARIANTS = [
    ("바이큐빅", None, "바이큐빅(대조군)"),
    ("리얼에스간애니_4배", "리얼에스간애니", "리얼에스간 애니 4배→축소"),
    ("오므니_2배", "오므니2", "오므니에스알 2배"),
    ("오므니_4배", "오므니4", "오므니에스알 4배→축소"),
    ("이스케일_4배", "이스케일", "이스케일 4배→축소"),
    ("파므AI그림_2배", "파므AI그림", "파므 인공지능그림 2배"),
]


def out_dir(art): return os.path.join(art, "결과", "확대모델비교")
def model_dir(art): return os.path.join(art, "모델", "확대")


# ── 받기 + 허가 다시 확인 ──────────────────────────────────────────────
def _get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r: return r.read()


def license_ok(text, needles):
    t = (text or "").lower()
    miss = [n for n in needles if n.lower() not in t]
    return not miss, miss


def fetch_models(art=ART, log=print, getter=_get):
    md = model_dir(art); os.makedirs(md, exist_ok=True)
    chk_path = os.path.join(md, "허가확인.json")
    try: chk = json.load(open(chk_path, encoding="utf-8"))
    except Exception: chk = {}
    bad = 0; pages = {}
    for key, m in MODELS.items():
        rec = {"때": J._now(), "대장": m["대장"], "허가": m["허가"], "주소": m["주소"], "판정": m["판정"]}
        url, needles = m["확인"]
        try:
            if url not in pages: pages[url] = getter(url).decode("utf-8", "replace")
            ok, miss = license_ok(pages[url], needles)
            rec["허가문구_다시확인"] = "맞음" if ok else ("다름 — 없는 문구: " + ", ".join(miss))
            if not ok: rec["판정"] = "확인 필요"
        except Exception as e:
            rec["허가문구_다시확인"] = f"못 읽음({type(e).__name__}) — 대장 판정(2026-12-01 확인)을 그대로 둠"
        dst = os.path.join(md, m["파일"])
        if rec["판정"] != "가능":
            log(f"{key}: 허가 「{rec['판정']}」 — 받지 않음 · {rec['허가문구_다시확인']}"); chk[key] = rec; continue
        if not (os.path.exists(dst) and os.path.getsize(dst) >= m["최소"]):
            tmp = dst + ".받는중"
            try:
                with urllib.request.urlopen(urllib.request.Request(m["주소"], headers=UA), timeout=300) as r, open(tmp, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b: break
                        f.write(b)
                if os.path.getsize(tmp) < m["최소"]: raise RuntimeError(f"크기 {os.path.getsize(tmp)} 가 너무 작음")
                os.replace(tmp, dst)
                with open(os.path.join(md, "출처.txt"), "a", encoding="utf-8") as f:
                    f.write(f"{time.strftime('%Y-%m-%d')} {m['파일']} ← {m['주소']}\n  {m['허가']} · {m['저자']}\n  출처 표시: {m['표시']}\n")
                log(f"{key}: 받음 {m['파일']} {os.path.getsize(dst):,}")
            except Exception as e:
                bad += 1; rec["받기"] = f"실패 {type(e).__name__} {str(e)[:120]}"; log(f"{key}: 받기 실패 {rec['받기']}")
                try: os.remove(tmp)
                except Exception: pass
        if os.path.exists(dst):
            rec.update(파일=dst, 크기=os.path.getsize(dst), sha256=_sha256(dst))
        chk[key] = rec
        log(f"{key}: 허가 {m['허가']} · 다시 확인 {rec['허가문구_다시확인']}")
    json.dump(chk, open(chk_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return bad


def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def usable(art):
    """돌릴 수 있는 모델 → {키: 경로}, 못 쓰는 모델 → {키: 까닭}."""
    md = model_dir(art)
    try: chk = json.load(open(os.path.join(md, "허가확인.json"), encoding="utf-8"))
    except Exception: chk = {}
    ok, no = {}, {}
    for k, m in MODELS.items():
        verdict = (chk.get(k) or {}).get("판정", m["판정"])
        p = os.path.join(md, m["파일"])
        if verdict != "가능": no[k] = f"허가 「{verdict}」 — " + str((chk.get(k) or {}).get("허가문구_다시확인", "")); continue
        if not os.path.exists(p) or os.path.getsize(p) < m["최소"]: no[k] = "모델 파일 없음: " + p + " (받기 먼저)"; continue
        ok[k] = p
    return ok, no


# ── 모델 돌리기(그래픽 카드) ──────────────────────────────────────────
class Runner:
    def __init__(self, log):
        self.log, self.dev, self.cache = log, None, {}

    def device(self):
        if self.dev is not None: return self.dev
        import torch
        dev = torch.device("cpu")
        if torch.cuda.is_available():
            best = max(range(torch.cuda.device_count()), key=lambda i: torch.cuda.get_device_properties(i).total_memory)
            try:
                d = torch.device(f"cuda:{best}"); (torch.ones(8, device=d) * 2).sum().item(); dev = d
                self.log("그래픽 카드:", torch.cuda.get_device_name(best))
            except Exception as e: self.log("그래픽 카드 계산 안 됨 → 처리 장치", str(e)[:120])
        self.dev = dev; return dev

    def load(self, key, path):
        if key in self.cache: return self.cache[key]
        import spandrel, torch
        t0 = time.time()
        desc = spandrel.ModelLoader().load_from_file(path)
        if int(desc.scale) != MODELS[key]["배"]: raise RuntimeError(f"배율이 {desc.scale} — 대장 값 {MODELS[key]['배']} 과 다름")
        m = desc.model.eval().float().to(self.device())
        with torch.inference_mode(): m(torch.zeros(1, 3, 64, 64, device=self.dev))   # 데우기(시간에서 뺌)
        self._sync()
        self.cache[key] = (m, int(desc.scale), getattr(desc, "architecture", None))
        self.log(f"{key}: 불러옴 {time.time() - t0:.1f}초 · 구조 {getattr(self.cache[key][2], 'name', '?')} · 배 {desc.scale}")
        return self.cache[key]

    def _sync(self):
        try:
            import torch
            if self.dev is not None and self.dev.type == "cuda": torch.cuda.synchronize(self.dev)
        except Exception: pass

    def up(self, key, path, a):
        """a(H,W,3 uint8) → 모델 배율로 키운 uint8. 조각 경계는 PAD 만큼 겹쳐 잘라 붙임, 조각은 MULT 배수로 비춤 덧대기."""
        import numpy as np, torch
        m, k, _ = self.load(key, path)
        H, W = a.shape[:2]; out = np.zeros((H * k, W * k, 3), np.float32)
        x = torch.from_numpy(np.ascontiguousarray(a.transpose(2, 0, 1))).float().div(255)[None]
        for y0 in range(0, H, TILE):
            for x0 in range(0, W, TILE):
                ya, xa, yb, xb = max(0, y0 - PAD), max(0, x0 - PAD), min(H, y0 + TILE + PAD), min(W, x0 + TILE + PAD)
                t = x[:, :, ya:yb, xa:xb]; ph, pw = (-t.shape[2]) % MULT, (-t.shape[3]) % MULT
                if ph or pw: t = torch.nn.functional.pad(t, (0, pw, 0, ph), mode="reflect" if min(t.shape[2:]) > max(ph, pw) else "replicate")
                with torch.inference_mode(): r = m(t.to(self.dev)).clamp(0, 1).float().cpu()[0].numpy().transpose(1, 2, 0)
                ty, tx = (y0 - ya) * k, (x0 - xa) * k; hh, ww = min(TILE, H - y0) * k, min(TILE, W - x0) * k
                out[y0 * k:y0 * k + hh, x0 * k:x0 * k + ww] = r[ty:ty + hh, tx:tx + ww]
        self._sync()
        return (out * 255).round().astype(np.uint8)


def make_variant(name, crop, runner, paths):
    """자른 그림(PIL) → (1440×1080 PIL, 걸린 초, 방식 글)."""
    from PIL import Image
    import numpy as np
    key = dict((v[0], v[1]) for v in VARIANTS)[name]
    t0 = time.time()
    if key is None:
        out = crop.resize((OUT_W, OUT_H), Image.BICUBIC); how = "바이큐빅으로 바로 1440×1080"
    else:
        big = Image.fromarray(runner.up(key, paths[key], np.asarray(crop.convert("RGB"))))
        how = f"{MODELS[key]['배']}배 {big.size[0]}×{big.size[1]} → 란초스 1440×1080"
        out = big.resize((OUT_W, OUT_H), Image.LANCZOS)
    return out, time.time() - t0, how


# ── 재기(넘파이만) ────────────────────────────────────────────────────
def _np(im, mode="RGB"):
    import numpy as np
    return np.asarray(im.convert(mode), dtype=np.float32)


def to_lab(rgb):
    import numpy as np
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]], np.float32)
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _filt(g, k, fn):
    import numpy as np
    from numpy.lib.stride_tricks import sliding_window_view as sw
    p = np.pad(g, k // 2, mode="edge")
    h = fn(sw(p, k, axis=1), axis=-1)          # 가로로 거름 (H+k-1, W)
    return fn(sw(h, k, axis=0), axis=-1)       # 세로로 거름 (H, W)


def blackhat(gray, k):
    """가는 어두운 줄의 깊이: 닫힘(최대→최소) − 원래. 선이 진할수록 큼."""
    import numpy as np
    return _filt(_filt(gray, k, np.max), k, np.min) - gray


def half_depth(bh_ref):
    """반 깊이 문턱(흐린 선의 두께를 반 높이 폭으로 재는 표준 방식): 기준 그림의 진한 선 깊이(90번째 백분위)의 절반."""
    import numpy as np
    v = bh_ref[bh_ref > 20]
    return max(15.0, 0.5 * float(np.percentile(v, 90))) if v.size > 50 else 30.0


def line_mask(gray, k, thr=30.0):
    return blackhat(gray, k) > thr


def line_width(mask):
    """평균 선 두께 ≈ 넓이 ÷ (가장자리 화소 ÷ 2)."""
    import numpy as np
    a = int(mask.sum())
    if a < 50: return None
    inner = mask.copy()
    inner[1:, :] &= mask[:-1, :]; inner[:-1, :] &= mask[1:, :]; inner[:, 1:] &= mask[:, :-1]; inner[:, :-1] &= mask[:, 1:]
    edge = a - int(inner.sum())
    return a / max(1.0, edge / 2.0)


def _box(x, r):
    import numpy as np
    p = np.pad(x, ((r + 1, r), (r + 1, r)), mode="edge").cumsum(0).cumsum(1)
    n = 2 * r + 1
    return (p[n:, n:] - p[:-n, n:] - p[n:, :-n] + p[:-n, :-n]) / (n * n)


def ssim(a, b, r=3):
    import numpy as np
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = _box(a, r), _box(b, r)
    va, vb, cab = _box(a * a, r) - ma * ma, _box(b * b, r) - mb * mb, _box(a * b, r) - ma * mb
    s = ((2 * ma * mb + C1) * (2 * cab + C2)) / ((ma * ma + mb * mb + C1) * (va + vb + C2))
    return float(np.clip(s, -1, 1).mean())


def lap_var(g):
    import numpy as np
    l = 4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return float(l.var())


def find_faces(im, log=None):
    """바이큐빅 결과에서 얼굴 상자들. 모델·꾸러미가 없으면 ([], 까닭)."""
    if not os.path.exists(FACE_PT): return [], "얼굴 모델 없음: " + FACE_PT
    try:
        from ultralytics import YOLO
        r = YOLO(FACE_PT).predict(im, conf=0.35, verbose=False, device="cpu")[0]
        return [[float(v) for v in b.xyxy[0].tolist()] for b in r.boxes], None
    except Exception as e:
        return [], f"얼굴 찾기 못 함({type(e).__name__})"


def measure(crop, out, face, ref_lap):
    """crop: 원본 자른 그림(PIL), out: 1440×1080 결과, face: 결과 좌표 얼굴 상자 또는 None, ref_lap: 바이큐빅 세부 양 {전체, 얼굴}."""
    from PIL import Image
    import numpy as np
    cw, ch = crop.size; s = OUT_W / cw
    small = out.resize((cw, ch), Image.BOX)
    la, lb = to_lab(_np(crop)), to_lab(_np(small))
    mean_de = float(np.linalg.norm(la.reshape(-1, 3).mean(0) - lb.reshape(-1, 3).mean(0)))
    pix_de = float(np.linalg.norm(la - lb, axis=-1).mean())
    g_out = _np(out, "L"); g_ref = _np(crop.resize((OUT_W, OUT_H), Image.NEAREST), "L")
    k = 2 * int(round(3 * s)) + 1
    bh_ref = blackhat(g_ref, k); thr = half_depth(bh_ref)
    w_out, w_ref = line_width(blackhat(g_out, k) > thr), line_width(bh_ref > thr)
    r = {"평균색차": round(mean_de, 3), "색흔들림": round(pix_de, 3),
         "선두께": round(w_out, 2) if w_out else None, "선두께_기준": round(w_ref, 2) if w_ref else None,
         "선두께비": round(w_out / w_ref, 3) if (w_out and w_ref) else None,
         "전체구조": round(ssim(_np(crop, "L"), _np(small, "L")), 4)}
    lv = lap_var(g_out); r["세부양"] = round(lv, 2); r["선명배수"] = round(lv / max(1e-6, ref_lap.get("전체", lv)), 3)
    if face:
        x0, y0, x1, y1 = face
        fx = (int(x0 / s), int(y0 / s), max(int(x0 / s) + 8, int(x1 / s)), max(int(y0 / s) + 8, int(y1 / s)))
        src_f = crop.crop(fx); out_f = out.crop((int(x0), int(y0), int(x1), int(y1)))
        r["얼굴구조"] = round(ssim(_np(src_f, "L"), _np(out_f.resize(src_f.size, Image.BOX), "L"), r=2), 4)
        flv = lap_var(_np(out_f, "L")); r["얼굴세부양"] = round(flv, 2)
        r["얼굴선명배수"] = round(flv / max(1e-6, ref_lap.get("얼굴", flv)), 3)
    return r


def judge(r, base):
    why = []
    if r.get("평균색차") is not None and r["평균색차"] > CC_WARN: why.append(f"색 바뀜(색차 {r['평균색차']})")
    lr = r.get("선두께비")
    if lr is not None and not (LINE_LO <= lr <= LINE_HI): why.append(f"선 {'굵어짐' if lr > 1 else '가늘어짐'}({lr})")
    if r.get("얼굴구조") is not None and base and base.get("얼굴구조") is not None:
        if r["얼굴구조"] < base["얼굴구조"] - FACE_DROP or r.get("얼굴선명배수", 1) < 1.0: why.append("얼굴 뭉개짐 의심")
    return why


def first_gate(out, r):
    """첫장 기계 검사 — 크기·빈 그림·색 크게 틀어짐(잘못 불러온 모델)."""
    import numpy as np
    why = []
    if out.size != (OUT_W, OUT_H): why.append(f"크기 {out.size}")
    g = _np(out, "L")
    if not np.isfinite(g).all() or float(g.std()) < 3: why.append("한 색으로 빈 그림")
    if r.get("평균색차") is not None and r["평균색차"] > 6: why.append(f"평균색 차 {r['평균색차']} > 6(잘못 불러온 모델 의심)")
    return why


# ── 한 컷 ─────────────────────────────────────────────────────────────
def load_cut(cid, J0, art):
    from PIL import Image
    cut = (J0.get("컷") or {}).get(cid)
    if not cut: raise RuntimeError("검수표에 컷 없음: " + cid)
    c = J.parse_crop(cut.get("조정", ""))
    if "가로" not in c or "세로" not in c: raise RuntimeError("자르기 값 모자람: " + cid)
    src, why = J.find_src(art, (J0.get("판_출처_뜻") or {}).get(str(cut.get("판")), ""), cid)
    if not src: raise RuntimeError(why)
    im = Image.open(src).convert("RGB"); W, H = im.size
    (a, b), (cc, d) = c["가로"], c["세로"]
    nb, info = J.fit_box((a * W, cc * H, b * W, d * H), W, H)
    ib = tuple(int(round(v)) for v in nb)
    return im, im.crop(ib), {"원본": src, "원본크기": [W, H], "자른상자": list(ib), "자른크기": [ib[2] - ib[0], ib[3] - ib[1]],
                             "자른폭비율": round((ib[2] - ib[0]) / W, 3), "규격배율": round(OUT_W / (ib[2] - ib[0]), 3), "맞춤": info["방식"]}


def do_cut(cid, J0, art, names, runner, paths, log, face_fn=find_faces):
    im, crop, meta = load_cut(cid, J0, art)
    od = os.path.join(out_dir(art), cid); os.makedirs(od, exist_ok=True)
    rows = {}; outs = {}
    base, t, how = make_variant("바이큐빅", crop, runner, paths); outs["바이큐빅"] = base
    faces, fwhy = face_fn(base, log)
    face = max(faces, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])) if faces else None
    if face:   # 15% 넓혀 머리선까지
        w, h = face[2] - face[0], face[3] - face[1]
        face = [max(0, face[0] - .15 * w), max(0, face[1] - .15 * h), min(OUT_W, face[2] + .15 * w), min(OUT_H, face[3] + .15 * h)]
    ref = {"전체": lap_var(_np(base, "L"))}
    if face: ref["얼굴"] = lap_var(_np(base.crop(tuple(int(v) for v in face)), "L"))
    for n in names:
        try:
            if n == "바이큐빅": out, sec = base, t
            else: out, sec, how = make_variant(n, crop, runner, paths); outs[n] = out
            p = os.path.join(od, f"{cid}_{n}.png"); out.save(p)
            r = measure(crop, out, face, ref); r.update(초=round(sec, 3), 파일=p, 방식=how if n != "바이큐빅" else "바이큐빅으로 바로 1440×1080")
            rows[n] = r
        except Exception as e:
            rows[n] = {"오류": f"{type(e).__name__}: {str(e)[:200]}"}; log(traceback.format_exc()[-800:])
    for n, r in rows.items():
        if "오류" not in r: r["판정"] = judge(r, rows.get("바이큐빅")) or ["통과"]
        log(f"  {cid} {n}: " + (r.get("오류") or f"선 {r.get('선두께비')} · 색 {r['평균색차']} · 구조 {r['전체구조']} · 얼굴 {r.get('얼굴구조', '-')} · 선명 {r['선명배수']} · {r['초']}초 · {'/'.join(r['판정'])}"))
    meta.update(얼굴상자=[round(v, 1) for v in face] if face else None, 얼굴=None if face else (fwhy or "얼굴 없음"))
    return {"컷": cid, **meta, "판": rows}, outs, crop, im


# ── 모아 매기기 ───────────────────────────────────────────────────────
def summarize(cut_rows, names):
    import numpy as np
    avg = {}
    for n in names:
        rs = [c["판"][n] for c in cut_rows if n in c["판"] and "오류" not in c["판"][n]]
        if not rs: avg[n] = {"오류": "결과 없음"}; continue
        def m(k):
            v = [r[k] for r in rs if r.get(k) is not None]
            return round(float(np.mean(v)), 4) if v else None
        a = {k: m(k) for k in ("선두께비", "평균색차", "색흔들림", "전체구조", "얼굴구조", "선명배수", "얼굴선명배수", "초")}
        a["판정"] = sorted({re.sub(r"\(.*\)", "", w) for r in rs for w in r["판정"] if w != "통과"}) or ["통과"]
        a["컷수"] = len(rs); avg[n] = a
    cand = [n for n in names if n != "바이큐빅" and "오류" not in avg[n] and avg[n]["판정"] == ["통과"]]
    crit = {"선": lambda a: abs((a["선두께비"] or 9) - 1), "색": lambda a: a["평균색차"],
            "구조": lambda a: -np.mean([v for v in (a["전체구조"], a["얼굴구조"]) if v is not None]),
            "선명": lambda a: -(a["얼굴선명배수"] if a["얼굴선명배수"] is not None else a["선명배수"]), "속도": lambda a: a["초"]}
    score = {n: 0.0 for n in cand}
    for c, f in crit.items():
        for i, n in enumerate(sorted(cand, key=lambda n: f(avg[n]))): score[n] += WEIGHT[c] * (i + 1)
    order = sorted(cand, key=lambda n: score[n])
    for i, n in enumerate(order): avg[n]["종합순위"] = i + 1; avg[n]["종합점"] = round(score[n], 3)
    best = order[0] if order else None
    gain = best and (avg[best]["얼굴선명배수"] or avg[best]["선명배수"] or 0) > 1.1
    rec = (f"{best} — 통과 판 가운데 종합 1위" + ("" if gain else " (다만 바이큐빅보다 세부 이득이 1.1배 미만 — 눈으로 비교표 확인)")) if best else "추천 없음 — 통과한 모델 판이 없음"
    return avg, order, rec


# ── 비교표 그림(맑은 고딕) ────────────────────────────────────────────
INK, PEN, RULE, GREEN, RED = (28, 31, 27), (107, 112, 103), (220, 223, 216), (31, 94, 46), (170, 40, 30)


def font_paths():
    here_fonts = os.path.normpath(os.path.join(HERE, "..", "..", "..", "art", "글꼴"))
    return [(r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\malgunbd.ttf"),
            (os.path.join(here_fonts, "NanumGothic-Regular.ttf"), os.path.join(here_fonts, "NanumGothic-Bold.ttf")),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")]


def fonts():
    from PIL import ImageFont
    for reg, bold in font_paths():
        if os.path.exists(reg):
            f = lambda s, b=False: ImageFont.truetype(bold if (b and os.path.exists(bold)) else reg, s)
            return f, os.path.basename(reg)
    return (lambda s, b=False: ImageFont.load_default()), "기본(한글 안 보임)"


def patch_box(cut, base):
    """보여 줄 1:1 세부 자리(360×270): 얼굴이 있으면 얼굴 가운데, 없으면 선이 가장 많은 칸."""
    import numpy as np
    pw, ph = 360, 270
    if cut.get("얼굴상자"):
        x0, y0, x1, y1 = cut["얼굴상자"]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    else:
        g = _np(base, "L"); e = np.abs(np.diff(g, axis=1))[:-1, :] + np.abs(np.diff(g, axis=0))[:, :-1]
        best, cx, cy = -1, OUT_W / 2, OUT_H / 2
        for y in range(0, OUT_H - ph + 1, 45):
            for x in range(0, OUT_W - pw + 1, 60):
                v = float(e[y:y + ph, x:x + pw].mean())
                if v > best: best, cx, cy = v, x + pw / 2, y + ph / 2
    x = int(min(max(0, cx - pw / 2), OUT_W - pw)); y = int(min(max(0, cy - ph / 2), OUT_H - ph))
    return (x, y, x + pw, y + ph)


def sheet(cut_rows, avg, order, names, art, excluded):
    from PIL import Image, ImageDraw
    F, fname = fonts()
    pw, ph, gap, lab, left = 360, 270, 10, 64, 250
    cols = len(names)
    W = left + cols * (pw + gap) + 30
    H_grid = len(cut_rows) * (ph + lab + gap)
    table_h = 56 + 34 * (len(names) + 1) + 40 + 22 * (len(MODELS) + 2) + 30
    H = 130 + H_grid + table_h
    S = Image.new("RGB", (W, H), (255, 255, 255)); d = ImageDraw.Draw(S)
    d.text((24, 22), "확대 모델 비교 — s01L 조정 컷 4개 (2배 확대 → 1440×1080)", font=F(30, True), fill=INK)
    d.text((24, 66), "칸마다 결과 그림의 같은 자리를 1:1 화소로 잘라 보임(얼굴이 있으면 얼굴, 없으면 선이 가장 많은 자리). 아래 글: 선 두께 비 · 평균색 차(Lab 색차) · 얼굴 구조 · 장당 초",
           font=F(17), fill=PEN)
    vis = dict((v[0], v[2]) for v in VARIANTS)
    y = 110
    for i, n in enumerate(names):
        d.text((left + i * (pw + gap), y), vis.get(n, n), font=F(18, True), fill=GREEN if order and n == order[0] else INK)
    y += 30
    for c in cut_rows:
        base = Image.open(c["판"]["바이큐빅"]["파일"]).convert("RGB") if "파일" in c["판"].get("바이큐빅", {}) else None
        pb = patch_box(c, base) if base else (0, 0, pw, ph)
        th = Image.open(c["원본"]).convert("RGB"); W0, H0 = th.size; sc = 220 / W0
        th = th.resize((220, int(H0 * sc))); dt = ImageDraw.Draw(th)
        x0, y0, x1, y1 = c["자른상자"]; dt.rectangle([x0 * sc, y0 * sc, x1 * sc, y1 * sc], outline=RED, width=2)
        S.paste(th, (16, y)); d.text((16, y + th.size[1] + 6), f"{c['컷']}  폭 {c['자른폭비율']}  ×{c['규격배율']}", font=F(17, True), fill=INK)
        d.text((16, y + th.size[1] + 30), "얼굴: " + ("있음" if c.get("얼굴상자") else str(c.get("얼굴"))[:14]), font=F(14), fill=PEN)
        for i, n in enumerate(names):
            x = left + i * (pw + gap); r = c["판"].get(n, {})
            if "파일" in r: S.paste(Image.open(r["파일"]).convert("RGB").crop(pb), (x, y))
            else: d.rectangle([x, y, x + pw, y + ph], outline=RULE); d.text((x + 10, y + 10), (r.get("오류") or "없음")[:40], font=F(14), fill=RED)
            d.rectangle([x, y, x + pw - 1, y + ph - 1], outline=RULE)
            if "파일" in r:
                bad = r.get("판정", ["통과"]) != ["통과"]
                d.text((x, y + ph + 4), f"선 {r.get('선두께비')} · 색 {r.get('평균색차')} · 얼굴 {r.get('얼굴구조', '-')} · {r.get('초')}초", font=F(15), fill=INK)
                d.text((x, y + ph + 26), "/".join(r.get("판정", [])), font=F(15, bad), fill=RED if bad else PEN)
        y += ph + lab + gap
    # 점수표
    y += 10; d.line([24, y, W - 24, y], fill=INK, width=2); y += 12
    d.text((24, y), "평균 점수(4컷)", font=F(22, True), fill=INK); y += 40
    heads = ["판", "선 두께 비", "평균색 차", "색 흔들림", "전체 구조", "얼굴 구조", "선명 배수", "얼굴 선명", "장당 초", "판정", "종합"]
    xs = [24, 330, 470, 610, 750, 890, 1030, 1170, 1310, 1450, 1900]
    for h, x in zip(heads, xs): d.text((x, y), h, font=F(16, True), fill=PEN)
    y += 28; d.line([24, y, W - 24, y], fill=RULE)
    for n in names:
        a = avg.get(n, {}); y += 6
        best = order and n == order[0]
        vals = [vis.get(n, n)] + [("-" if a.get(k) is None else str(a.get(k))) for k in ("선두께비", "평균색차", "색흔들림", "전체구조", "얼굴구조", "선명배수", "얼굴선명배수", "초")] \
            + ["/".join(a.get("판정", [a.get("오류", "")]))[:40], (f"{a['종합순위']}위" if "종합순위" in a else ("대조군" if n == "바이큐빅" else "-"))]
        for v, x in zip(vals, xs): d.text((x, y), v, font=F(16, bool(best)), fill=GREEN if best else INK)
        y += 28; d.line([24, y, W - 24, y], fill=RULE)
    y += 14
    if excluded: d.text((24, y), "제외: " + " · ".join(f"{k}({v[:50]})" for k, v in excluded.items()), font=F(15), fill=RED); y += 26
    d.text((24, y), "출처 표시(모델)", font=F(16, True), fill=INK); y += 24
    for k, m in MODELS.items():
        d.text((24, y), m["표시"], font=F(14), fill=PEN); y += 22
    d.text((24, y + 4), f"글꼴 {fname} · 만든 때 {J._now()}", font=F(13), fill=PEN)
    p = os.path.join(out_dir(art), "확대비교표.png"); S.crop((0, 0, W, min(H, y + 30))).save(p)
    return p, fname


# ── 기록 md ───────────────────────────────────────────────────────────
def write_md(res, art):
    vis = dict((v[0], v[2]) for v in VARIANTS)
    L = ["# 확대 모델 비교 기록", "", f"- 때: {res['때']} · 방식: {res['방식']} · 장치: {res.get('장치')}",
         f"- 대상: {', '.join(c['컷'] for c in res['컷'])} (검수표 {res['검수표']})",
         "- 방법: 검수표 조정 범위를 4:3 상자로 잘라(조정적용과 같은 상자) 판마다 키운 뒤 1440×1080 으로 맞춤. 바이큐빅은 대조군.",
         "", "## 결론", "", f"- 추천: {res['추천']}", "- 기계 점수는 고르는 순서일 뿐이다. 비교표 그림(확대비교표.png)의 세부 칸을 눈으로 보고 정한다.", "",
         "## 평균 점수(4컷)", "",
         "| 판 | 선 두께 비 | 평균색 차 | 색 흔들림 | 전체 구조 | 얼굴 구조 | 선명 배수 | 얼굴 선명 | 장당 초 | 판정 | 종합 |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for n, a in res["평균"].items():
        f = lambda k: "-" if a.get(k) is None else str(a.get(k))
        L.append(f"| {vis.get(n, n)} | {f('선두께비')} | {f('평균색차')} | {f('색흔들림')} | {f('전체구조')} | {f('얼굴구조')} | {f('선명배수')} | {f('얼굴선명배수')} | {f('초')} | "
                 + "/".join(a.get("판정", [a.get("오류", "")])) + " | " + (f"{a['종합순위']}위" if "종합순위" in a else ("대조군" if n == "바이큐빅" else "-")) + " |")
    L += ["", "## 컷별", ""]
    for c in res["컷"]:
        L.append(f"- {c['컷']}: 원본 {c['원본크기'][0]}×{c['원본크기'][1]} → 자른 {c['자른크기'][0]}×{c['자른크기'][1]}(폭 {c['자른폭비율']}, 규격까지 ×{c['규격배율']}) · 얼굴 " + ("있음" if c.get("얼굴상자") else str(c.get("얼굴"))))
        for n, r in c["판"].items():
            L.append(f"  - {vis.get(n, n)}: " + (r.get("오류") or f"선 {r.get('선두께비')} · 색 {r['평균색차']} · 구조 {r['전체구조']} · 얼굴 {r.get('얼굴구조', '-')} · 선명 {r['선명배수']} · {r['초']}초 · {'/'.join(r['판정'])}"))
    L += ["", "## 재는 법", "",
          "- 선 두께 비: 닫힘 연산으로 뽑은 검은 선의 평균 두께(반 깊이 폭)를, 원본을 최근접으로 같은 크기로 키운 그림과 견줌. " + f"{LINE_LO}~{LINE_HI} 밖이면 걸림.",
          f"- 평균색 차: 결과를 원본 자른 크기로 줄여 CIE Lab 평균색 차(ΔE). {CC_WARN} 넘으면 「색 바뀜」.",
          "- 얼굴 구조: 바이큐빅 결과에서 찾은 얼굴 자리를 원본 크기로 줄여 원본과 구조 닮음. 바이큐빅보다 0.05 넘게 낮거나 얼굴 선명 배수가 1 미만이면 「얼굴 뭉개짐 의심」.",
          "- 장당 초: 모델 불러오기·데우기를 뺀 키우기+맞추기 시간.", "",
          "## 허가·출처", "", "| 모델 | 파일 | 허가 | 저자 | 허가대장 | 받은 곳 |", "|---|---|---|---|---|---|"]
    for k, m in MODELS.items():
        L.append(f"| {k} | {m['파일']} | {m['허가']} | {m['저자']} | {m['대장']}번 | {m['주소']} |")
    if res.get("제외"): L += ["", "제외: " + "; ".join(f"{k} — {v}" for k, v in res["제외"].items())]
    L += ["", "출처 표시 문구(결과물 크레디트·이 기록에 남김):", ""] + [f"- {m['표시']}" for m in MODELS.values()]
    L += ["", "파므 인공지능그림 2배는 CC BY 4.0 — 이 모델로 키운 그림을 내보낼 때 위 문구를 크레디트에 함께 둔다(모델을 고치지 않았음을 적음)."]
    p = os.path.join(out_dir(art), "확대비교_기록.md"); open(p, "w", encoding="utf-8").write("\n".join(L) + "\n"); return p


# ── 실행 ──────────────────────────────────────────────────────────────
def run(mode, art=ART, log=None, runner=None, face_fn=find_faces):
    log = log or J.Log(os.path.join(art, "기록", "확대비교.txt"))
    lk = os.path.join(art, "기록", "확대비교.lock")
    if not J.lock(lk): log("이미 도는 중 — 끝냄:", lk); return 0
    try:
        if mode == "받기":
            bad = fetch_models(art, log); log("받기 끝 · 실패", bad); return 1 if bad else 0
        rp = J.review_path(art, EP)
        if not rp: log("검수표 없음"); return 2
        J0 = json.load(open(rp, encoding="utf-8-sig"))
        paths, excluded = usable(art)
        od = out_dir(art); os.makedirs(od, exist_ok=True)
        gate_p = os.path.join(od, "첫장_통과.json")
        names = [v[0] for v in VARIANTS if v[1] is None or v[1] in paths]
        cuts = CUTS
        if mode == "첫장":
            cuts = CUTS[:1]
        else:
            try: gate = json.load(open(gate_p, encoding="utf-8"))
            except Exception: gate = None
            if not gate or not gate.get("통과판"): log("첫장 통과 표시가 없음 — 「첫장」을 먼저 돌려 통과시켜야 함:", gate_p); return 3
            dropped = [n for n in names if n not in gate["통과판"]]
            for n in dropped: excluded[n] = "첫장 검사 걸림: " + "; ".join(gate.get("걸림", {}).get(n, ["첫장에 없던 판"]))
            names = [n for n in names if n in gate["통과판"]]
        log(f"시작 {mode} · 컷 {cuts} · 판 {names} · 제외 {excluded}")
        runner = runner or Runner(log)
        rows = []; first_bad = {}
        for cid in cuts:
            try:
                c, outs, crop, im = do_cut(cid, J0, art, names, runner, paths, log, face_fn)
                rows.append(c)
                if mode == "첫장":
                    for n in names:
                        r = c["판"].get(n, {})
                        w = ["오류: " + r["오류"]] if "오류" in r else first_gate(outs.get(n) or __import__("PIL.Image", fromlist=["Image"]).open(r["파일"]), r)
                        if w: first_bad[n] = w
            except Exception as e:
                log(f"  {cid}: 걸림 {type(e).__name__} {str(e)[:200]}"); log(traceback.format_exc()[-800:])
                rows.append({"컷": cid, "걸림": str(e)[:200], "판": {}})
        good = [c for c in rows if c.get("판")]
        if mode == "첫장":
            ok = [n for n in names if n not in first_bad] if good else []
            passed = bool(good) and "바이큐빅" in ok and len(ok) >= 2
            json.dump({"때": J._now(), "통과": passed, "통과판": ok if passed else [], "걸림": first_bad, "제외": excluded, "컷": rows},
                      open(gate_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            log(f"첫장 {'통과' if passed else '걸림'} · 통과판 {ok} · 걸림 {first_bad}")
            if not passed: return 1
        avg, order, rec = summarize(good, names)
        res = {"때": J._now(), "방식": mode, "검수표": rp, "장치": str(getattr(runner, "dev", None)), "판": names, "제외": excluded,
               "평균": avg, "순위": order, "추천": rec, "컷": rows,
               "모델": {k: {kk: m[kk] for kk in ("파일", "배", "허가", "저자", "대장", "주소", "표시")} for k, m in MODELS.items()}}
        if good: res["비교표"], res["글꼴"] = sheet(good, avg, order, names, art, excluded)
        if res.get("글꼴") and "malgun" not in res["글꼴"]: log("경고: 맑은 고딕을 못 찾아", res["글꼴"], "로 그림")
        if mode != "첫장": res["기록"] = os.path.join(out_dir(art), "확대비교_기록.md"); write_md(res, art)
        json.dump(res, open(os.path.join(out_dir(art), "확대비교_점수표.json" if mode != "첫장" else "확대비교_첫장점수.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        log(f"끝 {mode} · 컷 {len(good)}/{len(cuts)} · 추천 {rec}")
        return 0 if len(good) == len(cuts) else 1
    finally:
        J.unlock(lk)


# ── 자체 검사 ─────────────────────────────────────────────────────────
class FakeRunner:
    """그래픽 카드·모델 없이: 판 이름별 가짜 키우기(고운 늘림 / 흐림 / 색 틀어짐)."""
    def __init__(self): self.dev = "가짜"

    def up(self, key, path, a):
        from PIL import Image, ImageFilter
        import numpy as np
        k = MODELS[key]["배"]; im = Image.fromarray(a)
        big = im.resize((im.size[0] * k, im.size[1] * k), Image.LANCZOS)
        if key == "오므니4": big = big.filter(ImageFilter.GaussianBlur(3))
        if key == "이스케일":
            b = np.asarray(big).astype(np.int16); b[..., 0] += 10; b[..., 2] -= 8; big = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
        if key == "오므니2": raise RuntimeError("가짜 — 일부러 깨짐")
        return np.asarray(big)


def _fake_art(t):
    from PIL import Image, ImageDraw
    import numpy as np
    art = os.path.join(t, "art"); rng = np.random.default_rng(3)
    for folder in ("가짜판0", "가짜판3"):
        d = os.path.join(art, "결과", folder, "완성"); os.makedirs(d)
        for cid in CUTS:
            im = Image.new("RGB", (1152, 864), (236, 228, 214)); dr = ImageDraw.Draw(im)
            for _ in range(14):
                x, y = int(rng.integers(0, 1000)), int(rng.integers(0, 760)); w, h = int(rng.integers(60, 220)), int(rng.integers(60, 200))
                dr.ellipse([x, y, x + w, y + h], fill=tuple(int(v) for v in rng.integers(90, 230, 3)), outline=(25, 22, 20), width=3)
            for _ in range(30):
                dr.line([tuple(int(v) for v in rng.integers(0, 1100, 2)), tuple(int(v) for v in rng.integers(0, 860, 2))], fill=(20, 20, 20), width=2)
            im.save(os.path.join(d, cid + ".png"))
    src = os.path.normpath(os.path.join(HERE, "..", "..", "..", "art", "점검", f"검수_{EP}_컷별.json"))
    J0 = json.load(open(src, encoding="utf-8")) if os.path.exists(src) else {"컷": {
        "k08a": {"판": "0", "조정": "가로 0~0.56, 세로 0.10~0.66"}, "k09g": {"판": "0", "조정": "가로 0.30~0.85, 세로 0.08~0.63."},
        "k06f": {"판": "3", "조정": "가로 0.20~0.80, 세로 0~0.60."}, "k11c": {"판": "0", "조정": "가로 0.20~0.80, 세로 0.10~0.70"}}}
    J0["판_출처_뜻"] = {"0": "가짜판0(첫 판)", "3": "가짜판3", "1": "가짜판3", "3시점": "가짜판3", "1시점": "가짜판3"}
    os.makedirs(os.path.join(art, "점검")); json.dump(J0, open(os.path.join(art, "점검", f"검수_{EP}_컷별.json"), "w", encoding="utf-8"), ensure_ascii=False)
    md = model_dir(art); os.makedirs(md)
    for k, m in MODELS.items(): open(os.path.join(md, m["파일"]), "wb").write(b"\0" * (m["최소"] if k != "리얼에스간애니" else 10))
    return art


def selftest():
    import tempfile
    import numpy as np
    from PIL import Image
    ok = True

    def chk(c, s):
        nonlocal ok
        print(("  통과 " if c else "  실패 ") + s, flush=True); ok = ok and bool(c)
    # 1) 재는 법
    a = np.zeros((40, 40, 3), np.float32) + 128
    chk(abs(to_lab(a)[0, 0, 1]) < 0.5 and abs(to_lab(a)[0, 0, 2]) < 0.5, "회색의 Lab a·b ≈ 0")
    chk(abs(to_lab(np.full((1, 1, 3), 255, np.float32))[0, 0, 0] - 100) < 0.2, "흰색 L = 100")
    g = np.full((200, 200), 230, np.float32); g[:, 98:102] = 20
    w = line_width(line_mask(g, 11)); chk(w is not None and 3.5 <= w <= 4.6, f"4화소 선 두께 재기 → {w and round(w, 2)}")
    chk(abs(ssim(g, g) - 1) < 1e-6 and ssim(g, np.random.default_rng(0).uniform(0, 255, g.shape).astype(np.float32)) < 0.3, "구조 닮음: 같으면 1, 다르면 낮음")
    chk(license_ok("License: CC-BY-4.0 ... AI generated", ["cc-by-4.0", "AI generated"])[0] and not license_ok("license: cc-by-nc-4.0", ["cc-by-4.0"])[0],
        "허가 문구 대조: 비상업(nc) 표기는 맞지 않음으로 잡음")
    # 2) 전 과정(가짜 모델)
    with tempfile.TemporaryDirectory() as t:
        art = _fake_art(t)
        os.environ["JJ_ART"] = art
        # 허가 다시 확인: 한 곳이 비상업으로 바뀐 경우
        pages = {MODELS[k]["확인"][0]: " ".join(MODELS[k]["확인"][1]) for k in MODELS}
        pages[MODELS["파므AI그림"]["확인"][0]] = "license: cc-by-nc-4.0"
        fetched = []
        def getter(u): fetched.append(u); return pages[u].encode()
        import urllib.request as UR
        real_open = UR.urlopen
        UR.urlopen = lambda *a, **k: (_ for _ in ()).throw(OSError("시험 — 내려받기 막음"))
        try: fetch_models(art, log=lambda *a: None, getter=getter)
        finally: UR.urlopen = real_open
        chk2 = json.load(open(os.path.join(model_dir(art), "허가확인.json"), encoding="utf-8"))
        chk(chk2["파므AI그림"]["판정"] == "확인 필요" and chk2["이스케일"]["판정"] == "가능", "허가 문구가 달라진 모델은 「확인 필요」로 내려 받지 않음")
        paths, no = usable(art)
        chk("파므AI그림" in no and "리얼에스간애니" in no and "이스케일" in paths, f"쓸 수 있는 모델 가르기(허가·파일 크기) → 못 씀 {sorted(no)}")
        # 다시 가능으로 돌려 전 과정
        for k in chk2: chk2[k]["판정"] = "가능"
        json.dump(chk2, open(os.path.join(model_dir(art), "허가확인.json"), "w", encoding="utf-8"), ensure_ascii=False)
        open(os.path.join(model_dir(art), MODELS["리얼에스간애니"]["파일"]), "wb").write(b"\0" * MODELS["리얼에스간애니"]["최소"])
        face_fn = lambda im, log: ([[600.0, 300.0, 840.0, 560.0]], None)
        fr = FakeRunner(); L = J.Log(os.path.join(art, "기록", "확대비교.txt"))
        chk(run("돌기", art, L, fr, face_fn) == 3, "첫장 통과 표시 없이 돌기는 거절")
        code = run("첫장", art, L, fr, face_fn)
        gate = json.load(open(os.path.join(out_dir(art), "첫장_통과.json"), encoding="utf-8"))
        chk(code == 0 and gate["통과"], "첫장 통과")
        chk("오므니_2배" in gate["걸림"] and "오므니_2배" not in gate["통과판"], "깨진 모델(오류)은 첫장에서 걸러 냄")
        chk(sorted(os.listdir(out_dir(art))) == sorted(["k08a", "첫장_통과.json", "확대비교_첫장점수.json", "확대비교표.png"]), "첫장은 첫 컷만")
        code = run("돌기", art, L, fr, face_fn)
        R = json.load(open(os.path.join(out_dir(art), "확대비교_점수표.json"), encoding="utf-8"))
        chk(code == 0 and len(R["컷"]) == 4, "돌기 4컷 전부")
        chk("오므니_2배" in R["제외"] and "오므니_2배" not in R["평균"], "첫장 걸린 판은 돌기에서 빠지고 까닭을 남김")
        for cid in CUTS:
            ims = [Image.open(os.path.join(out_dir(art), cid, f"{cid}_{n}.png")).size for n in R["판"]]
            chk(all(s == (OUT_W, OUT_H) for s in ims), f"{cid}: 모든 판 1440×1080")
        A = R["평균"]
        chk(A["바이큐빅"]["평균색차"] < 1.0 and A["리얼에스간애니_4배"]["평균색차"] < 1.0, "색을 안 바꾸는 판은 평균색 차 < 1")
        chk(A["이스케일_4배"]["평균색차"] > CC_WARN and any("색 바뀜" in x for x in A["이스케일_4배"]["판정"]), "색을 튼 가짜 모델은 「색 바뀜」")
        chk(A["오므니_4배"]["선명배수"] < A["리얼에스간애니_4배"]["선명배수"] and any("뭉개짐" in x for x in A["오므니_4배"]["판정"]), "흐린 가짜 모델은 선명 배수 낮고 「얼굴 뭉개짐 의심」")
        chk(0.8 <= (A["바이큐빅"]["선두께비"] or 0) <= 1.3, f"바이큐빅 선 두께 비 ≈ 1 → {A['바이큐빅']['선두께비']}")
        chk("종합순위" not in A["바이큐빅"] and R["순위"] and R["순위"][0] in ("리얼에스간애니_4배", "파므AI그림_2배"), f"종합은 통과 모델끼리, 바이큐빅은 대조군 → {R['순위']}")
        chk(all(c.get("원본", "").find("가짜판0") >= 0 for c in R["컷"] if c["컷"] != "k06f"), "판 출처 뜻 「(첫 판)」을 떼고 원본을 찾음")
        chk(os.path.exists(R["비교표"]) and Image.open(R["비교표"]).size[0] > 2000, "비교표 그림 한 장")
        chk(R.get("글꼴") and "기본" not in R["글꼴"], f"한글 글꼴로 그림 → {R.get('글꼴')}")
        md = open(R["기록"], encoding="utf-8").read()
        chk("CC BY 4.0" in md and "Philip Hofmann" in md and "WTFPL" in md and "추천" in md, "기록 md 에 허가·출처 표시·추천")
        lk = os.path.join(art, "기록", "확대비교.lock")
        chk(not os.path.exists(lk), "잠금 풀림")
        open(lk, "w").write(json.dumps({"pid": os.getpid()}))
        chk(run("돌기", art, L, fr, face_fn) == 0 and os.path.exists(lk), "살아 있는 잠금이 있으면 두 번 돌지 않음")
        os.remove(lk)
        chk(os.path.getsize(os.path.join(art, "기록", "확대비교.txt")) > 0, "실행 기록 남김")
        if os.environ.get("JJ_KEEP"):
            import shutil; shutil.copytree(out_dir(art), os.environ["JJ_KEEP"], dirs_exist_ok=True)
    print("자체 검사", "통과" if ok else "실패", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    mode = a[0] if a else "첫장"
    if mode == "자체검사": sys.exit(selftest())
    if mode not in ("받기", "첫장", "돌기"): print("쓰는 법: 확대비교.py 자체검사|받기|첫장|돌기"); sys.exit(2)
    sys.exit(run(mode))
