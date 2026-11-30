# -*- coding: utf-8 -*-
r"""블렌더 안에서 도는 스크립트 — 공개 3D 동작 묶음(glb·fbx)의 동작마다 관절 3D 자리를 칸별로 뽑아 JSON 으로.
doll3d.py 가 이 JSON 으로 새댁 4.5등신 3D 인형을 세운다(검격·마법·활 등 동작 기록에 없는 동작).

  blender.exe -b -P anim_export.py -- <glb·fbx 파일> <출력 폴더> [칸 수]

출처(모두 CC0 — 상업 사용 자유, 출처 표시 불필요):
  Quaternius Universal Animation Library 1·2 (근접·무기 연속기·마법·파쿠르·낚시·농사 등 250개 넘음)
  KayKit Character Animations (한손·강공격·막기·회전베기·활쏘기·던지기·구르기 등)
"""
import json, os, sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC, OUT = argv[0], argv[1]; NF = int(argv[2]) if len(argv) > 2 else 12
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
if SRC.lower().endswith((".glb", ".gltf")): bpy.ops.import_scene.gltf(filepath=SRC)
else: bpy.ops.import_scene.fbx(filepath=SRC)

arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
if not arms: print("뼈대 없음", SRC); sys.exit(0)
arm = max(arms, key=lambda o: len(o.data.bones))

def side(n):
    n = n.lower()
    if n.endswith((".l", "_l", "l")) and not n.endswith(("al", "el", "ll", "ul", "ol")) or "left" in n or n.startswith(("l_", "l.")): return "L"
    if n.endswith((".r", "_r", "r")) and not n.endswith(("er", "or", "ar", "ur")) or "right" in n or n.startswith(("r_", "r.")): return "R"
    return ""

def find(keys, s="", ban=()):
    for b in arm.data.bones:
        n = b.name.lower()
        if any(k in n for k in keys) and not any(x in n for x in ban) and side(b.name) == s: return b.name
    return None

MAP = {"Neck1": find(("neck",)), "Head": find(("head",), ban=("end", "top")), "Hips": find(("hips", "pelvis", "root"))}
for s, full in (("R", "Right"), ("L", "Left")):
    MAP[full + "Arm"] = find(("upperarm", "upper_arm", "arm"), s, ban=("fore", "lower", "twist"))
    MAP[full + "ForeArm"] = find(("forearm", "lowerarm", "lower_arm"), s, ban=("twist",))
    MAP[full + "Hand"] = find(("hand", "wrist"), s, ban=("finger", "thumb", "index", "middle", "ring", "pinky"))
    MAP[full + "UpLeg"] = find(("thigh", "upleg", "upperleg", "upper_leg"), s)
    MAP[full + "Leg"] = find(("shin", "calf", "lowerleg", "lower_leg", "leg", "knee"), s, ban=("up", "upper", "thigh"))
    MAP[full + "Foot"] = find(("foot", "ankle"), s, ban=("toe",))
miss = [k for k, v in MAP.items() if not v]
print("뼈 이름 짝:", MAP, "빠짐:", miss)
if any(k in miss for k in ("Neck1", "RightArm", "LeftArm", "RightUpLeg", "LeftUpLeg")): sys.exit(0)

acts = list(bpy.data.actions)
if not arm.animation_data: arm.animation_data_create()
for act in acts:
    arm.animation_data.action = act
    f0, f1 = act.frame_range
    frames = []
    for i in range(NF):
        f = f0 + (f1 - f0) * i / max(1, NF - 1)
        bpy.context.scene.frame_set(int(round(f)))
        mw = arm.matrix_world; d = {}
        for k, bn in MAP.items():
            if not bn: continue
            pb = arm.pose.bones[bn]; p = mw @ pb.head
            d[k] = [p.x, p.z, -p.y]   # 블렌더(z 위) → 우리(y 위)
        if "Head" in d and "Neck1" in d: pass
        frames.append(d)
    name = "".join(c if c.isalnum() or c in "-_" else "_" for c in act.name)[:60]
    json.dump({"출처": os.path.basename(SRC), "동작": act.name, "칸": frames}, open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    print("뽑음", act.name, len(frames))
