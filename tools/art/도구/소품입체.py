# -*- coding: utf-8 -*-
r"""소품 3D 밑작업(1화 재제작 4단계) — 블렌더로 소품 하나씩 흰 바탕에 찍어 큐원 소품 설정표의 배치 캔버스·뼈대 지도를 만든다.

블렌더 안에서 돈다(그래픽 카드 그리기 줄을 쓰지 않음, 계산 줄):
  blender.exe -b --factory-startup -P 소품입체.py -- <목록.json> <출력폴더>
목록.json: [{"키": "desk", "모형": "자산/.../desk.glb"} 또는 {"키": "mug", "도형": "mug"}, ...]
  모형이 있으면 받은 가구 묶음(kenney 등, CC0)의 모형을 쓰고, 없으면 아래 「도형」 기본 도형으로 짠다(휴대전화·머그·시계처럼 묶음에 없는 것).
각도 셋(정면·비스듬·옆) × 내놓는 것: <키>_<각도>_색.png(회색 셀 음영 + 윤곽, 흰 바탕 = 배치 캔버스) · <키>_<각도>_깊이.png(가까울수록 밝음)
  · <키>_<각도>_윤곽.png(물체 경계·꺾인 면 윤곽, 흰 바탕 검은 선)
"""
import json, math, os, sys
import bpy
from mathutils import Vector

ART = r"D:\art_train"
ANG = {"정면": (0, 6), "비스듬": (35, 24), "옆": (90, 6)}   # (방위각, 올려보는 각) 도
RES = 1024


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_mat(ob, rgb=(0.8, 0.8, 0.8)):
    m = bpy.data.materials.new("m"); m.diffuse_color = (*rgb, 1)
    ob.data.materials.clear(); ob.data.materials.append(m)


def cyl(r, h, loc, rot=(0, 0, 0), v=32):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=v); return bpy.context.object


