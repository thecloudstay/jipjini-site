# -*- coding: utf-8 -*-
r"""블렌더 안에서 도는 쪽 — 세트 하나를 set_blender.py 와 같은 함수로 짓고, 컷 카메라마다 깊이(16비트, 0.5/거리)를 찍는다.
  blender.exe -b --factory-startup --disable-autoexec -P 깊이지도찍기_bl.py -- <세트.json> <촬영.json> <출력 폴더> [<자산 대장.json>]
엔진: 사이클스 처리 장치(CPU) — 이브이(EEVEE)는 오픈지엘이라 윈도에서 주 카드(3060)를 씀(블렌더 버그 T74352·매뉴얼 Windows-Other GPU).
깊이 재질은 발광뿐이라 사이클스 1표본으로 이브이와 같은 값이 나온다. set_blender.py 는 고치지 않고 불러 쓴다.

고침 2026-12-03 20:3x (장면병렬공정 보충 2 — 대표 「블렌더 동시 출력」): 한 번 불러온 장면에서 카메라마다 깊이 세 장을 연달아 찍는다.
  <id>_깊이.png      세트만(예전과 같은 이름·같은 값 — 인형을 세우기 전에 찍음)
  <id>_합침깊이.png  세트 + 인형(인형을 세운 뒤, 모든 물체 재질 = 깊이)
  <id>_배우깊이.png  인형만(세트 물체 hide_render — set_blender.doll_passes 와 같은 물체 단위 숨김. 모음 단위 숨김은 배경 실행에서
                     어긋난 보고가 있어(블렌더 T58823·T53618) 검증된 물체 단위를 씀)
  인형 계획은 촬영.json 「인형」 = {"뼈대": 배우_뼈대.json, "모양": 배우_모양.json, "접두": "<장소>_컷"} — 없으면 예전처럼 세트만.
  가림판(인물이 보이는 화소)은 바깥 쪽(깊이지도찍기.py)이 합침·인물만 깊이를 비교해 만든다(그림 한 장 더 찍지 않음).
"""
import json, os, sys, time
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import bpy
import set_blender as SB

A = sys.argv[sys.argv.index("--") + 1:]


def load_dolls(J):
    """인형 계획 읽기 → (덩어리 모양 표, 뼈대 표, 접두). 없으면 ({}, {}, "")."""
    P = J.get("인형") or {}
    shapes, rigs = {}, {}
    try:
        if P.get("모양") and os.path.exists(P["모양"]):
            js = json.load(open(P["모양"], encoding="utf-8")); SB.DOLL_PID.update(js.get("부위번호") or {}); shapes = js.get("각도") or {}
        if P.get("뼈대") and os.path.exists(P["뼈대"]):
            rj = json.load(open(P["뼈대"], encoding="utf-8")); rigs = rj.get("각도") or {}
            SB.RIG_ENV["맵핑"] = rj["맵핑"]; SB.RIG_ENV["bvh폴더"] = rj.get("bvh폴더"); SB.DOLL_PID.update(rj.get("부위번호") or {})
    except Exception as e:
        SB.log("인형 계획 못 읽음 — 세트만 찍음", str(e)[:160]); return {}, {}, ""
    return shapes, rigs, P.get("접두") or ""


def build_for(key, shapes, rigs, dm):
    """set_blender.doll_passes 와 같은 규칙으로 인형을 세움(뼈대 우선, 배치 컷이면 콘티 인물만). 세운 수, 경고."""
    spec, rig = shapes.get(key), rigs.get(key)
    n, rigged, warn = 0, [], None
    if rig:
        try:
            import set_rig as RG
            if SB.RIG_ENV["mats"] is None: SB.RIG_ENV["mats"] = RG.make_mats()
            rigged = RG.build_people(dict(rig, _맵핑=SB.RIG_ENV["맵핑"]), SB.RIG_ENV["mats"], SB.RIG_ENV["bvh폴더"]); n += len(rigged)
        except Exception as e:
            import traceback; traceback.print_exc(); warn = "뼈대 인형 실패 → 덩어리 인형: " + str(e)[:120]; SB.clear_dolls(); rigged = []; n = 0
    skip = {int(m["번호"]) for _, _, m in rigged}
    skip_who = {m.get("누구") for _, _, m in rigged if m.get("누구")}
    if spec and rigged and rig.get("배치컷"):
        spec = dict(spec, 사람=[p for p in spec.get("사람") or [] if p.get("누구") in set(rig.get("콘티인물") or [])])
    if spec: n += SB.build_dolls(spec, dm, skip, skip_who)
    for o in bpy.data.objects:   # 인형(뼈대 살·덩어리·손소품) 재질 칸 전부 깊이로
        if o.get("배우") and getattr(o, "material_slots", None):
            for sl in o.material_slots: sl.material = dm
    return n, warn, people_groups(rigged, spec)


