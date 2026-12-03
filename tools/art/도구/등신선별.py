# -*- coding: utf-8 -*-
"""등신 선별기 — 모델 없이(머리 찾기 onnx 하나만) 흰 바탕 배우 층의 등신·어깨를 숫자로 재서 1단 선별.

쓰는 법:
  python 등신선별.py 그림1.png 그림2.png ... [-o 결과.jsonl]
  python 등신선별.py --폴더 D:\\...\\완성 [-o 결과.jsonl]      (폴더 안 *_흰바탕.png 전부)

그림마다 한 줄(jsonl):
  {"파일", "판정": 탈락 확실|통과 후보|모름, "까닭": [...], "사람": [사람별 재기], "초"}
사람(머리 상자 하나 = 사람 하나):
  머리상자[x0,y0,x1,y1]·머리높이·머리폭·덩어리[위,아래,왼,오른]·키·등신·어깨폭·어깨비(어깨폭÷머리폭)·잘림{위,아래,왼,오른}·겹침·앉음의심·판정·까닭

실행: onnxruntime(처리 장치) + numpy + PIL. 3060 쓰지 않음. dghs-imgutils 쓰지 않음.
문턱은 아래 「문턱」 — 기록\\SDK작업\\등신선별기\\맞춤.json 으로 정함.
"""
import argparse
import glob
import json
import os
import sys
import time
from collections import deque

import numpy as np
from PIL import Image

모델폴더 = r"D:\art_train\자산창고\모델\anime_head_detection\head_detect_v2.0_s_yv11"

# ---- 문턱 (맞춤.json 으로 정함) ----
문턱 = {
    "머리신뢰": 0.383,        # threshold.json 값
    "겹침제거": 0.7,          # 머리 상자 겹침 제거(IoU)
    # 등신 = 키 ÷ 머리 상자 높이(보정 없음). 머리 상자는 눈금 머리보다 1.01~1.24배(가운데 1.08) 커서
    # 등신을 작게 잰다(눈금보다 크게 잰 최대 +0.20) → 위 문턱 5.3 은 눈금 5.0(눈검수 탈락선)+0.2 보다 넓음.
    "등신위": 5.3,            # 머리 온전·안 겹침인데 이보다 크면 탈락 확실(발 잘림이어도 — 잰 키가 아래 한계)
    "등신아래": 3.2,          # 온몸·서 있음인데 이보다 작으면 탈락 확실 (눈금 4.0 ÷ 상자배율 최대 1.24 = 3.2, 지시 3.7 에서 넓힘)
    "통과등신": (3.7, 4.6),   # 이 안이면 등신 통과 후보 (보정배수 0.922 로 눈금 약 4.0~5.0)
    "어깨탈락": 1.4,          # 어깨폭÷머리폭 이보다 크면 탈락 확실 (쓸 것·애매 최대 1.06)
    "어깨통과": 1.15,         # 이 이하이면 어깨 통과
    "어깨구간": (0.6, 0.9),   # 턱선(머리 상자 아래) 밑 머리높이 배수 구간
    "바탕차": 28,             # 바탕색과 이만큼 다르면 덩어리
    "끝여유": 3,              # 화면 끝 몇 px 안이면 잘림
}

보정배수 = 0.922  # 눈금 머리 ÷ 머리 상자 높이 가운데값(맞춤.json) — 보정등신 참고용, 판정은 등신(보정 없음)으로

_세션 = None


def 세션():
    global _세션
    if _세션 is None:
        import onnxruntime as ort
        길 = os.path.join(모델폴더, "model.onnx")
        if not os.path.exists(길):
            raise FileNotFoundError("머리 모델 없음: " + 길)
        o = ort.SessionOptions()
        o.log_severity_level = 3
        _세션 = ort.InferenceSession(길, o, providers=["CPUExecutionProvider"])
    return _세션


