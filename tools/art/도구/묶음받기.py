# -*- coding: utf-8 -*-
r"""묶음 받기 작업 줄 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 대표 「판타지 묶음 지금 받아 둔다」).

  {"작업": "실행", "파일": "묶음받기", "인자": ["자체검사"]}     ← 망 없이 가짜 묶음으로 점검(수 초)
  {"작업": "실행", "파일": "묶음받기", "인자": ["전체"]}         ← 목록의 「받기」 묶음 모두(자동·쪽찾기·손으로 둔 zip·Poly Haven 60개씩)
  {"작업": "실행", "파일": "묶음받기", "인자": ["갈래", "동작"]}  ← 한 갈래만(판타지·자연·동물·생활·건물·인물·탈것·동작)
  {"작업": "실행", "파일": "묶음받기", "인자": ["묶음", "kenney_castle_kit"]}
  {"작업": "실행", "파일": "묶음받기", "인자": ["손목록"]}       ← 손으로 받기 목록만 새로
  {"작업": "실행", "파일": "묶음받기", "인자": ["상태"]}
  {"작업": "실행", "파일": "묶음받기", "인자": ["동작뽑기"]}     ← 받은 동작 묶음 → 블렌더(창 없이) → 동작 JSON
기록: 요청 처리기가 D:\art_train\요청\기록\<요청이름>.txt, 이 대본은 D:\art_train\자산창고\묶음받기기록.txt 에도 남김.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import asset_packs as AP

if __name__ == "__main__":
    a = sys.argv[1:] or ["전체"]
    w = a[0]
    if w == "자체검사": sys.exit(0 if AP.self_test() else 1)
    if w == "전체": AP.run(); sys.exit(0)
    if w == "갈래" and len(a) > 1: AP.run(group=a[1]); sys.exit(0)
    if w == "묶음" and len(a) > 1: AP.run(only=set(a[1:])); sys.exit(0)
    if w == "상태": AP.status(); sys.exit(0)
    if w == "동작뽑기": sys.exit(0 if AP.export_motions(only=set(a[1:]) or None) else 1)
    if w == "손목록": AP.write_manual_list(); sys.exit(0)
    print("모르는 인자", a, flush=True); sys.exit(2)
