# -*- coding: utf-8 -*-
r"""뼈대 인형 — 블렌더 안에서 도는 쪽(2026-12-01 3D 감독). set_blender.py 가 부른다(직접 실행하지 않음).

배우_뼈대.json(set_build 가 씀)의 사람마다:
  ① 뼈대(아마추어) 22개를 쉬는 자세로 세운다(뼈 이름은 리지파이 기본 인체 메타리그 이름을 따름 — 맵핑표의 「리지파이」 칸)
  ② 구·캡슐 덩어리(부위 번호 색)를 뼈 하나에 100% 묶는 딱딱한 인형 메시를 만든다(점 색 pid = 사람·부위, bid = 사람·뼈)
  ③ 자세(동작 기록 한 칸 또는 자세표)를 풀어 뼈마다 기본 움직임(사원수)을 넣는다 — 여러 칸이면 열쇠(키프레임)로
  ④ 발바닥이 받침면에 닿게 올리고, 몸방향대로 돌려 자리에 세운다
  ⑤ 잰 값(뼈 수·뼈 위치 오차·발바닥 오차·등신)을 돌려준다
동작 기록 읽기: 기본은 이 폴더의 set_rig_core.parse_bvh(수만 칸 시험을 거친 같은 규칙). 「가져오기」 = 「내장」이면 블렌더 내장 BVH 가져오기(import_anim.bvh)로 읽고,
시험(내장·자체 두 길의 관절 위치 비교)은 set_rig.compare_import() 가 한다.
"""
import math, os, sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import set_rig_core as RC


