# -*- coding: utf-8 -*-
r"""세트 짓기·찍기 — 블렌더 안에서 도는 쪽(2026-12-01 무대 감독). set_build.py 「찍기」가 창 없이 부른다.

  blender.exe -b --factory-startup --disable-autoexec -P set_blender.py -- <세트.json> <촬영.json> <출력 폴더> [<자산 대장.json>]

세트.json(art/세트/<화>_<장소>.json)의 방·붙박이·살림·소품·차량·간판·행인 상자를 짓고(자산 대장에서 이름이 맞는 공개 자산이 있으면
그 모형을 상자 크기에 맞춰 넣고, 없으면 같은 크기 상자·직접 만든 차·나무), 촬영.json 의 카메라마다 세 번 찍는다.
  <id>_색.png     셀 그림자 두 단(밝은 면·그늘 면) 평면색 — 90년대 배경의 「밑색」 역할. 실내 조명 + 해 방향은 촬영.json 「빛」
  <id>_깊이.png   16비트 회색, 값 = min(1, 0.5 / 카메라 거리) — set_build 가 정규화
  <id>_식별.png   물체마다 다른 평면색(앤티에일리어싱 없음) — set_build 가 윤곽·가림 판정에 씀. 색표는 <id>_식별표.json
  세트.blend      지은 세트(사람이 열어 손볼 수 있게 — 다음부터는 이 파일을 열어 카메라만 바꿔 찍어도 됨)
블렌더 4.2 장기지원판 기준. 받은 자산은 「가져오기」만 함(.blend 자산은 열지 않음 — 안에 든 스크립트가 돌 수 있어서).
"""
import json, math, os, sys

import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import set_shapes as SH   # 형태 조각·창틀·문짝·창밖 판(scene3d 미리 보기와 같은 모양)
from mathutils import Vector, Quaternion, Euler

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# 상자 종류 → 기본 색(세트 파일에 「색」이 없을 때). 90년대 배경 색표에 가까운 탁한 색.
KIND_COL = {"벽": (226, 214, 186), "바닥": (200, 164, 108), "천장": (236, 232, 220), "문": (150, 96, 70), "창": (120, 150, 176),
            "길": (120, 126, 136), "인도": (190, 188, 180), "하늘": (178, 206, 226)}
DEF_COL = (196, 188, 170)


def log(*a): print("[세트]", *a, flush=True)


def lin(c):
    """0~255 sRGB → 블렌더 선형 색."""
    def f(v):
        v = v / 255.0; return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


# ───────────────────────── 재질 ─────────────────────────
_MATS = {}

def cel_mat(col, shade=0.70):
    """셀 그림자 두 단: 확산 빛 → 빛 세기(ShaderToRGB) → 계단(CONSTANT) → 밑색 × (그늘 shade | 밝음 1) → 발광. EEVEE 전용."""
    key = (tuple(int(x) for x in col[:3]), shade)
    if key in _MATS: return _MATS[key]
    m = bpy.data.materials.new(f"셀_{key[0][0]}_{key[0][1]}_{key[0][2]}"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    dif = nt.nodes.new("ShaderNodeBsdfDiffuse"); dif.inputs["Color"].default_value = (1, 1, 1, 1)
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
    e0, e1 = ramp.color_ramp.elements[0], ramp.color_ramp.elements[1]
    e0.position = 0.0; e0.color = (shade, shade, shade, 1); e1.position = 0.18; e1.color = (1, 1, 1, 1)
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.blend_type = "MULTIPLY"; mix.inputs["Fac"].default_value = 1.0
    mix.inputs["Color1"].default_value = lin(col)
    emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(dif.outputs["BSDF"], s2r.inputs["Shader"]); nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs["Color2"]); nt.links.new(mix.outputs["Color"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    _MATS[key] = m; return m


def depth_mat():
    """발광 = min(1, 0.5 / 카메라까지 거리)."""
    m = bpy.data.materials.new("깊이"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); cam = nt.nodes.new("ShaderNodeCameraData")
    div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[0].default_value = 0.5
    mn = nt.nodes.new("ShaderNodeMath"); mn.operation = "MINIMUM"; mn.inputs[1].default_value = 1.0
    emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(cam.outputs["View Distance"], div.inputs[1]); nt.links.new(div.outputs[0], mn.inputs[0])
    nt.links.new(mn.outputs[0], emi.inputs["Color"]); nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return m


def id_mat():
    """발광 = 물체 색(obj.color) — 물체마다 식별색을 obj.color 에 넣어 둠."""
    m = bpy.data.materials.new("식별"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); oi = nt.nodes.new("ShaderNodeObjectInfo"); emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(oi.outputs["Color"], emi.inputs["Color"]); nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return m


# ───────────────────────── 물체 ─────────────────────────
OBJS = []   # (물체, 이름, 종류, 묶음) — 식별표용

def _register(o, name, kind, group):
    OBJS.append((o, name, kind, group))
    for ch in o.children_recursive if hasattr(o, "children_recursive") else []:
        OBJS.append((ch, name, kind, group))


def box(name, ctr, size, col, rot_deg=0.0, kind="가구", group="세트"):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=ctr)
    o = bpy.context.active_object; o.name = name; o.scale = (max(size[0], 0.005), max(size[1], 0.005), max(size[2], 0.005))
    o.rotation_euler = Euler((0, 0, math.radians(-rot_deg)))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(cel_mat(col)); _register(o, name, kind, group); return o


def cyl(name, ctr, r, h, col, axis="z", kind="가구", group="세트"):
    rot = (0, 0, 0) if axis == "z" else ((0, math.pi / 2, 0) if axis == "x" else (math.pi / 2, 0, 0))
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=ctr, rotation=rot, vertices=20)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(cel_mat(col)); _register(o, name, kind, group); return o


