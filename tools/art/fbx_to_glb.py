# -*- coding: utf-8 -*-
"""블렌더 -b 안에서 도는 변환 — fbx 하나를 가져와 glb 로 내보냄(furniture_assets.py 「변환」이 창 없이 부름).
  blender -b --factory-startup --disable-autoexec -P fbx_to_glb.py -- <입력.fbx> <출력.glb>
받은 .blend 는 열지 않음(안에 든 스크립트가 돌 수 있어서) — fbx 가져오기만."""
import os, sys
import bpy

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
src, out = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=src)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False)
print("변환", src, "→", out, flush=True)