def box(sx, sy, sz, loc, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        m = o.modifiers.new("b", "BEVEL"); m.width = bevel; m.segments = 4
    return o


def torus(R, r, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot); return bpy.context.object


def cone(r1, r2, h, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(radius1=r1, radius2=r2, depth=h, location=loc, rotation=rot, vertices=32); return bpy.context.object


R90 = math.pi / 2


def shape(name):
    """묶음에 모형이 없는 소품의 기본 도형(크기는 미터, 앞이 -y)."""
    if name == "highlighter":
        cyl(0.012, 0.11, (0, 0, 0.012), (0, R90, 0)); cyl(0.0135, 0.035, (0.07, 0, 0.012), (0, R90, 0))
        cone(0.011, 0.004, 0.014, (-0.062, 0, 0.012), (0, -R90, 0))
    elif name == "phone":
        box(0.07, 0.012, 0.14, (0, 0, 0.07), bevel=0.012); box(0.058, 0.002, 0.10, (0, -0.0065, 0.075))
    elif name == "contract":
        for i in range(3): box(0.21, 0.002, 0.297, (0.004 * i, 0.003 * i, 0.15 + 0.003 * i), (0.05, 0, 0.02 * i))
    elif name == "keys":
        torus(0.02, 0.0025, (0, 0, 0.06), (R90, 0, 0))
        for s in (-1, 1):
            cyl(0.014, 0.004, (s * 0.022, 0, 0.03), (R90, 0, 0)); box(0.007, 0.003, 0.045, (s * 0.022, 0, -0.005))
        box(0.018, 0.002, 0.025, (0, 0, 0.088))
    elif name == "glasses":
        for s in (-1, 1): torus(0.024, 0.0025, (s * 0.03, 0, 0.03), (R90, 0, 0)); box(0.003, 0.11, 0.003, (s * 0.056, 0.055, 0.032))
        cyl(0.0025, 0.012, (0, 0, 0.038), (0, R90, 0))
    elif name == "lamp":
        cyl(0.07, 0.025, (0, 0, 0.0125)); cyl(0.012, 0.18, (0, 0, 0.1)); cyl(0.01, 0.12, (0.04, 0, 0.22), (0, 0.6, 0))
        cone(0.06, 0.025, 0.08, (0.09, 0, 0.25), (0, 2.6, 0))
    elif name == "clock":
        cyl(0.15, 0.03, (0, 0, 0.15), (R90, 0, 0)); torus(0.15, 0.018, (0, 0, 0.15), (R90, 0, 0))
        box(0.008, 0.004, 0.07, (0.03, -0.018, 0.15), (0, -R90, 0)); box(0.006, 0.004, 0.11, (0, -0.02, 0.2))
    elif name == "sign":
        box(1.5, 0.06, 0.5, (0, 0, 0.25), bevel=0.03); cyl(0.07, 0.02, (0.6, -0.035, 0.25), (R90, 0, 0))
    elif name == "railing":
        tilt = math.radians(12)
        box(0.05, 0.05, 1.0, (-0.6, 0, 0.5)); box(0.05, 0.05, 1.0, (0.6 + 0.1, 0, 0.49), (0, tilt, 0))
        box(1.35, 0.06, 0.05, (0.05, 0, 0.98), (0, -0.06, 0))
        for i in range(5): box(0.03, 0.03, 0.9, (-0.4 + i * 0.22, 0, 0.47), (0, i * 0.02, 0))
    elif name == "tablecloth_table":
        box(1.4, 0.85, 0.05, (0, 0, 0.72)); box(1.5, 0.95, 0.02, (0, 0, 0.755), bevel=0.01)
        for sx, sy in ((1, 1), (1, -1), (-1, 1), (-1, -1)): box(0.05, 0.05, 0.7, (sx * 0.62, sy * 0.36, 0.35))
        for s in (1, -1): box(1.5, 0.01, 0.18, (0, s * 0.475, 0.67)); box(0.01, 0.95, 0.18, (s * 0.75, 0, 0.67))
    elif name == "drawers":
        box(0.8, 0.45, 1.0, (0, 0, 0.55), bevel=0.01)
        for i in range(4): box(0.72, 0.02, 0.2, (0, -0.23, 0.2 + i * 0.235)); cyl(0.02, 0.03, (0, -0.25, 0.2 + i * 0.235), (R90, 0, 0))
        for sx in (-1, 1): box(0.06, 0.06, 0.08, (sx * 0.35, 0, 0.04))
    elif name == "crt_tv":
        box(0.6, 0.5, 0.48, (0, 0, 0.24), bevel=0.03); box(0.42, 0.02, 0.34, (-0.05, -0.25, 0.26), bevel=0.04)
        for z in (0.33, 0.22): cyl(0.025, 0.03, (0.23, -0.26, z), (R90, 0, 0))
    elif name == "tape_measure":
        box(0.07, 0.035, 0.07, (0, 0, 0.035), bevel=0.012); box(0.09, 0.025, 0.002, (0.08, 0, 0.004)); box(0.004, 0.027, 0.012, (0.125, 0, 0.008))
    elif name == "mug":
        cyl(0.045, 0.1, (0, 0, 0.05)); torus(0.028, 0.008, (0.055, 0, 0.05), (R90, 0, 0))
    elif name == "box_stack":
        box(0.55, 0.4, 0.4, (0, 0, 0.2)); box(0.45, 0.35, 0.32, (0.02, 0, 0.56), (0, 0, 0.1)); box(0.35, 0.28, 0.25, (-0.02, 0, 0.845), (0, 0, -0.08))
    elif name == "bedding":
        cyl(0.22, 0.9, (0, 0, 0.22), (0, R90, 0))
        for x in (-0.25, 0.25): torus(0.225, 0.012, (x, 0, 0.22), (0, R90, 0))
    else: raise ValueError("모르는 도형 " + name)


def load(spec):
    if spec.get("모형"):
        p = os.path.join(ART, spec["모형"].replace("/", os.sep))
        bpy.ops.import_scene.gltf(filepath=p)
        if spec.get("겹침"):   # 같은 모형을 쌓기(이삿짐 상자 더미)
            base = [o for o in bpy.context.scene.objects if o.type == "MESH"]
            for k, (dx, dz, rz, sc) in enumerate(spec["겹침"]):
                for o in base:
                    c = o.copy(); c.data = o.data.copy(); bpy.context.collection.objects.link(c)
                    c.location = o.location + Vector((dx, 0, dz)); c.rotation_euler.z += rz; c.scale = c.scale * sc
    else: shape(spec["도형"])
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in obs:
        add_mat(o)
    return obs


def bounds(obs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def setup(out_png, mode):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x = sc.render.resolution_y = RES
    sc.render.film_transparent = False
    sh = sc.display.shading
    sc.display.shading.light = "STUDIO"; sh.color_type = "MATERIAL"
    sh.show_object_outline = mode == "색"; sh.object_outline_color = (0.12, 0.08, 0.06)
    sh.show_cavity = mode == "색"; sh.cavity_type = "WORLD"
    if not sc.world: sc.world = bpy.data.worlds.new("w")
    sc.world.color = (1, 1, 1)
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = out_png


def render_all(spec, out):
    clear(); obs = load(spec)
    lo, hi = bounds(obs); c = (lo + hi) / 2; r = (hi - lo).length / 2
    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new("c"); cam_d.type = "ORTHO"; cam_d.ortho_scale = r * 2 / 0.62   # 물체 지름이 화면의 약 62%
    cam = bpy.data.objects.new("c", cam_d); sc.collection.objects.link(cam); sc.camera = cam
    for nm, (az, el) in ANG.items():
        a, e = math.radians(az), math.radians(el); D = r * 6
        cam.location = c + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * D
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.clip_start = D - r * 1.5; cam_d.clip_end = D + r * 1.5
        base = os.path.join(out, f"{spec['키']}_{nm}")
        # 색(회색 셀 음영 + 윤곽)
        setup(base + "_색.png", "색"); sc.use_nodes = False; bpy.ops.render.render(write_still=True)
        # 깊이: Z 패스를 [D-r, D+r] → [1, 0]
        setup(base + "_깊이_tmp.png", "깊이"); sc.view_layers[0].use_pass_z = True; sc.use_nodes = True
        nt = sc.node_tree; nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers"); mr = nt.nodes.new("CompositorNodeMapRange")
        mr.inputs[1].default_value = D - r; mr.inputs[2].default_value = D + r; mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.0; mr.use_clamp = True
        co = nt.nodes.new("CompositorNodeComposite")
        nt.links.new(rl.outputs["Depth"], mr.inputs[0]); nt.links.new(mr.outputs[0], co.inputs[0])
        sc.render.image_settings.color_mode = "BW"; sc.render.filepath = base + "_깊이.png"
        bpy.ops.render.render(write_still=True)
        sc.render.image_settings.color_mode = "RGB"; sc.use_nodes = False
        print("찍음", spec["키"], nm, flush=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    L = json.load(open(a[0], encoding="utf-8")); out = a[1]; os.makedirs(out, exist_ok=True)
    for s in L:
        try: render_all(s, out)
        except Exception as e: print("실패", s.get("키"), e, flush=True)