def ball(name, ctr, r, col, kind="나무", group="세트"):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, location=ctr, subdivisions=2)
    o = bpy.context.active_object; o.name = name; o.data.materials.append(cel_mat(col)); _register(o, name, kind, group); return o


def car(name, xy, length, width, col, dir_deg=0.0, kind="차량"):
    """직접 만든 차(몸통·지붕·바퀴 4) — 공개 차 자산이 없어도 세트에 넣을 수 있게. 길이 방향 = 방향(도, 북 0·동 90)."""
    a = math.radians(dir_deg); fx, fy = math.sin(a), math.cos(a); rx, ry = math.cos(a), -math.sin(a)
    x, y = xy; h0 = 0.22
    body = box(name, (x, y, h0 + 0.36), (width, length, 0.72), col, dir_deg, kind, "차량")
    cab = box(name + "_지붕", (x - fx * 0.15 * length, y - fy * 0.15 * length, h0 + 0.72 + 0.3), (width * 0.9, length * 0.52, 0.6),
              tuple(min(255, int(c * 1.05)) for c in col), dir_deg, kind, "차량")
    glass = box(name + "_유리", (x - fx * 0.15 * length, y - fy * 0.15 * length, h0 + 0.72 + 0.32), (width * 0.92, length * 0.48, 0.42),
                (120, 146, 168), dir_deg, kind, "차량")
    for s1 in (-1, 1):
        for s2 in (-1, 1):
            cx = x + fx * s1 * length * 0.32 + rx * s2 * width * 0.5; cy = y + fy * s1 * length * 0.32 + ry * s2 * width * 0.5
            w = cyl(name + "_바퀴", (cx, cy, 0.3), 0.3, 0.2, (46, 46, 50), "x", kind, "차량")
            w.rotation_euler = Euler((0, math.pi / 2, -a));
    return body


def tree(name, xy, h, col_trunk=(110, 86, 62), col_leaf=(112, 150, 92)):
    cyl(name + "_줄기", (xy[0], xy[1], h * 0.3), 0.14, h * 0.6, col_trunk, "z", "나무")
    ball(name + "_잎", (xy[0], xy[1], h * 0.72), h * 0.32, col_leaf)


