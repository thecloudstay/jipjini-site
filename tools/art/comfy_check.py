# -*- coding: utf-8 -*-
"""그림 프로그램 점검 — 켜지는지(최대 10분), 영상용 노드가 읽혔는지, 켜질 때 기록 끝부분을 그대로 출력한다.
2026-11-30: GGUF 확장을 깐 뒤 다시 켰을 때 4분 안에 안 켜진 일 → 원인을 기록에서 바로 보려고. {"작업":"그림프로그램점검"}"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy
t = time.time(); print(time.strftime("%H:%M:%S"), "이미 켜져 있음" if comfy.alive() else "꺼져 있음 → 켬(최대 10분)", flush=True)
ok = comfy.start(wait=600); print(time.strftime("%H:%M:%S"), "켜짐" if ok else "안 켜짐", f"{time.time() - t:.0f}초", flush=True)
if ok:
    for n in ("UnetLoaderGGUF", "WanFirstLastFrameToVideo", "WanImageToVideo", "ModelSamplingSD3", "KSamplerAdvanced", "VAEDecodeTiled"):
        print("  노드", n, "있음" if comfy.has_node(n) else "없음", flush=True)
try:
    p = os.path.join(comfy.APP, "자동실행_기록.txt"); n = os.path.getsize(p)
    with open(p, "rb") as f:
        f.seek(max(0, n - 9000)); print("── 그림 프로그램 기록 끝부분 ──\n" + f.read().decode("utf-8", "replace"), flush=True)
except Exception as e: print("기록 읽기 실패", e, flush=True)
