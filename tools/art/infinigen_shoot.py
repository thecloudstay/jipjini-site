# -*- coding: utf-8 -*-
r"""인피니젠 방 찍기 — 블렌더 안에서 도는 쪽(2026-12-01 3D 감독). 도구\인피니젠방.py 가 창 없이 부른다.

  blender.exe -b --factory-startup --disable-autoexec -P infinigen_shoot.py -- <scene.blend> <출력 폴더> [--장소 거실] [--시간대 낮]
        [--화면 1152 864] [--표본 48] [--장치 자동|GPU|CPU] [--각도 대원경,전경,…] [--첫장만]
  (시험용) <인피니젠 가상환경 python> infinigen_shoot.py <scene.blend> <출력 폴더> …   ← bpy 모듈로도 같은 일

인피니젠(Infinigen 2, BSD-3)이 만든 scene.blend 를 열어
  ① 방 크기(바닥·천장 면)를 재고, 방 남서 모서리가 (0,0)인지 확인(인피니젠도 우리 세트와 같은 좌표: 남서 0,0 · 북 +y · 위 +z)
  ② set_build.shoot_order 로 우리 카메라 규칙(여섯 각도: 대원경·전경·중간·가까이·부감·낮은앙각, 세트 명세 「각도값」과 같은 식)을 그대로 풀고
     + 인피니젠이 스스로 놓은 카메라 한 장(「인피니젠기본」)
  ③ 각도마다 세 번 찍음 — set_blender.py 와 같은 이름·같은 값
       <id>_색.png   인피니젠 원래 재질 사이클 렌더(밑색 — 셀 선은 set_build.post 가 얹음)
       <id>_깊이.png 16비트, 값 = min(1, 0.5 / 카메라 거리)
       <id>_식별.png 물체마다 평면색(표본 1, 거르기 0 — 경계 섞임 없음), 색표 <id>_식별표.json
  ④ 제작 중 점검: 식별이 색과 같거나 깊이가 한 값·소음이면 그 자리에서 멈춤(코드 3)
"""
import json, math, os, sys, time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import set_build as B   # 카메라 규칙(camera_for·shoot_order) — 표준 라이브러리만 씀

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]


def log(*a): print("[인피니젠찍기]", *a, flush=True)


def opt(k, d=None, n=1):
    if k not in ARGV: return d
    i = ARGV.index(k)
    return ARGV[i + 1] if n == 1 else ARGV[i + 1:i + 1 + n]


# ───────────────────────── 방 재기 ─────────────────────────
def world_box(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(v[i] for v in bb) for i in range(3)], [max(v[i] for v in bb) for i in range(3)]


def measure_room():
    """바닥 = z≈0 인 평평한 면 중 가장 넓은 것, 천장 = z>1.8 인 평평한 면 중 바닥 안쪽 것의 높이."""
    flats = []
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        mn, mx = world_box(o)
        if mx[2] - mn[2] < 0.02: flats.append((o, mn, mx, (mx[0] - mn[0]) * (mx[1] - mn[1])))
    floors = [f for f in flats if abs(f[1][2]) < 0.05]
    if not floors: raise RuntimeError("바닥 면을 못 찾음")
    fo, fmn, fmx, _ = max(floors, key=lambda f: f[3])
    ceil = [f for f in flats if f[1][2] > 1.8]
    H = min((f[1][2] for f in ceil), default=2.6)
    return {"가로": round(fmx[0] - fmn[0], 3), "세로": round(fmx[1] - fmn[1], 3), "높이": round(H, 3), "원점": [round(fmn[0], 3), round(fmn[1], 3)], "바닥물체": fo.name}


def clear_lens(c, R, near=0.6, step=0.03):
    """렌즈 앞(near m 안)에 가구가 있으면 그 가구를 지나 보는점 쪽으로 카메라를 당김.
    원인(2026-12-01 첫 장 점검): 우리 규칙은 카메라를 벽 안쪽 0.12m 에 두는데, 인피니젠은 벽에 키 큰 책장·조리대·수납장을 붙여 놓아
    거실 대원경은 책장 윗판이 화면 아래 절반을, 부엌·욕실은 조리대·장이 화면 아래·옆을 가렸다. 벽 기준이 아니라 「화면 아홉 점 방향으로 렌즈 앞이 비었나」로 고친다.
    방 껍데기(벽·바닥·천장 — 방 한 변의 80% 넘게 긴 물체)는 가림으로 치지 않음."""
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene
    big = 0.8 * max(R["가로"], R["세로"])
    def shell(o):
        if o is None: return True
        mn, mx = world_box(o)
        return max(mx[0] - mn[0], mx[1] - mn[1]) >= big or (mx[2] - mn[2]) < 0.02 or o.name.startswith(("room_", "mesh_from_corners", "skirting", "plain_wall", "wall_board_shelf"))
    C = Vector(c["자리"]); L = Vector(c["보는점"]); tot = (L - C).length; d = (L - C).normalized(); moved = 0.0
    q = d.to_track_quat("-Z", "Y"); ty = math.tan(math.radians(float(c["세로화각"])) / 2); tx = ty * (c["화면"][0] / c["화면"][1])
    dirs = [(q @ Vector((u * tx, v * ty, -1.0))).normalized() for u in (-0.9, 0.0, 0.9) for v in (-0.9, 0.0, 0.9)]
    for _ in range(60):
        hit = False
        for r in dirs:
            ok, loc, nrm, idx, ob, mw = sc.ray_cast(dg, C, r, distance=near)
            if ok and not shell(ob): hit = True; break
        if not hit or moved > 0.6 * tot: break
        C = C + d * step; moved += step
    if moved > 0:
        c["자리"] = [round(v, 3) for v in C]; c["렌즈앞당김m"] = round(moved, 3)
        log("카메라 당김", c["id"], round(moved, 2), "m (렌즈 앞 가구)")