def lin1(v):
    v = v / 255.0; return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def id_material(name, attr):
    """발광 = 점 색 속성(attr). 사람·부위/뼈 번호를 점 색에 적어 둔다."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = attr; at.attribute_type = "GEOMETRY"
    emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(at.outputs["Color"], emi.inputs["Color"]); nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return m


def bone_palette(n):
    """뼈 번호 → 사람이 보는 색(검수 그림용). 번호 코드와 별개."""
    import colorsys
    return [tuple(int(255 * c) for c in colorsys.hsv_to_rgb((i * 0.61803) % 1.0, 0.75, 0.95)) for i in range(n)]


def make_armature(name, rest):
    arm = bpy.data.armatures.new(name); ob = bpy.data.objects.new(name, arm); bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects: o.select_set(False)
    ob.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
    try:
        eb = {}
        for b in rest["뼈"]:
            e = arm.edit_bones.new(b["이름"]); e.head = Vector(b["머리"].tolist()); e.tail = Vector(b["꼬리"].tolist()); e.roll = 0.0
            if b["부모"]: e.parent = eb[b["부모"]]; e.use_connect = False
            eb[b["이름"]] = e
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def build_person(p, mp, mats, solve_dir=None):
    """사람 한 명 → (armature 물체, 메시 물체, 잰 값). p = 배우_뼈대.json 의 사람 항목."""
    sol = RC.solve_person(p, mp, solve_dir); rest = sol["rest"]; pi = int(p["번호"])
    ao = make_armature(f"배우뼈_{pi}", rest)
    # 블렌더가 실제로 세운 쉬는 틀(롤 0 규칙)을 읽어 풀이를 다시 함 — 기본 움직임이 블렌더 틀 기준이 되게
    restR = {b.name: np.array(b.matrix_local.to_3x3()) for b in ao.data.bones}
    d_rest = max(float(np.abs(restR[k] - RC.rest_rotations(rest)[k]).max()) for k in restR)
    pose = RC.fk(rest, sol["dirs"], restR); q = RC.local_quats(rest, restR, pose); zs = RC.place_zshift({"sole": RC.foot_sole(mp, rest, pose)}, p["바닥높이"])
    for pb in ao.pose.bones:
        pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = Quaternion(tuple(float(x) for x in q[pb.name]))
    # 메시(쉬는 자세 좌표) — 뼈 하나에 100%
    V, F, P, Bi, parts, pranges = RC.mesh_arrays_ex(mp, rest, p.get("손소품"))
    me = bpy.data.meshes.new(f"배우_{pi}"); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
    n = len(V)
    gl = np.array([lin1(g + 1) for g in range(256)], np.float32); r = lin1(pi + 1)
    for attr, idx in (("pid", P), ("bid", Bi)):
        at = me.color_attributes.new(attr, "FLOAT_COLOR", "POINT"); col = np.zeros((n, 4), np.float32); col[:, 3] = 1.0; col[:, 0] = r; col[:, 1] = gl[idx]
        at.data.foreach_set("color", col.reshape(-1))
    mo = bpy.data.objects.new(f"배우_{pi}", me); bpy.context.collection.objects.link(mo)
    for b in rest["뼈"]:
        ids = np.nonzero(Bi == b["번호"])[0]
        if len(ids): mo.vertex_groups.new(name=b["이름"]).add(ids.tolist(), 1.0, "REPLACE")
    md = mo.modifiers.new("뼈대", "ARMATURE"); md.object = ao
    mo.parent = ao; mo.data.materials.append(mats["pid"])
    a = math.radians(-float(p["몸방향"]))
    ao.location = (p["자리"][0], p["자리"][1], zs); ao.rotation_euler = (0, 0, a)
    for o in (ao, mo): o["배우"] = 1; o["사람"] = pi
    bpy.context.view_layer.update()
    # 잰 값: 블렌더가 풀어낸 뼈 위치 ↔ 계산 위치, 변형된 메시의 발바닥·키·머리 높이
    err = max(float((ao.pose.bones[b["이름"]].head - Vector(pose[b["이름"]]["머리"].tolist())).length) for b in rest["뼈"])
    err = max(err, max(float((ao.pose.bones[b["이름"]].tail - Vector(pose[b["이름"]]["꼬리"].tolist())).length) for b in rest["뼈"]))
    dg = bpy.context.evaluated_depsgraph_get(); ev = mo.evaluated_get(dg); em = ev.to_mesh()
    Z = np.empty(len(em.vertices) * 3, np.float32); em.vertices.foreach_get("co", Z); Z = Z.reshape(-1, 3)
    W = np.array(ao.matrix_world); Zw = (W[:3, :3] @ Z.T).T + W[:3, 3]; ev.to_mesh_clear()
    pid = mp.get("부위번호") or RC.PID
    foot = np.isin(P, [pid["발"], pid["발끝"]]); head = np.isin(P, [pid["얼굴"], pid["머리카락"]])
    perr = []
    if pranges:   # 손소품: 변형된 메시의 소품 점 평균 ↔ 계산 위치(손 뼈에 붙어 자세를 따라오는지)
        Qe = RC.pose_points(rest, pose, V, Bi)
        Rz = np.array(ao.matrix_world)[:3, :3]; t0 = np.array(ao.matrix_world)[:3, 3]
        for r_ in pranges:
            a_, b_ = r_["점범위"]; want = Rz @ Qe[a_:b_].mean(0) + t0; got = Zw[a_:b_].mean(0); perr.append({"이름": r_["이름"], "손": r_["손"], "오차_m": round(float(np.linalg.norm(want - got)), 6)})
    sole = float(Zw[foot, 2].min()); H = float(Zw[:, 2].max() - Zw[foot, 2].min()); hh = float(Zw[head, 2].max() - Zw[head, 2].min())
    meas = {"번호": pi, "누구": p["누구"], "뼈수": len(ao.data.bones), "뼈이름": [b.name for b in ao.data.bones], "정점수": int(n), "뼈위치오차_m": round(err, 6), "쉬는틀_차이": round(d_rest, 6),
            "발바닥높이_m": round(sole, 5), "받침면_m": float(p["바닥높이"]), "발바닥오차_m": round(sole - float(p["바닥높이"]), 5), "키_m": round(H, 4), "머리높이_m": round(hh, 4),
            "등신_실측": round(H / hh, 3) if hh > 1e-6 else None, "등신_설정": p["등신"], "키_설정": p["키"], "자세": (p.get("자세") or {}).get("이름"), "기록": sol["기록"], "소품": perr}
    return ao, mo, meas, (rest, pose, restR, p)


def build_people(spec, mats, solve_dir=None):
    """spec = 한 각도의 {"사람":[...]} → [(ao, mo, meas)] (뼈대 아닌 항목은 건너뜀). 맵핑표는 spec 위의 「맵핑」."""
    out = []; mp = spec["_맵핑"]
    for p in spec.get("사람") or []:
        if not p.get("뼈대"): continue
        ao, mo, meas, _ = build_person(p, mp, mats, solve_dir); out.append((ao, mo, meas))
    return out


def set_bone_pass(people, on, mats):
    """뼈 색 모음 패스: 재질을 bid 쪽으로 바꿈/되돌림."""
    for ao, mo, _ in people: mo.material_slots[0].material = mats["bid"] if on else mats["pid"]


def make_mats():
    return {"pid": id_material("배우식별_뼈대", "pid"), "bid": id_material("배우뼈식별", "bid")}


def compare_import(path, frame, mp):
    """시험용: 블렌더 내장 BVH 가져오기로 읽은 관절 위치와 자체 읽기의 관절 위치를 같은 꼴로 비교(길이 비율 보정). 반환 {관절: 오차 비율}. 한 번 돌고 가져온 물체는 지움."""
    before = set(bpy.data.objects.keys())
    bpy.ops.import_anim.bvh(filepath=path, axis_forward="-Z", axis_up="Y", target="ARMATURE", global_scale=1.0, frame_start=1, use_fps_scale=False, update_scene_fps=False, update_scene_duration=False)
    new = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    try:
        bpy.context.scene.frame_set(int(frame) + 1); bpy.context.view_layer.update()
        J = {pb.name: np.array(arm.matrix_world @ pb.head) for pb in arm.pose.bones}
    finally:
        for o in new: bpy.data.objects.remove(o, do_unlink=True)
    mine = RC.apply_alias(RC.yup_to_zup(RC.bvh_joints(path, frame)), mp)
    pick = lambda d: {k: v for k, v in d.items() if k in ("Hips", "LeftArm", "RightArm", "LeftFoot", "RightFoot", "Head", "LeftHand", "RightHand", "Neck1")}
    a, b = pick(J), pick(mine)
    if "Hips" not in a or "Head" not in a: return {"오류": "내장 가져오기 관절 이름이 다름: " + ",".join(sorted(J)[:6])}
    # 두 길 모두 몸 기준 방향 → 같은 풀이(방향 코사인) 로 비교: 가져온 쪽 관절도 본체 규칙으로 방향을 낸다.
    ja, jb = RC.apply_alias(dict(J), mp), RC.apply_alias(dict(mine), mp)
    rest = RC.build_rest(mp, 1.58, 4.5); da, _ = RC.dirs_from_joints(ja, mp, rest); db, _ = RC.dirs_from_joints(jb, mp, rest)
    return {k: round(float(1 - da[k] @ db[k]), 6) for k in da}


# ───────────────────────── 움직이는 세트 소품(경첩) ─────────────────────────
HINGES = {}   # 이름 → (armature 물체, 사양)


def build_hinges(S, cel_mat, register):
    """세트 명세 「움직이는소품」을 지음: 뼈 둘(고정·경첩) + 판 상자 하나(경첩 뼈에 100%). 경첩 뼈는 회전축을 뼈의 y 축으로 세워 pose_bone.rotation_euler[1] 이 곧 열림 각도(라디안).
    열림 한 값: armature 물체의 사용자 속성 「열림」(도)을 드라이버로 연결(실패하면 set_open 이 직접 넣음). cel_mat(색)·register(물체, 이름, 종류, 묶음)는 set_blender 의 것."""
    HINGES.clear(); n = 0
    for sp in S.get("움직이는소품") or []:
        P, ax, e, ctr, R, half = RC.hinge_geom(sp); V, F = RC.box_mesh(ctr, R, half)
        arm = bpy.data.armatures.new("경첩_" + sp["이름"]); ao = bpy.data.objects.new("경첩_" + sp["이름"], arm); bpy.context.collection.objects.link(ao)
        bpy.context.view_layer.objects.active = ao
        for o in bpy.context.selected_objects: o.select_set(False)
        ao.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
        try:
            b0 = arm.edit_bones.new("고정"); b0.head = Vector(tuple(P)); b0.tail = Vector(tuple(P + e * 0.05)); b0.roll = 0
            b1 = arm.edit_bones.new("경첩"); b1.head = Vector(tuple(P - ax * 0.05)); b1.tail = Vector(tuple(P + ax * 0.05)); b1.roll = 0; b1.parent = b0; b1.use_connect = False
        finally: bpy.ops.object.mode_set(mode="OBJECT")
        me = bpy.data.meshes.new("판_" + sp["이름"]); me.from_pydata(V.tolist(), [], F.tolist()); me.update()
        mo = bpy.data.objects.new(sp["이름"], me); bpy.context.collection.objects.link(mo)
        mo.vertex_groups.new(name="경첩").add(list(range(len(V))), 1.0, "REPLACE"); md = mo.modifiers.new("뼈대", "ARMATURE"); md.object = ao; mo.parent = ao
        col = sp.get("색") or (200, 190, 170); mo.data.materials.append(cel_mat(tuple(col))); register(mo, sp["이름"], sp.get("종류_표시") or "가구", "세트")
        ao["열림"] = float(sp.get("열림", 0.0)); ao["이름"] = sp["이름"]
        pb = ao.pose.bones["경첩"]; pb.rotation_mode = "XYZ"
        try:   # 드라이버: 간단한 식(도 → 라디안 곱)이라 자동 실행을 꺼도 돎
            fc = pb.driver_add("rotation_euler", 1); dr = fc.driver; dr.type = "SCRIPTED"; v = dr.variables.new(); v.name = "v"; v.type = "SINGLE_PROP"
            v.targets[0].id = ao; v.targets[0].data_path = '["열림"]'; dr.expression = "v * 0.017453292519943295"
        except Exception as ex: print("[세트] 열림 드라이버 못 검:", ex, flush=True)
        HINGES[sp["이름"]] = (ao, sp); n += 1
    set_open({})
    return n


def set_open(values):
    """열림 값({이름: 도}) 적용: 범위 안으로 자르고 속성에 넣은 뒤, 드라이버가 안 먹는 경우를 대비해 회전도 직접 넣음. 반환 {이름: 적용한 도}."""
    out = {}; specs = [sp for _, sp in HINGES.values()]
    ang = RC.apply_open(specs, values)
    for name, deg in ang.items():
        ao, sp = HINGES[name]; ao["열림"] = float(deg); pb = ao.pose.bones["경첩"]; pb.rotation_mode = "XYZ"
        has_drv = bool(ao.animation_data and ao.animation_data.drivers)
        if not has_drv: pb.rotation_euler = (0.0, math.radians(deg), 0.0)
        out[name] = deg
    bpy.context.view_layer.update(); return out


def measure_hinges():
    """잰 값: 열림마다 판 꼭짓점(변형 메시) ↔ 계산(hinge_pose) 최대 거리."""
    rows = []; dg = bpy.context.evaluated_depsgraph_get()
    for name, (ao, sp) in HINGES.items():
        mo = next(c for c in ao.children if c.name == name); ev = mo.evaluated_get(dg); em = ev.to_mesh()
        Z = np.empty(len(em.vertices) * 3, np.float32); em.vertices.foreach_get("co", Z); Z = Z.reshape(-1, 3); ev.to_mesh_clear()
        _, _, want = RC.hinge_pose(sp, float(ao["열림"])); mw = np.array(mo.matrix_world); got = (mw[:3, :3] @ Z.T).T + mw[:3, 3]
        rows.append({"이름": name, "열림": float(ao["열림"]), "끝오차_m": round(float(np.abs(np.sort(want, axis=0) - np.sort(got, axis=0)).max()), 6)})
    return rows


def depth_pass_material():
    """인형만의 깊이: 발광 = min(1, 0.5 / 카메라까지 거리) — set_blender.depth_mat 와 같은 식(16비트 PNG)."""
    m = bpy.data.materials.new("배우깊이"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); cam = nt.nodes.new("ShaderNodeCameraData")
    div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"; div.inputs[0].default_value = 0.5
    mn = nt.nodes.new("ShaderNodeMath"); mn.operation = "MINIMUM"; mn.inputs[1].default_value = 1.0
    emi = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(cam.outputs["View Distance"], div.inputs[1]); nt.links.new(div.outputs[0], mn.inputs[0]); nt.links.new(mn.outputs[0], emi.inputs["Color"]); nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return m
