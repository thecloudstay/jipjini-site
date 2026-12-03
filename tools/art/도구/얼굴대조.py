# -*- coding: utf-8 -*-
r"""얼굴 대조 (2026-12-03 23:17 감독 지시, 검수자동화) — 완성 그림의 인물이 규격서 기준 얼굴과 같은 인물인지 기계로 잰다.

까닭: 12-03 지시개편나 묶음에서 새신랑 대신 다른 아이 얼굴이 나왔는데 잘림검사는 못 잡음.

방법: ① 머리 찾기 onnx(등신선별.머리찾기, 처리 장치)로 머리마다 상반신(머리 위 조금 ~ 머리 높이 2.3배) 정사각 자르기
      ② CCIP(deepghs/ccip_onnx, openrail, 자산창고\모델\ccip_onnx) 특징 768 → 차이 모델로 기준 얼굴과 차이(작을수록 같은 인물)
      기준 얼굴 = 그림 json 「참고그림」 중 「얼굴」 들어간 것(여러 인물이면 여럿), 없으면 규격서\인물\<인물>얼굴_큐원기준.png.
      기준마다 그림 속 머리 중 가장 가까운 것을 짝으로, 기준 얼굴은 그 머리 크기로 줄여 흐림을 맞춤.
판정(12-03 시험 4묶음 20장, 기록\SDK작업\검수자동화\결과.json):
  큰 머리(머리 상자 긴 변 ≥ 200px): 차이 > 0.032 → 탈락. 정상 0.012~0.018 / 다른 얼굴(지시나) 0.056~0.088 / 인형 얼굴(깊이 0.7·1.0) 0.074~0.16.
  작은 머리: 차이 > 0.15 → 탈락(다른 인물로 바뀐 것만 잡음 — 같은 인물 작은 옆모습도 0.08~0.10 이라 얼굴 흐트러짐은 못 가름 → 눈검사 몫).
  CCIP 기본 문턱 0.178 은 우리 그림에 너무 느슨(다른 얼굴·인형 모두 통과) — 쓰지 않음.
  탈락은 잘림검사처럼 같은 결과 폴더의 「탈락」 폴더로 옮김(지우지 않음).
그래픽 카드 쓰지 않음(onnxruntime 처리 장치). dghs-imgutils 깔지 않음(numpy 2 깨짐 — 등신선별기 기록).
쓰기: python 얼굴대조.py <완성 폴더> [그대로]      python 얼굴대조.py 자체검사
"""
import glob, json, os, shutil, sys, time
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = os.environ.get("ART_TRAIN") or r"D:\art_train"
모델 = os.path.join(ART, "자산창고", "모델", "ccip_onnx", "ccip-caformer-24-randaug-pruned")
규격 = os.path.join(ART, "규격서", "인물")
문턱 = {"큰머리": 0.032, "작은머리": 0.15}   # 시험(결과.json 「점수분포」)으로 정함 — 아래 「자르기」·「크기맞춤」과 한 짝
큰머리px = 200        # 머리 상자 긴 변이 이 이상이면 큰 머리
자르기 = "상반신"      # 머리 | 상반신 | 통째
크기맞춤 = True
_세션 = {}
_특징캐시 = {}
_오류 = []
빼는꼬리 = ("_흰바탕", "_인물자리", "_흰바탕캔버스")


def _s(name):
    if name not in _세션:
        import onnxruntime as ort
        o = ort.SessionOptions(); o.log_severity_level = 3; o.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        _세션[name] = ort.InferenceSession(os.path.join(모델, name), o, providers=["CPUExecutionProvider"])
    return _세션[name]


def 기본문턱():
    try: return float(json.load(open(os.path.join(모델, "metrics.json")))["threshold"])
    except Exception: return None


def _바탕(im):
    """투명이면 흰 바탕에 얹음."""
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA"); b = Image.new("RGB", im.size, (255, 255, 255)); b.paste(im, mask=im.split()[3]); return b
    return im.convert("RGB")


def 잘라내기들(im, 방식=None):
    """머리마다 자른 그림 [(그림, 머리상자)]. 통째면 [(그림, None)]. 머리 없으면 []."""
    방식 = 방식 or 자르기
    im = _바탕(im)
    if 방식 == "통째": return [(im, None)]
    import 등신선별 as D
    return [_자름(im, b, 방식) for b, _ in (D.머리찾기(im) or [])]


def 잘라내기(im, 방식=None):
    """가장 큰 머리 하나(기준 얼굴용). (그림, 머리상자) 또는 (None, None)"""
    방식 = 방식 or 자르기
    im = _바탕(im)
    if 방식 == "통째": return im, None
    import 등신선별 as D
    hs = D.머리찾기(im) or []
    if not hs: return None, None
    return _자름(im, max(hs, key=lambda h: (h[0][2] - h[0][0]) * (h[0][3] - h[0][1]) * h[1])[0], 방식)


