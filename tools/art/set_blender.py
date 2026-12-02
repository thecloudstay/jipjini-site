# -*- coding: utf-8 -*-
r"""세트 짓기·찍기 — 블렌더 안에서 도는 쪽(2026-12-01 무대 감독). set_build.py 「찍기」가 창 없이 부른다.

  blender.exe -b --factory-startup --disable-autoexec -P set_blender.py -- <세트.json> <촬영.json> <출력 폴더> [<자산 대장.json>]

세트.json(art/세트/<화>_<장소>.json)의 방·붙박이·살림·소품·차량·간판·행인 상자를 짓고(자산 대장에서 이름이 맞는 공개 자산이 있으면
그 모형을 상자 크기에 맞춰 넣고, 없으면 같은 크기 상자·직접 만든 차·나무), 촬영.json 의 카메라마다 세 번 찍는다.
  <id>_색.png     셀 그림자 두 단(밝은 면·그늘 면) 평면색 — 90년대 배경의 「밑색」 역할. 실내 조명 + 해 방향은 촬영.json 「빛」
  <id>_깊이.png   16비트 회색, 값 = min(1, 0.5 / 카메라 거리) — set_build 가 정규화
  <id>_식별.png   물체마다 다른 평면색(앤티에일리어싱 없음) — set_build 가 윤곽·가림 판정에 씀. 색표는 <id>_식별표.json
  <id>_배우A.png  (배우 모양 파일이 있을 때) 배우 인형을 세트와 함께 찍은 부위 번호 그림 — 가구·벽은 검정으로 가려 배우 부위만 남김(보이는 부위)
  <id>_배우B.png  배우 인형만 찍은 부위 번호 그림(가림 판정의 「가려지지 않았다면」 자리). 두 그림 색: R=사람 번호+1, G=부위 번호+1, 바탕 0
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
    xs = [v.co.x for v in o.data.vertices]; ys = [v.co.y for v in o.data.vertices]
    if (max(xs) - min(xs) > max(ys) - min(ys)) != (size[0] > size[1]) and abs(size[0] - size[1]) > 0.15 * max(size[0], size[1]):
        for v in o.data.vertices: v.co.x, v.co.y = -v.co.y, v.co.x   # 2026-12-02 긴 쪽 맞춤: 모형 길이 방향이 상자와 다르면 90도 돌려 넣음(차가 옆으로 눌리지 않게)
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
    # 2026-12-02 19:55 대표 「1~3 동시 적용」 1번: 조각 차량(바퀴·차체·캐빈 상자)을 같은 소품끼리 묶어 공개 차 모형 하나로(받아 둔 모형이 있을 때만)
    VEH = (("트럭", ["truck", "delivery", "pickup"]), ("승합", ["van"]), ("오토바이", ["scooter", "motorcycle"]), ("자전거", ["bicycle", "bike"]),
           ("세단", ["sedan", "car"]), ("경차", ["hatchback", "sedan", "car"]))
    groups = {}
    for it in (S.get("차량조각") or []) + [x for x in (S.get("살림") or []) if str(x.get("_소품", "")).find("트럭") >= 0]:
        if it.get("_소품"): groups.setdefault(it["_소품"], []).append(it)
    took = set()
    for tag, parts in groups.items():
        words = next((w for k, w in VEH if k in tag), None)
        p, pid = find_asset(idx, words) if (idx and words) else (None, None)
        if not p: continue
        x0 = min(q["자리"][0] - q["크기"][0] / 2 for q in parts); x1 = max(q["자리"][0] + q["크기"][0] / 2 for q in parts)
        y0 = min(q["자리"][1] - q["크기"][1] / 2 for q in parts); y1 = max(q["자리"][1] + q["크기"][1] / 2 for q in parts)
        z0 = min(float(q.get("바닥", 0.0)) for q in parts); z1 = max(float(q.get("바닥", 0.0)) + q["크기"][2] for q in parts)
        o = import_fit(p, f"차량모형_{len(took)}", ((x0 + x1) / 2, (y0 + y1) / 2, z0), (x1 - x0, y1 - y0, z1 - z0), 0.0, parts[0].get("색") or DEF_COL, "차체", "차량조각")
        if o is not None: n_asset += 1; o["자산"] = f"{pid}:{os.path.basename(p)}"; took.update(id(q) for q in parts)
    for grp in ("붙박이", "살림", "소품", "간판", "차량", "차량조각", "나무"):
        for i, it in enumerate(S.get(grp) or []):
            if id(it) in took: continue   # 차 모형으로 바뀐 조각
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


def swap_all(mat, skip_dolls=False):
    """모든 물체의 재질 칸을 mat 하나로 바꿈(재질 없는 물체는 칸을 더함). 되돌릴 표를 돌려줌.
    material_override 는 4.2 에서 식별 그림이 색 그림과 같게 나온 사례가 있어(원인 미확정) 쓰지 않고, 재질을 직접 갈아 끼운다."""
    saved, added = [], []
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE", "SURFACE", "FONT", "META") or getattr(o, "data", None) is None: continue
        if skip_dolls and o.get("배우"): continue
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


# ───────────────────────── 배우 인형(부위 지도·가림용 — 2026-12-01) ─────────────────────────
# set_build.py 가 scene3d 인형의 덩어리(구·캡슐·상자)를 「배우_모양.json」 에 적어 두면, 각도마다 같은 덩어리를 메시로 세워
# 부위 번호 색으로 두 번 찍는다(A: 세트와 함께 · B: 인형만). 카메라는 세트 찍기와 같은 것.
DOLL_SEG, DOLL_RING = 32, 8


def doll_mat():
    """발광 = 점마다 적어 둔 「pid」 색(부위 번호 코드). 사람·부위마다 점 색만 다르게 한 메시 하나에 담는다."""
    m = bpy.data.materials.new("배우식별"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "pid"; at.attribute_type = "GEOMETRY"
    emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(at.outputs["Color"], emi.inputs["Color"]); nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return m


def _capsule(a, b, r):
    """두 점 사이 캡슐(a==b 면 구)의 점·면. 점 (고리 수 × SEG), 면 = 이웃 고리끼리 사각형. 다각형이 작아지는 만큼 반지름을 조금 키움."""
    import numpy as np
    a = np.asarray(a, float); b = np.asarray(b, float); ax = b - a; L = float(np.linalg.norm(ax))
    ax = ax / L if L > 1e-9 else np.array([0.0, 0.0, 1.0])
    t0 = np.cross(ax, [1.0, 0.0, 0.0] if abs(ax[0]) < 0.9 else [0.0, 1.0, 0.0]); t0 /= np.linalg.norm(t0); t1 = np.cross(ax, t0)
    r = r * (1.0 + (math.pi / DOLL_SEG) ** 2 / 6.0)
    ph = np.linspace(0, 2 * np.pi, DOLL_SEG, endpoint=False); ring = np.cos(ph)[:, None] * t0[None, :] + np.sin(ph)[:, None] * t1[None, :]
    th = list(np.linspace(-np.pi / 2, 0, DOLL_RING + 1)) + list(np.linspace(0, np.pi / 2, DOLL_RING + 1))
    verts = []
    for i, t in enumerate(th):
        c = a if i <= DOLL_RING else b
        verts.append(c[None, :] + r * (np.cos(t) * ring + np.sin(t) * ax[None, :]))
    V = np.concatenate(verts); nr = len(th); F = []
    for i in range(nr - 1):
        for j in range(DOLL_SEG):
            j2 = (j + 1) % DOLL_SEG
            F.append((i * DOLL_SEG + j, i * DOLL_SEG + j2, (i + 1) * DOLL_SEG + j2, (i + 1) * DOLL_SEG + j))
    return V, np.array(F, dtype=np.int64)


def _box_faces(c, ex, ey, ez, hs):
    """상자 인형의 납작한 상자 → (점, 면, 면마다 부위 이름). 앞면(+ez)=얼굴·윗면(+ey)=목·아랫면(-ey)=다리·나머지=몸통(scene3d 와 같은 규칙)."""
    import numpy as np
    c = np.asarray(c, float); ax = [np.asarray(x, float) for x in (ex, ey, ez)]; hs = [float(x) for x in hs]
    V = []; F = []; names = []
    for i in range(3):
        j, k = (i + 1) % 3, (i + 2) % 3
        for sg in (1, -1):
            nm = "얼굴" if (i == 2 and sg > 0) else "목" if (i == 1 and sg > 0) else "다리" if (i == 1 and sg < 0) else "몸통"
            o = c + ax[i] * sg * hs[i]; n0 = len(V)
            for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)): V.append(o + ax[j] * s1 * hs[j] + ax[k] * s2 * hs[k])
            F.append((n0, n0 + 1, n0 + 2, n0 + 3)); names.append(nm)
    return np.array(V), np.array(F, dtype=np.int64), names


def clear_dolls():
    for o in [o for o in bpy.data.objects if o.get("배우")]:
        d = o.data; kind = o.type; bpy.data.objects.remove(o, do_unlink=True)
        if d is not None and d.users == 0: (bpy.data.meshes if kind == "MESH" else bpy.data.armatures).remove(d)


def build_dolls(spec, dmat, skip=(), skip_who=()):
    """spec = {"사람":[{"번호":0,"모양":[[종류(0구·1캡슐),ax,ay,az,bx,by,bz,r,부위번호]...],"상자":[[중심3,ex3,ey3,ez3,반치수3,...]...]}]}
    skip = 뼈대 인형이 이미 쓴 번호 · skip_who = 뼈대 인형으로 선 사람 이름(고침 2026-12-02: 번호만 보면 두 목록 번호가 어긋날 때 엉뚱한 덩어리를 지우고 남김)."""
    import numpy as np
    n = 0
    for pr in spec.get("사람") or []:
        if int(pr["번호"]) in skip or (pr.get("누구") and pr.get("누구") in skip_who): continue
        Vs, Fs, Cs = [], [], []; off = 0; pi = int(pr["번호"])
        def put(V, F, part_per_face):
            nonlocal off
            Vs.append(V)
            Fs.append(F + off)
            # 면 단위 부위 번호 → 점 색(면마다 점을 따로 쓰는 상자는 점 4개씩, 캡슐은 한 부위 전부)
            Cs.append(part_per_face)
            off += len(V)
        for sh in pr.get("모양") or []:
            kd, a, b, r, part = sh[0], sh[1:4], sh[4:7], sh[7], int(sh[8])
            V, F = _capsule(a, b if kd == 1 else a, r)
            put(V, F, np.full(len(V), part, np.int64))
        for bx in pr.get("상자") or []:
            c, ex, ey, ez, hs = bx[0:3], bx[3:6], bx[6:9], bx[9:12], bx[12:15]
            V, F, names = _box_faces(c, ex, ey, ez, hs)
            pc = np.zeros(len(V), np.int64)
            for fi, nm in enumerate(names): pc[fi * 4:(fi + 1) * 4] = DOLL_PID[nm]
            put(V, F, pc)
        if not Vs: continue
        V = np.concatenate(Vs); F = np.concatenate(Fs); P = np.concatenate(Cs)
        me = bpy.data.meshes.new(f"배우_{pi}"); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
        at = me.color_attributes.new("pid", "FLOAT_COLOR", "POINT")
        rr = lin((pi + 1, 0, 0))[0]; col = np.zeros((len(V), 4), np.float32); col[:, 3] = 1.0; col[:, 0] = rr
        gl = np.array([lin((0, g + 1, 0))[1] for g in range(256)], np.float32); col[:, 1] = gl[P]
        at.data.foreach_set("color", col.reshape(-1))
        o = bpy.data.objects.new(f"배우_{pi}", me); bpy.context.collection.objects.link(o); o["배우"] = 1
        o.data.materials.append(dmat); n += 1
    return n


DOLLS = {}      # 각도 id → 배우 모양
DOLL_PID = {}   # 부위 이름 → 번호(배우_모양.json 의 「부위번호」 표에서 채움)
RIGS = {}       # 각도 id → 뼈대 인형 계획(배우_뼈대.json, 2026-12-01 3D 감독) — 있으면 덩어리 인형 대신 뼈대 인형을 세움
RIG_ENV = {"맵핑": None, "bvh폴더": None, "mats": None, "depth": None}


def doll_passes(spec, out, cid, dmat):
    """A: 세트(검정)와 함께 · B: 인형만 · (뼈대 인형이면) C: 뼈 색 모음. 하늘·바탕 검정. 돌려주는 값 = (걸린 초, 사람 수, 뼈대 잰 값 또는 None)."""
    import time
    t0 = time.time(); sc = bpy.context.scene
    bg = sc.world.node_tree.nodes.get("Background"); st = bg.inputs["Strength"].default_value; bg.inputs["Strength"].default_value = 0.0
    n = 0; rigged = []; meas = None; rig = RIGS.get(cid)
    try:
        if rig:
            try:
                import set_rig as RG
                if RIG_ENV["mats"] is None: RIG_ENV["mats"] = RG.make_mats()
                rigged = RG.build_people(dict(rig, _맵핑=RIG_ENV["맵핑"]), RIG_ENV["mats"], RIG_ENV["bvh폴더"]); n += len(rigged)
                meas = {"사람": [m for _, _, m in rigged], "경고": rig.get("경고") or []}
            except Exception as e:
                import traceback; traceback.print_exc(); log("뼈대 인형 실패 → 덩어리 인형으로", str(e)[:160]); clear_dolls(); rigged = []; n = 0
                meas = {"뼈대실패": str(e)[:300]}
        skip = {int(m["번호"]) for _, _, m in rigged} if rigged else set()
        skip_who = {m.get("누구") for _, _, m in rigged if m.get("누구")} if rigged else set()
        if spec and rigged and rig.get("배치컷"):   # 고침 2026-12-02: 배치(콘티) 컷이면 콘티 인물 밖의 덩어리 인형은 세우지 않음(03-6 세 번째 인형)
            spec = dict(spec, 사람=[p for p in spec.get("사람") or [] if p.get("누구") in set(rig.get("콘티인물") or [])])
        if spec: n += build_dolls(spec, dmat, skip, skip_who)
        if n:
            blk = bpy.data.materials.get("검정") or bpy.data.materials.new("검정")
            blk.use_nodes = True; nt = blk.node_tree; nt.nodes.clear()
            o_ = nt.nodes.new("ShaderNodeOutputMaterial"); e_ = nt.nodes.new("ShaderNodeEmission"); e_.inputs["Color"].default_value = (0, 0, 0, 1)
            nt.links.new(e_.outputs["Emission"], o_.inputs["Surface"])
            tab = swap_all(blk, skip_dolls=True); render(os.path.join(out, f"{cid}_배우A.png")); swap_back(tab)
            hid = [(o, o.hide_render) for o in bpy.data.objects if not o.get("배우")]
            for o, _ in hid: o.hide_render = True
            render(os.path.join(out, f"{cid}_배우B.png"))
            if rigged:   # 뼈 색 모음: 같은 인형만, 재질을 뼈 번호 색으로
                import set_rig as RG
                RG.set_bone_pass(rigged, True, RIG_ENV["mats"]); render(os.path.join(out, f"{cid}_배우뼈.png")); RG.set_bone_pass(rigged, False, RIG_ENV["mats"])
            if rigged:   # 인형만의 깊이(16비트) — 뼈 색 모음(C)·부위(B)와 같은 카메라. 윤곽은 set_build.post 가 B·깊이로 냄
                import set_rig as RG
                dmat2 = RIG_ENV.get("depth") or RG.depth_pass_material(); RIG_ENV["depth"] = dmat2
                for ao_, mo_, _ in rigged: mo_.material_slots[0].material = dmat2
                render(os.path.join(out, f"{cid}_배우깊이.png"), depth16=True)
                for ao_, mo_, _ in rigged: mo_.material_slots[0].material = RIG_ENV["mats"]["pid"]
            for o, h in hid: o.hide_render = h
    finally:
        clear_dolls(); bg.inputs["Strength"].default_value = st
    return round(time.time() - t0, 2), n, meas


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
    n_hinge = 0
    if S.get("움직이는소품"):
        try:
            import set_rig as RG; n_hinge = RG.build_hinges(S, cel_mat, _register); log("움직이는 소품", n_hinge, "개(경첩)")
        except Exception as e: import traceback; traceback.print_exc(); log("움직이는 소품 못 지음", str(e)[:160])
    setup_world(S, J.get("빛") or {})
    # 식별색
    table = []
    for i, (o, name, kind, grp) in enumerate(OBJS, 1):
        c = id_color(i); o.color = (c[0] / 255, c[1] / 255, c[2] / 255, 1.0); table.append({"색": list(c), "이름": name, "종류": kind, "묶음": grp})
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "세트.blend"))
    DOLLS.clear(); dmat = None
    sp = os.path.join(out, "배우_모양.json")
    if os.path.exists(sp):
        try:
            js = json.load(open(sp, encoding="utf-8")); DOLL_PID.update(js.get("부위번호") or {}); DOLLS.update(js.get("각도") or {}); dmat = doll_mat(); log("배우 모양", len(DOLLS), "각도")
        except Exception as e: log("배우 모양 못 읽음", e)
    RIGS.clear(); rp = os.path.join(out, "배우_뼈대.json")
    if os.path.exists(rp):
        try:
            rj = json.load(open(rp, encoding="utf-8")); RIGS.update(rj.get("각도") or {}); RIG_ENV["맵핑"] = rj["맵핑"]; RIG_ENV["bvh폴더"] = rj.get("bvh폴더"); DOLL_PID.update(rj.get("부위번호") or {})
            if dmat is None: dmat = doll_mat()
            log("뼈대 인형", len(RIGS), "각도")
        except Exception as e: log("뼈대 계획 못 읽음(덩어리 인형으로)", e); RIGS.clear()
    dm, im = depth_mat(), id_mat(); vl = bpy.context.view_layer; vl.material_override = None
    rec, checks, skipped = [], {}, []
    for c in J["카메라"]:
        cid = c["id"]; place_camera(c); cut_walls(S, c["자리"])
        if S.get("움직이는소품") and n_hinge:   # 컷마다 열림 값(촬영.json 카메라의 「열림」 {이름: 도}) — 없으면 세트 명세 값
            try: import set_rig as RG; c_open = RG.set_open(c.get("열림") or {}); checks.setdefault("열림", {})[cid] = c_open
            except Exception as e: log("열림 값 적용 실패", str(e)[:160]); raise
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
        # 고침 2026-12-01(뼈대 원인 ①, 시험 2): 예전엔 깊이 값종류 30 미만도 return 3 → k09e(상부장 위 4cm 카메라, 0.5m 안 깊이 1.0 포화) 하나 때문에 남은 12컷을 버리고 0/21.
        # 식별 = 색(패스 미적용)·깊이 소음은 엔진 고장이라 지금처럼 멈춤. 깊이 한 값(포화)은 그 컷 카메라 문제라 그 컷만 적고 다음 컷으로.
        if ck["식별_색과_같음"] or jag > 0.25:
            log("실패: 식별·깊이 패스가 안 먹었다 →", cid); json.dump({"점검": checks, "찍은것": rec, "건너뛴것": skipped}, open(os.path.join(out, "블렌더_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); return 3
        if uniq < 30:
            why = "깊이 포화(카메라 막힘·너무 가까움 — 0.5m 안)" if float(dv.max()) >= 0.999 else "깊이 값종류 30 미만"
            ck["건너뜀"] = why; skipped.append({"컷": cid, "까닭": why, "깊이_값종류": uniq}); log("건너뜀:", cid, why); continue
        if DOLLS.get(cid) or RIGS.get(cid):   # 배우 부위 패스(실패해도 배경은 살림 — set_build 가 scene3d 로 대신 계산)
            try:
                sec, nd, meas = doll_passes(DOLLS.get(cid), out, cid, dmat); ck["배우패스초"] = sec; ck["배우수"] = nd; log("배우 패스", cid, sec, "초", nd, "명")
                if meas is not None:
                    json.dump(meas, open(os.path.join(out, f"{cid}_배우뼈대.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                    ck["뼈대"] = [{k: m[k] for k in ("누구", "뼈수", "뼈위치오차_m", "발바닥오차_m", "등신_실측")} for m in meas.get("사람", [])] or meas.get("뼈대실패")
            except Exception as e:
                import traceback; traceback.print_exc(); ck["배우패스"] = "실패: " + str(e)[:120]; clear_dolls()
        json.dump(table, open(os.path.join(out, f"{cid}_식별표.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(dict(c, 엔진="블렌더"), open(os.path.join(out, f"{cid}_카메라.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rec.append(cid); log("찍음", cid)
    if n_hinge:
        try: import set_rig as RG; checks["경첩측정"] = RG.measure_hinges()
        except Exception as e: checks["경첩측정"] = "실패: " + str(e)[:120]
    json.dump({"점검": checks, "찍은것": rec, "건너뛴것": skipped, "물체수": len(OBJS), "자산모형": n_asset, "경첩": n_hinge}, open(os.path.join(out, "블렌더_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("끝", len(rec), "장", "· 건너뜀", len(skipped), "장")
    return 0 if rec or not skipped else 3   # 한 장도 못 찍고 전부 포화면 실패


if __name__ == "__main__":
    try: code = main()
    except Exception as e:
        import traceback; traceback.print_exc(); code = 1
    sys.exit(code)