# ───────────────────────── 자산 ─────────────────────────
def asset_index(ledger_path):
    """자산 대장(asset_fetch 대장 — 「자산」 목록에 묶음별 폴더·부품) → [(소문자 파일 이름, 전체 경로, 묶음 id)]. glb·gltf·obj 만(가져오기 전용)."""
    out = []
    if not (ledger_path and os.path.exists(ledger_path)): return out
    root = os.path.dirname(ledger_path)
    try: led = json.load(open(ledger_path, encoding="utf-8"))
    except Exception as e: log("자산 대장 못 읽음", e); return out
    for r in led.get("자산") or []:
        if r.get("종류") != "묶음": continue
        if r.get("이용조건") not in (None, "CC0 1.0", "CC0") and "CC0" not in str(r.get("이용조건")): continue   # 세트에는 CC0 만
        for f in r.get("부품") or []:
            if f.lower().endswith((".glb", ".gltf", ".obj")):
                out.append((os.path.basename(f).lower(), os.path.join(root, r.get("폴더", ""), f), r.get("id")))
    return out


def find_asset(idx, words, packs=None):
    for w in words or []:
        w = w.lower()
        for nm, p, pid in idx:
            if packs and pid not in packs: continue
            if w in nm and os.path.exists(p): return p, pid
    return None, None


def import_fit(path, name, ctr_bottom, size, rot_deg, col, kind, group):
    """모형을 가져와 상자 크기(가로·세로·높이)에 맞춰 늘이고 바닥을 ctr_bottom 높이에. 재질은 셀 평면색 하나로 덮음(그림체 통일)."""
    before = set(bpy.data.objects)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"): bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj": bpy.ops.wm.obj_import(filepath=path)
    new = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    if not new: return None
    bpy.ops.object.select_all(action="DESELECT")
    for o in new: o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1: bpy.ops.object.join()
    o = bpy.context.active_object; o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    xs = [v.co.x for v in o.data.vertices]; ys = [v.co.y for v in o.data.vertices]; zs = [v.co.z for v in o.data.vertices]
    dx, dy, dz = max(xs) - min(xs) or 1e-3, max(ys) - min(ys) or 1e-3, max(zs) - min(zs) or 1e-3
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    for v in o.data.vertices:
        v.co.x = (v.co.x - cx) / dx * size[0]; v.co.y = (v.co.y - cy) / dy * size[1]; v.co.z = (v.co.z - min(zs)) / dz * size[2]
    o.location = ctr_bottom; o.rotation_euler = Euler((0, 0, math.radians(-rot_deg)))
    o.data.materials.clear(); o.data.materials.append(cel_mat(col))
    _register(o, name, kind, group); return o


# ───────────────────────── 방 ─────────────────────────
def wall_with_holes(name, wall, room, holes, col, t=0.1):
    """벽 하나를 구멍(문·창) 둘레 조각 상자로. holes: [(가운데, 폭, 아래, 높이)] (벽 따라 재는 자리)."""
    RW, RD, RH = room["가로"], room["세로"], room["높이"]
    L = RW if wall in ("남", "북") else RD
    def put(a0, a1, z0, z1):
        if a1 - a0 < 0.01 or z1 - z0 < 0.01: return
        a = (a0 + a1) / 2; za = (z0 + z1) / 2
        if wall == "남": c, s = (a, -t / 2, za), (a1 - a0, t, z1 - z0)
        elif wall == "북": c, s = (a, RD + t / 2, za), (a1 - a0, t, z1 - z0)
        elif wall == "서": c, s = (-t / 2, a, za), (t, a1 - a0, z1 - z0)
        else: c, s = (RW + t / 2, a, za), (t, a1 - a0, z1 - z0)
        o = box(name, c, s, col, 0, "벽", "벽:" + wall); o["벽"] = wall
    hs = sorted(holes); x = 0.0
    for (c, w, z0, h) in hs:
        a0, a1 = max(0.0, c - w / 2), min(L, c + w / 2)
        put(x, a0, 0, RH); put(a0, a1, 0, z0); put(a0, a1, z0 + h, RH); x = a1
    put(x, L, 0, RH)