# ───────────────────────── 렌더 설정 ─────────────────────────
def use_gpu(want):
    if want == "CPU": return "CPU"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                pr.compute_device_type = kind; pr.get_devices()
                devs = [d for d in pr.devices if d.type == kind]
                if devs:
                    for d in pr.devices: d.use = d.type == kind
                    bpy.context.scene.cycles.device = "GPU"; return kind
            except Exception: continue
    except Exception: pass
    if want == "GPU": log("경고: GPU 못 찾음 — CPU 로 찍음")
    bpy.context.scene.cycles.device = "CPU"; return "CPU"


def set_mode(kind, samples):
    """kind = 색 | 자료(깊이·식별). 자료는 표본 1·거르기 0·표준 색변환·소음제거 끔 — 값이 그대로 나오게."""
    sc = bpy.context.scene; cy = sc.cycles
    sc.render.engine = "CYCLES"; sc.render.use_compositing = False; sc.render.use_sequencer = False
    sc.render.dither_intensity = 0.0
    if kind == "색":
        cy.samples = samples; cy.use_denoising = True; sc.render.filter_size = 1.5
        sc.view_settings.view_transform = SAVED["vt"]; sc.view_settings.look = SAVED["look"]
        sc.view_settings.exposure = SAVED["exp"]
    else:
        cy.samples = 1; cy.use_denoising = False; cy.use_adaptive_sampling = False; sc.render.filter_size = 0.0
        sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0


SAVED = {}


def black_world():
    w = bpy.data.worlds.get("자료_검정") or bpy.data.worlds.new("자료_검정")
    w.use_nodes = True; bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0, 0, 0, 1); bg.inputs["Strength"].default_value = 0.0
    return w


