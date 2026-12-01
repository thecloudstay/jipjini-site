# -*- coding: utf-8 -*-
r"""토킹헤드애니메 3 시험 — 우리 4.5등신 그림 한 장에서 눈 깜빡임·입 열림이 되는지 본다(대표 컴퓨터 그래픽카드).
(2026-12-01 기술 감독. 4판(THA4)은 모델 허가가 「저작자표시-비영리 4.0」이라 받지 않는다 — art/허가대장.md)

허가: 코드 엠아이티, 모델 파일 「저작자표시 4.0 국제」(상업 사용 가능, 배포할 때 만든 이 표시). 원문은 출처 저장소 README 「Download the Models」 절.
받는 곳: 파이썬 꾸러미 저장소의 tha3 0.1.9 바퀴 파일(원 저자 공식 separable_float 모델만 들어 있음, 해시 고정).
설치 자리: <코드>\도구\토킹헤드3\ (대표 컴퓨터 D:\croll\코드\도구\토킹헤드3\)

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "토킹헤드시험", "인자": ["설치"]}
  {"작업": "실행", "파일": "토킹헤드시험", "인자": ["첫장", "k05a"]}       ← 컷 하나: 눈 감음·입 5종 + 모음판 + 수치
  {"작업": "실행", "파일": "토킹헤드시험", "인자": ["첫장", "기준새댁"]}   ← 판16 기준 전신(정면, 4.5등신)
넣는 그림 조건(원 저자): 512×512, 투명 바탕, 한 인물, 똑바로 서서 정면, 손이 머리에서 멀리, 머리가 위쪽 절반 가운데 128×128 안.
  → 배경 지우기(cutout.py, 아파치 2.0) + 애니 얼굴 찾기 상자로 머리 높이를 128 에 맞춰 자른다.
내놓는 것 D:\art_train\결과\토킹헤드시험\<이름>_모음판.png · <이름>_수치.json
  수치: 눈 바뀜(눈 자리 화소 차), 입 바뀜, 선명도 비(원그림 얼굴 대비, 1 이 같음), 장당 초.
  기록 D:\art_train\기록\토킹헤드시험.txt · 잠금 D:\art_train\기록\토킹헤드시험.lock
"""
import hashlib, json, os, sys, time, traceback, types, urllib.request, zipfile
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
WHEEL = "https://files.pythonhosted.org/packages/59/7a/799cece2dbcf4bbad2b2fe431f99f6e7d6dbfa5b36c615266991fd53c9df/tha3-0.1.9-py3-none-any.whl"
SHA = "6388ce131db6b66a80ee3f4147d89b8c707858d2a36664747daac917bd78c5d9"   # 2026-12-01 받아서 잰 값 = 꾸러미 저장소 표기와 같음
TOOL = os.path.join(HERE, "토킹헤드3")
SRC = {"k05a": r"결과\s01L본편3_화그림_평가용\완성\k05a.png", "기준새댁": r"결과\판16_감정상황\완성\판16-새댁-기준.png"}
POSES = [("원래", {}), ("눈감음", {"eye_wink_left": 1, "eye_wink_right": 1}), ("눈반", {"eye_wink_left": .5, "eye_wink_right": .5}),
         ("아", {"mouth_aaa": 1}), ("이", {"mouth_iii": 1}), ("우", {"mouth_uuu": 1}), ("에", {"mouth_eee": 1}), ("오", {"mouth_ooo": 1})]


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def log(*a):
    s = f"[{_now()}] " + " ".join(str(x) for x in a)
    try:
        p = os.path.join(ART, "기록", "토킹헤드시험.txt"); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "a", encoding="utf-8").write(s + "\n")
    except Exception: pass
    try: print(s, flush=True)
    except Exception: pass


def install():
    mdir = os.path.join(TOOL, "tha3", "data", "models", "separable_float")
    if os.path.exists(os.path.join(mdir, "editor.pt")): log("이미 있음"); return mdir
    os.makedirs(TOOL, exist_ok=True); wp = os.path.join(TOOL, "받기.whl")
    urllib.request.urlretrieve(WHEEL, wp)
    h = hashlib.sha256(open(wp, "rb").read()).hexdigest()
    if h != SHA: os.remove(wp); raise RuntimeError("해시 다름 — 버림")
    with zipfile.ZipFile(wp) as z:
        z.extractall(TOOL, [n for n in z.namelist() if n.startswith("tha3/") and not n.startswith("tha3/app/")])
    os.remove(wp)
    open(os.path.join(TOOL, "출처.txt"), "w", encoding="utf-8").write(
        f"토킹헤드애니메 3 (tha3 0.1.9 꾸러미)\n출처 {WHEEL}\n해시 {SHA}\n코드 엠아이티 · 모델 저작자표시 4.0 국제(만든 이: Pramook Khungurn)\n받은 때 {_now()}\n")
    log("설치 끝"); return mdir


def _poser(dev):
    sys.path.insert(0, TOOL)
    try: import matplotlib  # noqa — tha3.util 이 색표 하나 때문에 부름. 없으면 빈 꼴로 대신
    except Exception:
        m = types.ModuleType("matplotlib"); m.cm = types.SimpleNamespace(); sys.modules["matplotlib"] = m; sys.modules["matplotlib.cm"] = m.cm
    from tha3.poser.modes import separable_float as S
    md = os.path.join(TOOL, "tha3", "data", "models", "separable_float")
    files = {n.name: os.path.join(md, n.name + ".pt") for n in S.Network}
    return S.create_poser(dev, module_file_names=files)


