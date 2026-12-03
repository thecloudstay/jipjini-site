# -*- coding: utf-8 -*-
# 시트 칸 자르기(묶음그리기시험 2026-12-03, 처리 장치용 — 그래픽 카드 안 씀).
#  한 장에 여러 칸으로 그린 시트를 칸 경계대로 잘라 칸마다 파일로 둔다. 크기는 절대 바꾸지 않는다(대표 금지 「자른 뒤 크기 맞춤」):
#  칸 크기 = 그림 폭 ÷ 열 = 그림 높이 ÷ 행 이 정확히 나눠떨어져야 하고, 아니면 자르지 않고 멈춘다.
#  칸 경계 여백 확인: 칸 가장자리 띠(기본 8화소) 안에 흰 바탕이 아닌 화소가 얼마나 있는지(번짐·칸 넘침) 칸마다·변마다 잰다.
#  쓰기: python 시트자르기.py <시트 그림> <행> <열> [--여백 8] [--문턱 30] [--출력 <폴더>] [--이름 <앞이름>] [--허용 0.02]
#        출력 폴더(기본: 그림 옆 <이름>_칸\)에 <이름>_r<행>c<열>.png 와 목록.json(칸 자리·크기·변별 여백 침범 비율·통과 여부).
import argparse, io, json, os, sys
import numpy as np
from PIL import Image


def 자르기(path, rows, cols, margin=8, thr=30, out=None, name=None, allow=0.02):
    im = Image.open(path); W, H = im.size
    if W % cols or H % rows:
        raise SystemExit(f"칸이 정확히 안 나뉨: {W}×{H} 를 {rows}행 {cols}열로 — 크기를 바꾸지 않으므로 멈춤")
    cw, ch = W // cols, H // rows
    name = name or os.path.splitext(os.path.basename(path))[0]
    out = out or os.path.join(os.path.dirname(path), name + "_칸"); os.makedirs(out, exist_ok=True)
    a = np.asarray(im.convert("RGB")).astype(int)
    ink = np.abs(a - 255).max(axis=2) > thr          # 흰 바탕이 아닌 화소
    rows_out, bad = [], 0
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            box = (x0, y0, x0 + cw, y0 + ch)
            cell = im.crop(box)
            assert cell.size == (cw, ch)
            fn = os.path.join(out, f"{name}_r{r + 1}c{c + 1}.png"); cell.save(fn)
            m = ink[y0:y0 + ch, x0:x0 + cw]
            side = {"위": m[:margin, :], "아래": m[-margin:, :], "왼": m[:, :margin], "오른": m[:, -margin:]}
            rate = {k: round(float(v.mean()), 4) for k, v in side.items()}
            ok = max(rate.values()) <= allow
            bad += not ok
            ys, xs = np.nonzero(m)
            rows_out.append({"칸": [r + 1, c + 1], "차례": r * cols + c + 1, "파일": fn, "자리": list(box), "크기": [cw, ch],
                             "여백침범": rate, "여백통과": ok, "그림상자": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else None,
                             "그림비율": round(float(m.mean()), 4)})
    rec = {"시트": path, "크기": [W, H], "행열": [rows, cols], "칸크기": [cw, ch], "여백화소": margin, "흰문턱": thr, "허용": allow,
           "여백통과칸": rows * cols - bad, "칸수": rows * cols, "칸": rows_out, "크기바꿈": False}
    with io.open(os.path.join(out, "목록.json"), "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("그림"); ap.add_argument("행", type=int); ap.add_argument("열", type=int)
    ap.add_argument("--여백", type=int, default=8); ap.add_argument("--문턱", type=int, default=30)
    ap.add_argument("--출력"); ap.add_argument("--이름"); ap.add_argument("--허용", type=float, default=0.02)
    a = ap.parse_args()
    r = 자르기(a.그림, a.행, a.열, a.여백, a.문턱, a.출력, a.이름, a.허용)
    print(f"칸 {r['칸수']}개({r['칸크기'][0]}×{r['칸크기'][1]}, 크기 그대로) · 여백 통과 {r['여백통과칸']}/{r['칸수']} → {os.path.dirname(r['칸'][0]['파일'])}")