def people_groups(rigged, spec):
    """고침 12-03 21:5x(시운전 k05b): 사람별 물체 묶음 {누구: [물체]} — 주문이 인형 계획의 일부 인물만 그릴 때(k05b = sin 만) 쓸 사람별 깊이용.
    뼈대 인형 = 뼈대 물체·살 + 그 아래 자식(손소품) · 덩어리 인형 = 「배우_<번호>」 → spec 사람 번호의 누구."""
    g = {}
    def kids(o):
        out = [o]
        for c in o.children: out += kids(c)
        return out
    used = set()
    for ao, mo, m in rigged:
        who = m.get("누구") or "사람%s" % m.get("번호")
        objs = kids(ao) + [x for x in kids(mo) if x not in kids(ao)]
        g[who] = objs; used.update(x.name for x in objs)
    num = {int(p["번호"]): (p.get("누구") or "사람%s" % p["번호"]) for p in (spec or {}).get("사람") or []}
    for o in bpy.data.objects:
        if o.get("배우") and o.name not in used and o.name.startswith("배우_"):
            try: who = num.get(int(o.name.split("_")[1].split(".")[0]))
            except ValueError: who = None
            if who: g.setdefault(who, []).extend(kids(o))
    return g


def main():
    S = json.load(open(A[0], encoding="utf-8")); J = json.load(open(A[1], encoding="utf-8")); out = A[2]
    os.makedirs(out, exist_ok=True)
    t_load = time.time()
    idx = SB.asset_index(A[3] if len(A) > 3 else None)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SB.TIME[0] = J.get("시간대") or "낮"
    SB.build_room(S); n_asset = SB.build_items(S, idx)
    n_hinge = 0
    if S.get("움직이는소품"):
        try:
            import set_rig as RG; n_hinge = RG.build_hinges(S, SB.cel_mat, SB._register)
        except Exception as e: SB.log("움직이는 소품 못 지음", str(e)[:160])
    SB.setup_world(S, J.get("빛") or {})
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    if os.environ.get("JJ_CYCLES_DEVICE") == "CUDA":   # 2026-12-03 추가개선진단(가): 바깥이 1050 만 보이게 한 경우 1050 쿠다로
        try:
            cp = bpy.context.preferences.addons["cycles"].preferences; cp.compute_device_type = "CUDA"; cp.get_devices()
            n = 0
            for d in cp.devices: d.use = (d.type == "CUDA"); n += d.use; SB.log("장치", d.name, d.type, d.use)
            if n: sc.cycles.device = "GPU"
        except Exception as e: SB.log("쿠다 장치 못 고름 — 처리 장치", str(e)[:120])
    sc.cycles.use_denoising = False; sc.cycles.filter_width = 0.01; sc.cycles.max_bounces = 0
    sc.cycles.use_adaptive_sampling = False; sc.render.use_persistent_data = True
    sc.render.threads_mode = "FIXED"; sc.render.threads = int(os.environ.get("JJ_THREADS", "2"))
    bg = sc.world.node_tree.nodes.get("Background"); bg.inputs["Strength"].default_value = 0.0
    dm = SB.depth_mat(); SB.swap_all(dm)
    shapes, rigs, pre = load_dolls(J)
    load_sec = round(time.time() - t_load, 1)
    rec = []
    for c in J["카메라"]:
        t0 = time.time(); cid = c["id"]; r = {"id": cid}
        SB.place_camera(c); SB.cut_walls(S, c["자리"])
        if n_hinge:
            try: import set_rig as RG; RG.set_open(c.get("열림") or {})
            except Exception as e: SB.log("열림 실패", str(e)[:120])
        SB.render(os.path.join(out, f"{cid}_깊이.png"), depth16=True)          # ① 세트만
        r["세트초"] = round(time.time() - t0, 2)
        key = pre + cid
        if shapes.get(key) or rigs.get(key):
            t1 = time.time()
            try:
                n, warn, groups = build_for(key, shapes, rigs, dm); r["인형수"] = n
                if warn: r["경고"] = warn
                if n:
                    SB.render(os.path.join(out, f"{cid}_합침깊이.png"), depth16=True)      # ② 세트 + 인형
                    hid = [(o, o.hide_render) for o in bpy.data.objects if not o.get("배우") and o.type != "CAMERA"]
                    for o, _ in hid: o.hide_render = True
                    try:
                        SB.render(os.path.join(out, f"{cid}_배우깊이.png"), depth16=True)  # ③ 인형만
                        if len(groups) >= 2:   # ④ 사람별(두 사람 이상일 때만) — 다른 인형도 숨김
                            r["사람별"] = []
                            for who, objs in groups.items():
                                mine = {x.name for x in objs}
                                oth = [(o, o.hide_render) for o in bpy.data.objects if o.get("배우") and o.name not in mine]
                                for o, _ in oth: o.hide_render = True
                                try: SB.render(os.path.join(out, f"{cid}_배우깊이_{who}.png"), depth16=True); r["사람별"].append(who)
                                finally:
                                    for o, h in oth: o.hide_render = h
                    finally:
                        for o, h in hid: o.hide_render = h
            except Exception as e:
                import traceback; traceback.print_exc(); r["인형실패"] = str(e)[:160]
            finally:
                SB.clear_dolls()   # 숨김은 저장값으로 되돌렸으므로 벽 자르기 상태 그대로
            r["인형초"] = round(time.time() - t1, 2)
        r["초"] = round(time.time() - t0, 2); rec.append(r); SB.log("찍음", cid, r)
    json.dump({"찍은것": rec, "불러오기초": load_sec, "자산모형": n_asset, "경첩": n_hinge, "물체수": len(SB.OBJS),
               "인형계획": {"모양각도": len(shapes), "뼈대각도": len(rigs), "접두": pre}},
              open(os.path.join(out, "깊이_기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    try: code = main()
    except Exception:
        import traceback; traceback.print_exc(); code = 1
    sys.exit(code)