def build_room(S):
    room = S["방"]; mat = S.get("재질") or {}
    wcol = (mat.get("벽") or {}).get("색값") or KIND_COL["벽"]; fcol = (mat.get("바닥") or {}).get("색값") or KIND_COL["바닥"]
    RW, RD, RH = room["가로"], room["세로"], room["높이"]
    if room.get("야외"):
        box("길", (RW / 2, RD / 2, -0.05), (RW * 8, RD * 8, 0.1), fcol, 0, "바닥", "바닥")
        return
    box("바닥", (RW / 2, RD / 2, -0.05), (RW, RD, 0.1), fcol, 0, "바닥", "바닥")
    o = box("천장", (RW / 2, RD / 2, RH + 0.05), (RW, RD, 0.1), KIND_COL["천장"], 0, "천장", "천장"); o["벽"] = "천장"
    holes = {w: [] for w in ("남", "북", "서", "동")}
    for d in S.get("문") or []: holes[d["벽"]].append((float(d["자리"]), float(d.get("폭", 0.9)), 0.0, 2.05))
    for w in S.get("창") or []: holes[w["벽"]].append((float(w["자리"]), float(w.get("폭", 1.2)), float(w.get("아래", 0.9)), float(w.get("높이", 1.1))))
    for wall in holes: wall_with_holes("벽_" + wall, wall, room, holes[wall], wcol)
    # 문짝·문틀·창틀·창턱(벽·천장은 위에서 지음) + 창밖 판(세트 창 바깥에 실제로 세운 건물 줄·땅 — 2026-12-01 세트 규칙 다)
    for i, b in enumerate(SH.shell(S)):
        if b["종류"] in ("벽", "천장"): continue
        o = box(f"껍데기_{b['종류']}_{i}", (b["자리"][0], b["자리"][1], b["바닥"] + b["크기"][2] / 2), b["크기"], b["색"], 0, b["종류"], "벽:" + b["_벽"]); o["벽"] = b["_벽"]
    outs = SH.outside(S, TIME[0])
    for i, b in enumerate(outs):
        box(f"창밖_{b['종류']}_{i}", (b["자리"][0], b["자리"][1], b["바닥"] + b["크기"][2] / 2), b["크기"], b["색"], 0, "창밖", "창밖")
    for w in ([] if outs else (S.get("창") or [])):   # 창밖 판이 없을 때만 예전 하늘 판
        c = float(w["자리"]); z = float(w.get("아래", 0.9)) + float(w.get("높이", 1.1)) / 2
        pos = {"북": (c, RD + 1.5, z), "남": (c, -1.5, z), "서": (-1.5, c, z), "동": (RW + 1.5, c, z)}[w["벽"]]
        sz = (6, 0.05, 6) if w["벽"] in ("남", "북") else (0.05, 6, 6)
        o = box("창밖", pos, sz, KIND_COL["하늘"], 0, "하늘", "벽:" + w["벽"]); o["벽"] = w["벽"]


ASSET_PACKS = None
TIME = ["낮"]

def build_items(S, idx):
    n_asset = 0
    for grp in ("붙박이", "살림", "소품", "간판", "차량", "차량조각", "나무"):
        for i, it in enumerate(S.get(grp) or []):
            k = it.get("종류", grp); xy = it["자리"]; sz = (list(it.get("크기") or [0.5, 0.5, 0.5]) + [0.5])[:3]
            z0 = float(it.get("바닥", 0.0)); rot = float(it.get("방향", 0.0)); col = it.get("색") or DEF_COL
            name = f"{grp}_{k}_{i}"
            if grp == "차량" and not it.get("상자"):
                car(name, xy, sz[1], sz[0], col, rot); continue
            if grp == "나무" or it.get("나무"):
                tree(name, xy, sz[2]); continue
            p, pid = find_asset(idx, it.get("자산찾는말"), it.get("자산묶음")) if idx else (None, None)
            o = import_fit(p, name, (xy[0], xy[1], z0), sz, rot, col, k, grp) if p else None
            if o is None:
                parts = SH.parts_of(it, S, SH.tables_of(S))   # 자산이 없으면 형태 조각(다리·문짝·손잡이) — 상자 금지
                if parts:
                    for b in parts: box(name + "_" + b["종류"], (b["자리"][0], b["자리"][1], b["바닥"] + b["크기"][2] / 2), b["크기"], b["색"], b["방향"], k, grp)
                else: box(name, (xy[0], xy[1], z0 + sz[2] / 2), sz, col, rot, k, grp)
            else: n_asset += 1; o["자산"] = f"{pid}:{os.path.basename(p)}"
    return n_asset


