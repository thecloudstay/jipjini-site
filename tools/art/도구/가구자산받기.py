# -*- coding: utf-8 -*-
r"""가구 묶음 받기 작업 줄 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 대표 「모두 적용」).

  {"작업": "실행", "파일": "가구자산받기", "인자": ["자체검사"]}                          ← 망 없이 가짜 묶음으로(수 초)
  {"작업": "실행", "파일": "가구자산받기", "인자": ["받기", "--묶음", "kaykit_furniture_bits"]}  ← 첫 묶음 점검
  {"작업": "실행", "파일": "가구자산받기", "인자": ["받기"]}                              ← 4묶음 전체(손으로 둔 zip 포함)
  {"작업": "실행", "파일": "가구자산받기", "인자": ["변환"]}                              ← fbx 만 있는 모형 → glb
  {"작업": "실행", "파일": "가구자산받기", "인자": ["대응"]}  /  ["상태"]
기록: D:\art_train\자산\가구자산기록.txt · 잠금: D:\art_train\자산\.가구자산.lock
"""
import os, runpy, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
sys.argv = [os.path.join(CODE, "furniture_assets.py")] + (sys.argv[1:] or ["받기"])
runpy.run_path(sys.argv[0], run_name="__main__")