def prep(src):
    """배경 지우기 + 머리를 위쪽 절반 가운데 128 상자에 맞춰 512×512 로."""
    import cv2, cutout
    im = Image.open(src).convert("RGB"); a = cutout.mask(im)
    rgba = im.convert("RGBA"); rgba.putalpha(Image.fromarray((np.asarray(a) * 255).astype(np.uint8)) if np.asarray(a).max() <= 1 else Image.fromarray(np.asarray(a).astype(np.uint8)))
    import painter
    painter._face_h(src)   # 얼굴 틀 읽어 둠
    g = cv2.equalizeHist(cv2.cvtColor(cv2.imread(src), cv2.COLOR_BGR2GRAY))
    fs = painter._HC["c"].detectMultiScale(g, 1.05, 2, minSize=(24, 24))
    if len(fs) == 0: raise RuntimeError("얼굴 못 찾음")
    x, y, w, h = max(fs, key=lambda f: f[2] * f[3])
    head = h * 1.25                      # 얼굴 상자 + 머리카락 위
    s = 128 / head; cx, cy = x + w / 2, y + h / 2 - h * .12
    big = rgba.resize((int(rgba.width * s), int(rgba.height * s)), Image.LANCZOS)
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0)); out.paste(big, (int(256 - cx * s), int(128 - cy * s)))
    return out, s, (x, y, w, h)


def _sharp(a):
    import cv2
    g = cv2.cvtColor(np.asarray(a)[..., :3], cv2.COLOR_RGB2GRAY); return float(cv2.Laplacian(g, cv2.CV_64F).var())


def run(name):
    import torch
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    install(); poser = _poser(dev)
    from tha3.util import extract_pytorch_image_from_PIL_image, rgba_to_numpy_image
    src = os.path.join(ART, SRC.get(name, name))
    inp, scale, face = prep(src)
    t = extract_pytorch_image_from_PIL_image(inp).to(dev)
    names = []
    for g in poser.get_pose_parameter_groups():
        if g.get_arity() == 1: names.append(g.get_group_name())
        else: names += [g.get_group_name() + "_left", g.get_group_name() + "_right"]
    outs, secs = {}, []
    for label, p in POSES:
        v = torch.zeros(1, poser.get_num_parameters(), device=dev)
        for k, val in p.items(): v[0, names.index(k)] = val
        t0 = time.time()
        with torch.no_grad(): o = poser.pose(t, v)[0].float()   # (1,4,512,512) → (4,512,512)
        if dev.type == "cuda": torch.cuda.synchronize()
        secs.append(time.time() - t0)
        arr = rgba_to_numpy_image(o.detach().cpu())   # 0~1 실수(원 저자 함수)
        outs[label] = Image.fromarray((np.asarray(arr) * (255 if np.asarray(arr).max() <= 1.0 else 1)).clip(0, 255).astype(np.uint8), "RGBA")
    base = np.asarray(outs["원래"]).astype(float)
    eye = (196, 96, 316, 150); mouth = (216, 150, 296, 200)   # 128 상자 안 눈·입 자리(머리 상자 64~192 기준 어림)
    def diff(lbl, b): x0, y0, x1, y1 = b; return float(np.abs(np.asarray(outs[lbl]).astype(float)[y0:y1, x0:x1, :3] - base[y0:y1, x0:x1, :3]).mean())
    num = {"눈바뀜_감음": round(diff("눈감음", eye), 2), "입바뀜_아": round(diff("아", mouth), 2), "입바뀜_오": round(diff("오", mouth), 2),
           "장당초": round(float(np.median(secs[1:])), 3), "축소배율": round(scale, 3),
           "선명도비": round(_sharp(outs["원래"].crop((192, 64, 320, 192)).resize((int(128 / scale),) * 2)) / max(1e-6, _sharp(Image.open(src).convert("RGB").crop(
               (int(face[0] + face[2] / 2 - 64 / scale), int(face[1] + face[3] / 2 - face[3] * .12 - 64 / scale), int(face[0] + face[2] / 2 + 64 / scale), int(face[1] + face[3] / 2 - face[3] * .12 + 64 / scale))))), 3)}
    num["판정"] = "움직임" if num["눈바뀜_감음"] > 3 and num["입바뀜_아"] > 3 else "거의 안 움직임"
    od = os.path.join(ART, "결과", "토킹헤드시험"); os.makedirs(od, exist_ok=True)
    S = Image.new("RGB", (len(outs) * 260 + 10, 300), "white"); d = ImageDraw.Draw(S)
    for i, (k, im) in enumerate(outs.items()):
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im)
        S.paste(bg.crop((160, 40, 352, 232)).convert("RGB").resize((250, 250), Image.LANCZOS), (10 + i * 260, 10)); d.text((10 + i * 260, 268), k, fill=(0, 0, 0))
    S.save(os.path.join(od, f"{name}_모음판.png")); inp.save(os.path.join(od, f"{name}_넣은그림.png"))
    json.dump(num, open(os.path.join(od, f"{name}_수치.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(name, json.dumps(num, ensure_ascii=False)); return 0


def main(a):
    import 입모양시간표 as T
    lk = os.path.join(ART, "기록", "토킹헤드시험.lock")
    if not T.lock(lk): log("이미 도는 중 — 끝냄"); return 0
    try:
        if a and a[0] == "설치": install(); return 0
        if len(a) >= 2 and a[0] == "첫장": return run(a[1])
        log("모르는 명령:", a); return 1
    except Exception:
        log("오류:", traceback.format_exc()[-800:]); return 1
    finally:
        T.unlock(lk)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