def _자름(im, b, 방식):
    W, H = im.size
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0; cx = (x0 + x1) / 2
    if 방식 == "머리":
        s = max(w, h) * 1.25; cy = (y0 + y1) / 2; box = (cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2)
    else:  # 상반신: 머리 위 조금 ~ 머리 높이 2.2배 아래, 폭은 정사각
        top = y0 - 0.1 * h; s = h * 2.3; box = (cx - s / 2, top, cx + s / 2, top + s)
    sub = im.crop((max(0, int(box[0])), max(0, int(box[1])), min(W, int(box[2])), min(H, int(box[3]))))
    c = Image.new("RGB", (int(round(box[2] - box[0])), int(round(box[3] - box[1]))), (255, 255, 255))   # 그림 밖은 흰색
    c.paste(sub, (max(0, -int(box[0])), max(0, -int(box[1]))))
    return c, [round(v) for v in (x0, y0, x1, y1)]


def 특징(im):
    x = np.asarray(im.convert("RGB").resize((384, 384), Image.BILINEAR), dtype=np.float32).transpose(2, 0, 1) / 255.0
    m = np.array([0.48145466, 0.4578275, 0.40821073], np.float32)[:, None, None]; sd = np.array([0.26862954, 0.26130258, 0.27577711], np.float32)[:, None, None]
    return _s("model_feat.onnx").run(["output"], {"input": ((x - m) / sd)[None].astype(np.float32)})[0][0]


def 차이(f1, f2):
    return float(_s("model_metrics.onnx").run(["output"], {"input": np.stack([f1, f2]).astype(np.float32)})[0][0, 1])


def 기준찾기(png):
    """이 그림에 나와야 할 인물들의 기준 얼굴 [길] — 그림 json 「참고그림」 중 「얼굴」 든 것(여러 인물이면 여럿), 없으면 <인물>얼굴_큐원기준.png."""
    j = os.path.splitext(png)[0] + ".json"
    try: d = json.load(open(j, encoding="utf-8"))
    except Exception: d = {}
    refs = [r for r in d.get("참고그림") or [] if "얼굴" in os.path.basename(r) and os.path.exists(r)]
    who = d.get("인물")
    if not refs and who:
        p = os.path.join(규격, f"{who}얼굴_큐원기준.png")
        if os.path.exists(p): refs = [p]
    return refs, who


def 기준특징(ref, 방식=None, 크기=None):
    """크기를 주면 기준 얼굴을 그 화소 크기로 줄였다 다시 키워 그림 속 머리와 흐림 정도를 맞춤."""
    k = (ref, 방식 or 자르기, os.path.getmtime(ref), 크기)
    if k not in _특징캐시:
        c, _ = 잘라내기(Image.open(ref), 방식)
        if c is not None and 크기 and 크기 < min(c.size): c = c.resize((크기, 크기), Image.BILINEAR)
        _특징캐시[k] = 특징(c) if c is not None else None
    return _특징캐시[k]


def 재기(png, 방식=None, refs=None, 맞춤=None):
    """기준 얼굴마다 그림 속 머리 중 가장 가까운 차이 → 「차이」 = 그중 가장 먼 값(나와야 할 인물이 모두 있어야 통과).
    맞춤=True 면 기준 얼굴을 그림 속 머리 크기로 줄여서 잼(작은 먼 컷의 흐림 차이 덜기)."""
    맞춤 = 크기맞춤 if 맞춤 is None else 맞춤
    t0 = time.perf_counter()
    who = None
    if refs is None: refs, who = 기준찾기(png)
    if not refs: return {"기준": None, "인물": who, "차이": None, "까닭": "기준 얼굴 없음"}
    cs = 잘라내기들(Image.open(png), 방식)
    if not cs: return {"기준": [os.path.basename(r) for r in refs], "인물": who, "차이": None, "까닭": "머리 못 찾음"}
    fs = [특징(c) for c, _ in cs]; 각 = {}
    for r in refs:
        ds = []
        for (c, _), f in zip(cs, fs):
            fr = 기준특징(r, 방식, min(c.size) if 맞춤 else None)
            ds.append(차이(f, fr) if fr is not None else 9.0)
        if min(ds) >= 9.0: 각[os.path.basename(r)] = None; continue
        k = int(np.argmin(ds)); b = cs[k][1]
        긴변 = max(b[2] - b[0], b[3] - b[1]) if b else 9999
        크기 = "큰머리" if 긴변 >= 큰머리px else "작은머리"
        각[os.path.basename(r)] = {"차이": round(ds[k], 4), "머리": b, "머리크기": 크기, "문턱": 문턱[크기], "넘음": ds[k] > 문턱[크기]}
    vals = [v["차이"] for v in 각.values() if v]
    return {"기준": list(각), "인물": who, "머리수": len(cs), "차이": max(vals) if vals else None, "인물별": 각,
            "넘은인물": [k for k, v in 각.items() if v and v["넘음"]],
            "까닭": None if vals else "기준 얼굴에서 머리 못 찾음", "초": round(time.perf_counter() - t0, 2)}