# ---------- 머리 찾기 (욜로 v11 꼴) ----------
def 머리찾기(im, 신뢰=None, 겹침=None):
    신뢰 = 문턱["머리신뢰"] if 신뢰 is None else 신뢰
    겹침 = 문턱["겹침제거"] if 겹침 is None else 겹침
    w, h = im.size
    r = 640 / max(w, h)
    nw = max(32, int(round(w * r / 32)) * 32)
    nh = max(32, int(round(h * r / 32)) * 32)
    x = np.asarray(im.convert("RGB").resize((nw, nh), Image.BILINEAR), dtype=np.float32) / 255.0
    x = x.transpose(2, 0, 1)[None]
    s = 세션()
    out = s.run(None, {s.get_inputs()[0].name: x})[0][0]  # (5, N)
    cx, cy, bw, bh, sc = out
    k = sc >= 신뢰
    if not k.any():
        return []
    cx, cy, bw, bh, sc = cx[k], cy[k], bw[k], bh[k], sc[k]
    sx, sy = w / nw, h / nh
    상자 = np.stack([(cx - bw / 2) * sx, (cy - bh / 2) * sy, (cx + bw / 2) * sx, (cy + bh / 2) * sy], 1)
    상자[:, [0, 2]] = 상자[:, [0, 2]].clip(0, w)
    상자[:, [1, 3]] = 상자[:, [1, 3]].clip(0, h)
    순 = np.argsort(-sc)
    남 = []
    while len(순):
        i = 순[0]
        남.append(i)
        if len(순) == 1:
            break
        a = 상자[i]
        b = 상자[순[1:]]
        ix = (np.minimum(a[2], b[:, 2]) - np.maximum(a[0], b[:, 0])).clip(0)
        iy = (np.minimum(a[3], b[:, 3]) - np.maximum(a[1], b[:, 1])).clip(0)
        inter = ix * iy
        u = (a[2] - a[0]) * (a[3] - a[1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - inter
        순 = 순[1:][inter / np.maximum(u, 1e-6) < 겹침]
    return [(상자[i].tolist(), float(sc[i])) for i in 남]


# ---------- 덩어리 ----------
def 덩어리판(arr):
    h, w, _ = arr.shape
    가 = np.concatenate([arr[:4].reshape(-1, 3), arr[-4:].reshape(-1, 3),
                        arr[:, :4].reshape(-1, 3), arr[:, -4:].reshape(-1, 3)])
    바탕 = np.median(가, 0)
    차 = np.abs(arr.astype(np.int16) - 바탕.astype(np.int16)).max(2)
    return 차 > 문턱["바탕차"]


def 이름붙이기(m):
    """작은 판(줄인 것)에서 8이웃 연결 덩어리 번호. scipy 없이."""
    h, w = m.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for dy in (-1, 0, 1):
                yy = y + dy
                if yy < 0 or yy >= h:
                    continue
                for dx in (-1, 0, 1):
                    xx = x + dx
                    if 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                        lab[yy, xx] = n
                        q.append((yy, xx))
    return lab, n


def 재기(길, 머리들=None):
    im = Image.open(길).convert("RGB")
    W, H = im.size
    arr = np.asarray(im)
    if 머리들 is None:
        머리들 = 머리찾기(im)
    fg = 덩어리판(arr)

    # 줄인 판에서 덩어리 나누기(4px 칸, 칸 안 덩어리 2점 이상)
    c = 4
    hh_, ww_ = H // c, W // c
    small = fg[:hh_ * c, :ww_ * c].reshape(hh_, c, ww_, c).sum((1, 3)) >= 2
    lab, n = 이름붙이기(small)
    넓이 = np.bincount(lab.ravel(), minlength=n + 1)

    사람 = []
    for i, (b, sc) in enumerate(머리들):
        사람.append({"번호": i, "머리상자": [round(v) for v in b], "머리신뢰": round(sc, 3), "덩이": set()})
    # 머리 상자에 닿는 덩어리 → 그 사람
    for p in 사람:
        x0, y0, x1, y1 = p["머리상자"]
        sub = lab[y0 // c:(y1 // c) + 1, x0 // c:(x1 // c) + 1]
        for v in np.unique(sub):
            if v:
                p["덩이"].add(int(v))
    # 겹침: 한 덩어리가 여러 머리에 닿음
    주인 = {}
    for p in 사람:
        for v in p["덩이"]:
            주인.setdefault(v, []).append(p["번호"])
    # 머리 없는 큰 덩어리 → 가로로 가장 가까운 사람(머리 가운데 기준), 사람 가로 폭 안일 때만
    if 사람:
        머리가운데 = np.array([(p["머리상자"][0] + p["머리상자"][2]) / 2 for p in 사람])
        for v in range(1, n + 1):
            if v in 주인 or 넓이[v] * c * c < 0.0015 * W * H:
                continue
            yy, xx = np.nonzero(lab == v)
            mx = (xx.mean() + 0.5) * c
            j = int(np.argmin(np.abs(머리가운데 - mx)))
            hw = 사람[j]["머리상자"][2] - 사람[j]["머리상자"][0]
            if abs(머리가운데[j] - mx) < 2.0 * hw:
                사람[j]["덩이"].add(v)
                주인[v] = [j]

    결과사람 = []
    for p in 사람:
        x0, y0, x1, y1 = p["머리상자"]
        hh, hw = y1 - y0, x1 - x0
        겹친 = sorted({q for v in p["덩이"] for q in 주인.get(v, []) if q != p["번호"]})
        mask = np.isin(lab, list(p["덩이"])) if p["덩이"] else np.zeros_like(small)
        # 겹치면 가로 가운데 사이로 자름
        if 겹친:
            mc = (x0 + x1) / 2
            왼끝, 오른끝 = 0, ww_
            for q in 겹친:
                qb = 사람[q]["머리상자"]
                qc = (qb[0] + qb[2]) / 2
                mid = (mc + qc) / 2 / c
                if qc < mc:
                    왼끝 = max(왼끝, int(mid))
                else:
                    오른끝 = min(오른끝, int(mid))
            cut = np.zeros_like(mask)
            cut[:, 왼끝:오른끝] = True
            mask = mask & cut
        # 원래 크기 판으로 되돌림 (칸 안의 실제 덩어리 점만)
        big = np.zeros((H, W), bool)
        big[:hh_ * c, :ww_ * c] = np.repeat(np.repeat(mask, c, 0), c, 1)
        big &= fg
        ys = np.nonzero(big.any(1))[0]
        xs = np.nonzero(big.any(0))[0]
        if len(ys) == 0:
            위, 아래, 왼, 오른 = y0, y1, x0, x1
        else:
            위, 아래, 왼, 오른 = int(min(ys[0], y0)), int(max(ys[-1], y1)), int(min(xs[0], x0)), int(max(xs[-1], x1))
        # 키의 꼭대기 = 머리 꼭대기(머리 상자 가운데 절반 세로줄에서 가장 위 덩어리 점) — 든 손·팔은 빼고
        q0, q1 = int(x0 + hw * 0.25), int(x1 - hw * 0.25) + 1
        r0 = max(0, int(y0 - 0.2 * hh))
        띠 = big[r0:int(y0 + 0.3 * hh) + 1, q0:q1].any(1)
        머리꼭대기 = r0 + int(np.argmax(띠)) if 띠.any() else y0
        e = 문턱["끝여유"]
        잘림 = {"위": 위 <= e, "아래": 아래 >= H - 1 - e, "왼": 왼 <= e, "오른": 오른 >= W - 1 - e}
        키 = 아래 - 머리꼭대기 + 1
        등신 = 키 / hh if hh > 0 else None
        # 어깨: 턱선(머리 상자 아래) 밑 0.6~0.9 머리높이 줄들의 덩어리 폭(가운데 값)
        def 띠폭(b0, b1):
            a0 = int(y1 + b0 * hh)
            a1 = int(y1 + b1 * hh)
            폭들 = []
            for y in range(max(0, a0), min(H, a1 + 1)):
                row = np.nonzero(big[y])[0]
                if len(row):
                    폭들.append(int(row[-1] - row[0] + 1))
            폭 = float(np.median(폭들)) if 폭들 and a1 < H else None
            끝 = bool(폭들) and bool(big[max(0, a0):min(H, a1 + 1), :e + 1].any() or big[max(0, a0):min(H, a1 + 1), W - 1 - e:].any())
            return 폭, 끝
        어깨폭, 어깨잘림 = 띠폭(*문턱["어깨구간"])
        어깨비 = 어깨폭 / hw if 어깨폭 and hw > 0 else None
        띠별 = {}
        for b in ((0.0, 0.3), (0.2, 0.5), (0.4, 0.7), (0.6, 0.9)):
            f_, _ = 띠폭(*b)
            띠별[f"{b[0]}~{b[1]}"] = round(f_ / hw, 2) if f_ and hw > 0 else None
        # 앉음 의심: 덩어리 가로가 키의 0.40 넘음 (선 사람 0.27~0.34, 앉은 k08b·k11a 0.42~0.54 — 맞춤.json)
        덩가로 = 오른 - 왼 + 1
        앉음 = (키 > 0 and 덩가로 / 키 > 0.40)
        결과사람.append({
            "번호": p["번호"], "머리상자": p["머리상자"], "머리신뢰": p["머리신뢰"],
            "머리높이": hh, "머리폭": hw,
            "덩어리": {"위": 위, "아래": 아래, "왼": 왼, "오른": 오른}, "머리꼭대기": 머리꼭대기,
            "키": 키, "등신": round(등신, 2) if 등신 else None,
            "보정등신": round(키 / (hh * 보정배수), 2) if hh > 0 else None,
            "어깨폭": 어깨폭, "어깨비": round(어깨비, 2) if 어깨비 else None, "어깨잘림": bool(어깨잘림), "띠별어깨비": 띠별,
            "잘림": 잘림, "머리잘림": bool(x0 <= e or y0 <= e or x1 >= W - 1 - e or y1 >= H - 1 - e),
            "겹침": 겹친, "앉음의심": bool(앉음),
        })
    return {"크기": [W, H], "사람": 결과사람}


def 사람판정(s, t=None):
    t = 문턱 if t is None else t
    까 = []
    온몸 = not s["머리잘림"] and not s["잘림"]["아래"] and not s["겹침"]
    # 어깨 (발까지 안 보여도 잴 수 있음)
    if s["어깨비"] is not None and not s["어깨잘림"] and not s["겹침"] and not s["머리잘림"] and s["어깨비"] > t["어깨탈락"]:
        return "탈락 확실", [f"어깨비 {s['어깨비']} > {t['어깨탈락']}"]
    if s["등신"] is not None and not s["머리잘림"] and not s["겹침"]:
        # 발이 아래 끝에 닿아도 잰 키는 아래 한계 — 그것만으로 문턱을 넘으면 확실
        if s["등신"] > t["등신위"]:
            return "탈락 확실", [("온몸" if 온몸 else "발 잘림(아래 한계)") + f" 등신 {s['등신']} > {t['등신위']}"]
        if 온몸 and s["등신"] < t["등신아래"] and not s["앉음의심"]:
            return "탈락 확실", [f"온몸·서 있음 등신 {s['등신']} < {t['등신아래']}"]
    if s["겹침"]:
        까.append("겹침")
    if s["머리잘림"]:
        까.append("머리 잘림")
    잘 = [k for k, v in s["잘림"].items() if v]
    if 잘:
        까.append("잘림(" + "·".join(잘) + ")")
    if s["앉음의심"]:
        까.append("앉음 의심")
    if 까:
        return "모름", 까
    ok등 = s["등신"] is not None and t["통과등신"][0] <= s["등신"] <= t["통과등신"][1]
    ok어 = s["어깨비"] is None or s["어깨비"] <= t["어깨통과"]
    if ok등 and ok어:
        return "통과 후보", [f"등신 {s['등신']}·어깨비 {s['어깨비']}"]
    return "모름", [f"경계(등신 {s['등신']}·어깨비 {s['어깨비']})"]


def 판정(길):
    t0 = time.perf_counter()
    try:
        r = 재기(길)
    except Exception as ex:  # 그림 못 읽음 등
        return {"파일": 길, "판정": "모름", "까닭": ["오류: " + repr(ex)], "사람": [], "초": round(time.perf_counter() - t0, 3)}
    까 = []
    판들 = []
    for s in r["사람"]:
        p, k = 사람판정(s)
        s["판정"], s["까닭"] = p, k
        판들.append(p)
    if not r["사람"]:
        결 = "모름"
        까 = ["머리 못 찾음"]
    elif "탈락 확실" in 판들:
        결 = "탈락 확실"
        까 = [f"사람{s['번호']}: " + "; ".join(s["까닭"]) for s in r["사람"] if s["판정"] == "탈락 확실"]
    elif all(p == "통과 후보" for p in 판들):
        결 = "통과 후보"
    else:
        결 = "모름"
        까 = [f"사람{s['번호']}: " + "; ".join(s["까닭"]) for s in r["사람"] if s["판정"] == "모름"]
    return {"파일": 길, "판정": 결, "까닭": 까, "크기": r["크기"], "사람": r["사람"], "초": round(time.perf_counter() - t0, 3)}


def main():
    ap = argparse.ArgumentParser(description="등신 선별기")
    ap.add_argument("그림", nargs="*")
    ap.add_argument("--폴더", action="append", default=[])
    ap.add_argument("-o", "--출력", default=None)
    a = ap.parse_args()
    목록 = list(a.그림)
    for d in a.폴더:
        목록 += sorted(glob.glob(os.path.join(d, "**", "*_흰바탕.png"), recursive=True))
    if not os.path.exists(os.path.join(모델폴더, "model.onnx")):
        print(json.dumps({"오류": "머리 모델 없음", "자리": 모델폴더}, ensure_ascii=False))
        sys.exit(2)
    try:
        import onnxruntime  # noqa
    except ImportError:
        print(json.dumps({"오류": "onnxruntime 없음"}, ensure_ascii=False))
        sys.exit(2)
    f = open(a.출력, "w", encoding="utf-8") if a.출력 else None
    for g in 목록:
        줄 = json.dumps(판정(g), ensure_ascii=False)
        if f:
            f.write(줄 + "\n")
            f.flush()
        else:
            print(줄)
    if f:
        f.close()


if __name__ == "__main__":
    main()