# ───────────────────────── 빛·카메라·찍기 ─────────────────────────
def setup_world(S, light):
    sc = bpy.context.scene
    eng = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
    sc.render.engine = eng
    try: sc.eevee.taa_render_samples = 1
    except Exception: pass
    sc.render.filter_size = 0.0
    sc.render.dither_intensity = 0.0   # 기본 1.0 — 8비트 출력에 소음을 얹고, 깊이(값이 작은 16비트 그림)에선 윤곽이 온 화면에 터짐
    sc.render.use_compositing = False; sc.render.use_sequencer = False
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"
    sc.render.film_transparent = False
    w = sc.world or bpy.data.worlds.new("세계"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background"); bg.inputs["Color"].default_value = lin(light.get("하늘색", KIND_COL["하늘"])); bg.inputs["Strength"].default_value = float(light.get("주변", 0.6))
    az, el = math.radians(float(light.get("해방위", 200))), math.radians(float(light.get("해높이", 45)))
    sun = bpy.data.lights.new("해", "SUN"); sun.energy = float(light.get("해세기", 3.0)); sun.angle = 0.0
    so = bpy.data.objects.new("해", sun); bpy.context.collection.objects.link(so)
    d = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    so.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    if not S["방"].get("야외"):   # 실내: 천장 형광등 한 장
        RW, RD, RH = S["방"]["가로"], S["방"]["세로"], S["방"]["높이"]
        ar = bpy.data.lights.new("형광등", "AREA"); ar.energy = float(light.get("실내등", 120)); ar.size = 1.2
        ao = bpy.data.objects.new("형광등", ar); bpy.context.collection.objects.link(ao); ao.location = (RW / 2, RD / 2, RH - 0.05)


def place_camera(c):
    cam = bpy.data.objects.get("촬영기")
    if cam is None:
        cd = bpy.data.cameras.new("촬영기"); cam = bpy.data.objects.new("촬영기", cd); bpy.context.collection.objects.link(cam)
    C = Vector(c["자리"]); L = Vector(c["보는점"]); f = (L - C).normalized()
    q = f.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(float(c.get("기울기") or 0.0)))   # scene3d 기울기와 같은 부호(오른 축이 위 축 쪽으로)
    cam.location = C; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q
    cam.data.sensor_fit = "VERTICAL"; cam.data.angle_y = math.radians(float(c["세로화각"])); cam.data.clip_start = 0.05; cam.data.clip_end = 2000
    sc = bpy.context.scene; sc.camera = cam
    W, H = c.get("화면") or [1152, 864]; sc.render.resolution_x, sc.render.resolution_y = int(W), int(H); sc.render.resolution_percentage = 100
    return cam


def cut_walls(S, C):
    """카메라가 방 밖이면 그쪽 벽(과 그 벽 창밖 판)을 찍을 때만 숨김 — scene3d 와 같은 「벽 하나 잘라 냄」."""
    room = S["방"]
    if room.get("야외"): return
    RW, RD, RH = room["가로"], room["세로"], room["높이"]
    off = {"서": C[0] < 0.0, "동": C[0] > RW, "남": C[1] < 0.0, "북": C[1] > RD, "천장": C[2] > RH - 0.02}
    for o in bpy.data.objects:
        w = o.get("벽") if hasattr(o, "get") else None
        if w: o.hide_render = bool(off.get(w))


def id_color(i):
    return ((i * 67) % 233 + 16, (i * 151) % 229 + 20, (i * 97) % 241 + 10)


def render(path, depth16=False):
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "BW" if depth16 else "RGB"
    sc.render.image_settings.color_depth = "16" if depth16 else "8"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def swap_all(mat):
    """모든 물체의 재질 칸을 mat 하나로 바꿈(재질 없는 물체는 칸을 더함). 되돌릴 표를 돌려줌.
    material_override 는 4.2 에서 식별 그림이 색 그림과 같게 나온 사례가 있어(원인 미확정) 쓰지 않고, 재질을 직접 갈아 끼운다."""
    saved, added = [], []
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE", "SURFACE", "FONT", "META") or getattr(o, "data", None) is None: continue
        if not o.material_slots:
            try: o.data.materials.append(mat); added.append(o)
            except Exception: pass
            continue
        for sl in o.material_slots:
            saved.append((sl, sl.material)); sl.material = mat
    bpy.context.view_layer.update()
    return saved, added