def 완성그림들(폴더):
    return [p for p in sorted(glob.glob(os.path.join(폴더, "*.png")))
            if not os.path.splitext(os.path.basename(p))[0].endswith(빼는꼬리) and not os.path.basename(p).startswith(("_", "비교표"))]


def 검사(폴더, 옮김=True, 방식=None):
    out = []
    for p in 완성그림들(폴더):
        try: r = 재기(p, 방식)
        except Exception as e:
            if not _오류: _오류.append(f"{type(e).__name__}: {e}"[:200])
            r = {"차이": None, "까닭": "오류"}
        r["id"] = os.path.splitext(os.path.basename(p))[0]
        r["판정"] = ("해당없음" if r.get("까닭") == "기준 얼굴 없음" else "모름") if r.get("차이") is None else ("탈락" if r.get("넘은인물") else "통과")
        if r["판정"] == "탈락":
            r["까닭"] = "; ".join(f"{k}: 차이 {r['인물별'][k]['차이']} > {r['인물별'][k]['문턱']}({r['인물별'][k]['머리크기']}) — 다른 얼굴·인형 얼굴" for k in r["넘은인물"])
        out.append(r)
    s = {"검사": len(out), "문턱": 문턱, "자르기": 방식 or 자르기, "탈락": [o["id"] for o in out if o["판정"] == "탈락"],
         "모름": [o["id"] for o in out if o["판정"] == "모름"], "장": out}
    if _오류: s["얼굴검사_못함"] = _오류[0]
    if 옮김 and s["탈락"]:
        dst = os.path.join(폴더, "..", "탈락"); os.makedirs(dst, exist_ok=True)
        for i in s["탈락"]:
            for f in glob.glob(os.path.join(폴더, glob.escape(i) + "*")):
                rest = os.path.basename(f)[len(i):]
                if rest[:1] in (".", "_"): shutil.move(f, os.path.join(dst, os.path.basename(f)))
        s["옮긴곳"] = os.path.abspath(dst)
    json.dump(s, open(os.path.join(폴더, "..", "얼굴대조.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return s


def selftest():
    import tempfile
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    ref = os.path.join(규격, "sin얼굴_큐원기준.png")
    must(os.path.exists(os.path.join(모델, "model_feat.onnx")), "CCIP 모델 있음")
    d = tempfile.mkdtemp(prefix="얼굴대조_"); 완 = os.path.join(d, "완성"); os.makedirs(완)
    shutil.copy(ref, os.path.join(완, "같은-씨1.png")); json.dump({"인물": "sin", "참고그림": [ref]}, open(os.path.join(완, "같은-씨1.json"), "w", encoding="utf-8"))
    Image.open(ref).convert("RGB").transpose(Image.FLIP_LEFT_RIGHT).save(os.path.join(완, "같은-씨1_흰바탕.png"))
    e = os.path.join(규격, "엄마얼굴_큐원기준.png")
    shutil.copy(e, os.path.join(완, "다른-씨1.png")); json.dump({"인물": "sin", "참고그림": [ref]}, open(os.path.join(완, "다른-씨1.json"), "w", encoding="utf-8"))
    Image.new("RGB", (64, 64), (255, 255, 255)).save(os.path.join(완, "빈-씨1.png")); json.dump({"인물": "sin"}, open(os.path.join(완, "빈-씨1.json"), "w", encoding="utf-8"))
    s = 검사(완)
    장 = {o["id"]: o for o in s["장"]}
    must(set(장) == {"같은-씨1", "다른-씨1", "빈-씨1"}, f"_흰바탕 등 꼬리 붙은 그림은 빼고 완성 그림만 {sorted(장)}")
    must(장["같은-씨1"]["판정"] == "통과" and 장["같은-씨1"]["차이"] < 0.05, f"기준 그대로 → 통과(차이 약 0) {장['같은-씨1'].get('차이')}")
    must(장["다른-씨1"]["판정"] == "탈락", f"엄마 얼굴을 새신랑 기준과 대조 → 탈락 {장['다른-씨1'].get('차이')}")
    must(장["빈-씨1"]["판정"] == "모름", "머리 없는 그림 → 모름(조용히 통과시키지 않음)")
    must(os.path.exists(os.path.join(d, "탈락", "다른-씨1.png")) and os.path.exists(os.path.join(d, "탈락", "다른-씨1.json"))
         and not os.path.exists(os.path.join(완, "다른-씨1.png")) and os.path.exists(os.path.join(완, "같은-씨1.png")), "탈락만 「탈락」 폴더로 옮김(지우지 않음)")
    must(os.path.exists(os.path.join(d, "얼굴대조.json")), "결과 폴더에 얼굴대조.json")
    shutil.rmtree(d, ignore_errors=True)
    print("시험 전부 통과" if not bad else f"시험 실패 {len(bad)}: {bad}"); return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(selftest())
    s = 검사(a[0], 옮김="그대로" not in a[1:])
    print(json.dumps({k: s.get(k) for k in ("검사", "탈락", "얼굴검사_못함")} | {"차이": {o["id"]: o.get("차이") for o in s["장"]}}, ensure_ascii=False))
