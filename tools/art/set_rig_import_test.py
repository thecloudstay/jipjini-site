# -*- coding: utf-8 -*-
r"""블렌더 안에서 도는 시험: 내장 BVH 가져오기로 읽은 관절 ↔ 자체 읽기 비교(2026-12-01 3D 감독).
  blender.exe -b --factory-startup --disable-autoexec -P set_rig_import_test.py -- <bvh> <칸> <출력.json> [<맵핑표.json>]
"""
import json, os, sys
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import set_rig as RG, set_rig_core as RC
a = sys.argv[sys.argv.index("--") + 1:]
mp, src = RC.load_map(a[3] if len(a) > 3 else None)
bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    r = RG.compare_import(a[0], int(a[1]), mp); mx = max(v for v in r.values()) if r and "오류" not in r else None
    out = {"파일": a[0], "칸": int(a[1]), "차(1−코사인)": r, "최대": mx, "통과": mx is not None and mx < 0.001, "선": "방향 차 1−cos < 0.001(약 2.5도)"}
except Exception as e:
    import traceback; traceback.print_exc(); out = {"통과": False, "오류": str(e)[:300]}
json.dump(out, open(a[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1); print("가져오기 시험", out.get("통과"), out.get("최대"))