def main():
    if len(ARGV) < 2: log("인자: <scene.blend> <출력 폴더> [--장소 거실] …"); return 2
    blend, out = ARGV[0], ARGV[1]; os.makedirs(out, exist_ok=True)
    place = opt("--장소", "거실"); t = opt("--시간대", "낮")
    W, H = [int(x) for x in (opt("--화면", None, 2) or [B.W0, B.H0])]
    samples = int(opt("--표본", "48")); dev = opt("--장치", "자동")
    t0 = time.time()
    bpy.ops.wm.open_mainfile(filepath=blend)
    import set_blender as SB   # 재질 갈아 끼우기·식별색·깊이 재질·카메라 놓기(우리 세트 찍기와 같은 함수) — 열고 나서 불러옴
    sc = bpy.context.scene
    SAVED.update(vt=sc.view_settings.view_transform, look=sc.view_settings.look, exp=sc.view_settings.exposure)
    R = measure_room(); log("방", R)
    # 출처 점검: 파일에서 읽어 온 그림(질감)·연결 라이브러리가 있으면 이름·경로를 남김(인피니젠 2 는 질감을 전부 절차식으로 만들어 0개가 정상)
    ext = [{"이름": im.name, "경로": im.filepath, "종류": im.source} for im in bpy.data.images if im.source in ("FILE", "SEQUENCE", "MOVIE") and im.filepath]
    libs = [lb.filepath for lb in bpy.data.libraries]
    R["외부그림"] = ext; R["연결파일"] = libs
    if ext or libs: log("주의: 외부 그림·연결 파일 있음 — 출처 확인 필요", ext[:5], libs[:5])
    if abs(R["원점"][0]) > 0.05 or abs(R["원점"][1]) > 0.05: log("주의: 바닥 남서 모서리가 (0,0)이 아님 — 카메라를 그만큼 옮김", R["원점"])
    S = {"화": "인피니젠", "장소": place, "방": {"가로": R["가로"], "세로": R["세로"], "높이": R["높이"]}, "배우자리": [], "시간대": [t]}
    kinds = (opt("--각도") or ",".join(B.ANGLES)).split(",")
    J = B.shoot_order(S, kinds=kinds, t=t)
    ox, oy = R["원점"]
    for c in J["카메라"]:
        c["자리"][0] += ox; c["자리"][1] += oy; c["보는점"][0] += ox; c["보는점"][1] += oy; c["화면"] = [W, H]
    ic = next((o for o in bpy.data.objects if o.type == "CAMERA"), None)
    if ic is not None and "--첫장만" not in ARGV:   # 인피니젠이 스스로 놓은 카메라도 한 장(비교용)
        f = ic.matrix_world.to_quaternion() @ Vector((0, 0, -1)); p = ic.matrix_world.translation
        J["카메라"].append({"id": f"{place}_인피니젠기본", "각도": "인피니젠기본", "자리": [round(v, 3) for v in p], "보는점": [round(v, 3) for v in p + f * 3.0],
                          "세로화각": round(math.degrees(ic.data.angle_y), 2), "기울기": 0.0, "화면": [W, H]})
    if "--첫장만" in ARGV: J["카메라"] = J["카메라"][:1]
    for c in J["카메라"]:
        if c["각도"] != "인피니젠기본": clear_lens(c, R)
    B._dump(os.path.join(out, "촬영.json"), J)

    used = use_gpu({"GPU": "GPU", "CPU": "CPU"}.get(dev, "자동")); log("장치", used)
    if used == "CPU":
        try: sc.render.threads_mode = "FIXED"; sc.render.threads = max(1, min(os.cpu_count() or 2, int(opt("--실", "8"))))
        except Exception: pass
    for m in bpy.data.materials:   # 변위(displacement)는 범프로만 — 잘게 쪼개기로 메모리가 터지지 않게
        try: m.displacement_method = "BUMP"
        except Exception: pass
    # 식별색: 물체마다 하나(인피니젠 물체 이름에서 숫자 꼬리를 뗀 것을 종류로)
    table, i = [], 0
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        i += 1; c = SB.id_color(i); o.color = (c[0] / 255, c[1] / 255, c[2] / 255, 1.0)
        table.append({"색": list(c), "이름": o.name, "종류": o.name.split(".")[0], "묶음": "인피니젠"})
    world0 = sc.world; wb = black_world()
    dm, im = SB.depth_mat(), SB.id_mat()
    rec, checks = [], {}
    import numpy as np
    for c in J["카메라"]:
        cid = c["id"]; t1 = time.time(); SB.place_camera(c)
        pc, pd, pi = (os.path.join(out, f"{cid}_{k}.png") for k in ("색", "깊이", "식별"))
        sc.world = world0; set_mode("색", samples); SB.render(pc)
        sc.world = wb; set_mode("자료", samples)
        tab = SB.swap_all(dm); SB.render(pd, depth16=True); SB.swap_back(tab)
        tab = SB.swap_all(im); SB.render(pi); SB.swap_back(tab)
        sc.world = world0
        w, h, dv = SB.read_png(pd)
        uniq = int(len(np.unique(np.round(dv, 4))))
        jag = float((np.abs(np.diff(dv.reshape(h, w), axis=1)) > 0.1 * np.maximum(dv.reshape(h, w)[:, 1:], 0.02)).mean())
        ck = {"식별_색과_같음": SB.file_hash(pi) == SB.file_hash(pc), "깊이_값종류": uniq, "깊이_튀는비율": round(jag, 4),
              "깊이_맞은화소비": round(float((dv > 0.0005).mean()), 3), "초": round(time.time() - t1, 1)}
        checks[cid] = ck; log("점검", cid, ck)
        if ck["식별_색과_같음"] or uniq < 30 or jag > 0.25:
            log("실패: 식별·깊이 패스가 안 먹었다 →", cid)
            B._dump(os.path.join(out, "블렌더_기록.json"), {"점검": checks, "방": R}); return 3
        json.dump(table, open(os.path.join(out, f"{cid}_식별표.json"), "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(dict(c, 엔진="인피니젠+사이클"), open(os.path.join(out, f"{cid}_카메라.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        rec.append(cid); log("찍음", cid)
    B._dump(os.path.join(out, "블렌더_기록.json"), {"점검": checks, "찍은것": rec, "방": R, "물체수": len(table), "장치": used,
                                                  "표본": samples, "화면": [W, H], "초": round(time.time() - t0, 1)})
    log("끝", len(rec), "장", round(time.time() - t0, 1), "초")
    return 0


if __name__ == "__main__":
    try: code = main()
    except Exception:
        import traceback; traceback.print_exc(); code = 1
    sys.stdout.flush(); sys.exit(code)