def swap_back(tab):
    saved, added = tab
    for sl, m in reversed(saved): sl.material = m
    for o in added:
        try: o.data.materials.clear()
        except Exception: pass
    bpy.context.view_layer.update()


def read_png(path):
    """검사용: 그림을 비색(그대로) 값으로 읽어 (너비, 높이, 값 배열[0~1, 한 채널]) — 블렌더 안 numpy 사용."""
    import numpy as np
    im = bpy.data.images.load(path); im.colorspace_settings.name = "Non-Color"
    w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
    bpy.data.images.remove(im); return w, h, px.reshape(-1, 4)[:, 0]


def file_hash(path):
    import hashlib
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def main():
    if len(ARGV) < 3: log("인자: <세트.json> <촬영.json> <출력 폴더> [<자산 대장.json>]"); return 2
    S = json.load(open(ARGV[0], encoding="utf-8")); J = json.load(open(ARGV[1], encoding="utf-8")); out = ARGV[2]
    os.makedirs(out, exist_ok=True)
    idx = asset_index(ARGV[3] if len(ARGV) > 3 else None); log(f"자산 후보 {len(idx)}개(CC0)")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    TIME[0] = J.get("시간대") or "낮"
    build_room(S); n_asset = build_items(S, idx)
    setup_world(S, J.get("빛") or {})
    # 식별색
    table = []
    for i, (o, name, kind, grp) in enumerate(OBJS, 1):
        c = id_color(i); o.color = (c[0] / 255, c[1] / 255, c[2] / 255, 1.0); table.append({"색": list(c), "이름": name, "종류": kind, "묶음": grp})
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "세트.blend"))
    dm, im = depth_mat(), id_mat(); vl = bpy.context.view_layer; vl.material_override = None
    rec, checks = [], {}
    for c in J["카메라"]:
        cid = c["id"]; place_camera(c); cut_walls(S, c["자리"])
        pc, pd, pi = (os.path.join(out, f"{cid}_{k}.png") for k in ("색", "깊이", "식별"))
        render(pc)
        bg = bpy.context.scene.world.node_tree.nodes.get("Background"); st = bg.inputs["Strength"].default_value; bg.inputs["Strength"].default_value = 0.0   # 하늘은 깊이 0·식별 검정
        tab = swap_all(dm); render(pd, depth16=True); swap_back(tab)
        tab = swap_all(im); render(pi); swap_back(tab)
        bg.inputs["Strength"].default_value = st
        # 제작 중 점검: 식별이 색과 같으면(패스 미적용) · 깊이가 한 값이거나 소음이면 바로 멈춤
        w, h, dv = read_png(pd)
        import numpy as np
        nz = dv[dv > 0.0005]; uniq = int(len(np.unique(np.round(dv, 4))))
        jag = float((np.abs(np.diff(dv.reshape(h, w), axis=1)) > 0.1 * np.maximum(dv.reshape(h, w)[:, 1:], 0.02)).mean())   # 이웃 화소가 10% 넘게 튀는 비율
        ck = {"식별_색과_같음": file_hash(pi) == file_hash(pc), "깊이_값종류": uniq, "깊이_튀는비율": round(jag, 4), "깊이_최대": round(float(dv.max()), 4), "깊이_맞은화소비": round(float((dv > 0.0005).mean()), 3)}
        checks[cid] = ck; log("점검", cid, ck)
        if ck["식별_색과_같음"] or uniq < 30 or jag > 0.25:
            log("실패: 식별·깊이 패스가 안 먹었다 →", cid); json.dump({"점검": checks}, open(os.path.join(out, "블렌더_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); return 3
        json.dump(table, open(os.path.join(out, f"{cid}_식별표.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(dict(c, 엔진="블렌더"), open(os.path.join(out, f"{cid}_카메라.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rec.append(cid); log("찍음", cid)
    json.dump({"점검": checks, "찍은것": rec, "물체수": len(OBJS), "자산모형": n_asset}, open(os.path.join(out, "블렌더_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("끝", len(rec), "장")
    return 0


if __name__ == "__main__":
    try: code = main()
    except Exception as e:
        import traceback; traceback.print_exc(); code = 1
    sys.exit(code)
