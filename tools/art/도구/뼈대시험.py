# -*- coding: utf-8 -*-
r"""뼈대 인형 시험 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 3D 감독).

  {"작업":"실행","파일":"뼈대시험","인자":[]}                              ← 첫 장: 식탁·밤·배우 sae 1명·각도 「중간」 한 컷(덩어리판 ↔ 뼈대판)
  {"작업":"실행","파일":"뼈대시험","인자":["식탁","밤","sae","중간"]}       ← 같은 뜻(장소·시간·배우·각도 바꿀 수 있음)
  {"작업":"실행","파일":"뼈대시험","인자":["--동작"]}                       ← 첫 장 통과 뒤: 같은 컷에 동작 기록 한 칸(앉았다일어나기 60칸)을 입힘 + 내장 가져오기 비교
  {"작업":"실행","파일":"뼈대시험","인자":["--전체"]}                       ← 첫 장 통과 뒤: 배치_동작\s01L_<장소>.json 의 컷 카메라(세트의 컷카메라가 있는 컷)를 뼈대 인형으로
  {"작업":"실행","파일":"뼈대시험","인자":["--소품"]}                       ← 첫 장 통과 뒤: 손소품 7종을 sae 손에 들려 찍고(위치 오차), 노트북 뚜껑 경첩을 열림 0·100도로 찍음(끝 오차)
  python 뼈대시험.py 자체검사                                              ← 블렌더 없이(계산·판정 규칙)

자동 이음(2026-12-01): 첫 장 합격 → 같은 장소·시간·배우·각도로 「--전체」 요청을 스스로 넣음 · 「--전체」에서 한 컷이라도 통과 → 컷그리기요청 「시작 --이음」을 넣음.
  「--이음끔」 이 있으면 넣지 않음(도구\공정표.py 가 미리 세운 요청은 이것을 붙임 — 공정표가 순서를 맡음). 같은 요청이 이미 기다리면 안 넣음.
  python 뼈대시험.py 자체검사 는 이음 규칙(요청 본문·중복 막기)도 블렌더 없이 시험함.
첫 장 먼저(작업방식 표준 2절): 첫 장이 합격해야 --동작·--전체가 돈다(합격 기록이 없으면 멈춤).
내는 것: D:\art_train\입체\뼈대시험\<장소>_<시간>\{덩어리,뼈대,뼈대동작,전체\...}\ … 합격판정.json · 뼈색보기.png · 시험기록.json(걸린 초)
창 없음: set_build 가 블렌더를 -b·CREATE_NO_WINDOW 로 띄움. 인증 키 등은 다루지 않음.
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE); sys.path.insert(0, CODE)
import set_build as B, set_rig_core as RC, set_rig_check as CK

EP = "s01L"


def shoot_to(S, J, sp, out, rig, tag):
    os.makedirs(out, exist_ok=True); jp = os.path.join(out, "촬영.json"); B._dump(jp, J); t0 = time.time()
    led = os.path.join(B.ART, "자산창고", "자산창고_대장.json")
    r = B.shoot(sp, jp, out, "블렌더", led if os.path.exists(led) else None, rig if rig is not None else {})
    print(tag, "엔진", r.get("엔진"), "초", round(time.time() - t0, 1), flush=True); return r, round(time.time() - t0, 1)


def next_request(stage, place, t, who, ang, npass):
    """자동 이음 — 다음 요청 (이름, 본문) 또는 None. stage: 「첫장」(npass = 합격이면 1) · 「전체」(npass = 통과 컷 수)."""
    if stage == "첫장" and npass:
        return f"9_뼈대전체_{place}_{t}", {"작업": "실행", "파일": "뼈대시험", "인자": [place, t, who, ang, "--전체"], "새치기": True}
    if stage == "전체" and npass:
        return f"9_컷그리기시작_{place}_{t}", {"작업": "실행", "파일": "컷그리기요청", "인자": ["시작", "--이음"], "새치기": True}
    return None


def put_request(art, name, body):
    r"""요청\ 에 한 장(임시 이름 → 바꿔 달기). 같은 파일·인자의 요청이 기다리면 넣지 않음. → 넣은 이름 또는 None."""
    rq = os.path.join(art, "요청"); os.makedirs(rq, exist_ok=True)
    for f in sorted(os.listdir(rq)):
        if not f.endswith(".json"): continue
        j = B._load(os.path.join(rq, f), {}) or {}
        if isinstance(j, dict) and j.get("파일") == body.get("파일") and list(j.get("인자") or []) == list(body.get("인자") or []): return None
    p = os.path.join(rq, name + ".json"); tmp = p + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(body, f, ensure_ascii=False)
    os.replace(tmp, p); print("요청 넣음", name, flush=True); return name


def must_people(must_see, cast=(), names=None):
    """카메라 「보는대상」 중 사람만(한 이름으로 맞춰, 차례대로·겹침 없이). 고침 2026-12-02(긴급 A1_03 부동산앞 k03c):
    「보는대상」에는 사람 말고 소품(계약서·휴대폰)·좌표([x, y, z])도 온다 — set_build.cast_census 는 그것까지 「안 보이는 사람」으로 세어
    끼워 넣기 컷이 「인형 수 2 ≠ 콘티 2 — 안 보이는 보는대상: 계약서」로 불합격했다(그리기 쪽은 「배우걸림」으로 배우 층을 뺌).
    사람 = 그 컷 콘티 인물 · 찍힌 인형 이름 · set_build.SAME 의 이름 · 뼈대 맵핑표 「키」.「인물별」. 「누구.부위」는 「누구」. (도구\컷그리기요청.py 에 같은 함수)"""
    known = {B.same_who(x) for x in cast or []} | {B.same_who(x) for x in (names or {}).values() if x} | set(B.SAME) | set(B.SAME.values())
    try:
        import set_rig_core as _RC
        known |= {B.same_who(x) for x in ((_RC.load_map()[0].get("키") or {}).get("인물별") or {})}
    except Exception: pass
    out = []
    for x in must_see or []:
        if not isinstance(x, str): continue
        w = B.same_who(x.split(".")[0])
        if w in known and w not in out: out.append(w)
    return out


def cast_gate(pre, cam):
    """뼈대 컷 한 장의 인형 ↔ 콘티 인물 대조(set_build.cast_census). 콘티 밖 인형이 보이거나 보는대상이 안 보이면 「일치」 거짓."""
    try:
        cast = [p.get("누구") for p in cam.get("배치인물") or []]
        return B.cast_census(pre, cast, must_people(cam.get("보는대상"), cast, B.doll_names(pre)))
    except Exception as e: return {"못잼": f"{type(e).__name__} {e}"[:160], "일치": None}


def cen_msg(cen):
    s = f"뼈대 인형 수 {cen.get('보인인형수')} ≠ 콘티 인물 수 {cen.get('콘티수')}"
    if cen.get("더"): s += " — 콘티 밖 인형: " + "·".join(cen["더"])
    if cen.get("빠짐"): s += " — 안 보이는 보는대상: " + "·".join(cen["빠짐"])
    return s


def cast_selftest():
    """블렌더 없이: 가짜 배우A·B·뼈대 잰값으로 인형 대조(세 번째 인형이면 걸림, 콘티대로면 통과)."""
    import tempfile, shutil
    import numpy as np
    from PIL import Image
    d = tempfile.mkdtemp(prefix="인형대조_"); ok = True
    try:
        pre = os.path.join(d, "부동산앞_컷k03f"); H, W = 120, 160
        A = np.zeros((H, W, 3), np.uint8); A[20:110, 20:40, 0] = 1; A[10:110, 100:120, 0] = 2; A[60:72, 64:68, 0] = 4   # sae · sin · 멀리 작은 broker(덩어리 3번)
        Image.fromarray(A).save(pre + "_배우A.png"); Image.fromarray(A).save(pre + "_배우B.png")
        B._dump(pre + "_배우뼈대.json", {"사람": [{"번호": 0, "누구": "sae"}, {"번호": 1, "누구": "sin"}]})
        B._dump(os.path.join(d, "배우_모양.json"), {"각도": {"부동산앞_컷k03f": {"사람": [{"번호": i, "누구": n} for i, n in enumerate(["sae", "delivery", "seller", "broker"])]}}})
        cam = {"배치인물": [{"누구": "sae"}, {"누구": "sin"}], "보는대상": ["sin"]}
        c1 = cast_gate(pre, cam); ok &= c1["일치"] is False and c1["더"] == ["broker"] and c1["보인인형수"] == 3
        A[60:72, 64:68, 0] = 0; Image.fromarray(A).save(pre + "_배우A.png"); Image.fromarray(A).save(pre + "_배우B.png")
        c2 = cast_gate(pre, cam); ok &= c2["일치"] is True and c2["보인인형수"] == 2 and not c2["먼"]
        c3 = cast_gate(pre, dict(cam, 보는대상=["sin", "eomma"])); ok &= c3["일치"] is False and c3["빠짐"] == ["엄마"]
        c4 = cast_gate(pre, dict(cam, 보는대상=["계약서", [2.6, 3.1, 0.9], "sae.손가락"])); ok &= c4["일치"] is True and c4["빠짐"] == []   # 소품·좌표는 사람이 아님(긴급 A1_03 k03c)
        A[10:110, 100:120, 0] = 0; Image.fromarray(A).save(pre + "_배우A.png"); Image.fromarray(A).save(pre + "_배우B.png")
        c5 = cast_gate(pre, dict(cam, 보는대상=["계약서", "sin.손가락"])); ok &= c5["일치"] is False and c5["빠짐"] == ["sin"]   # 사람인 보는대상이 안 보이면 여전히 걸림
        S = {"방": {"가로": 12, "세로": 14, "높이": 8, "야외": True}, "배우자리": [{"누구": "sae", "자리": [5, 6], "자세": "서기", "몸방향": 90, "컷": ["k03f"]}],
             "행인자리": [{"누구": "broker", "자리": [3.0, 11.6], "자세": "서기", "방향": 180}, {"누구": "seller", "자리": [11.3, 11.3], "자세": "앉기", "방향": 180, "컷": ["k03a"]}]}
        cams = [{"id": "부동산앞_컷k03f", "자리": [6.4, 3.6, 1.5], "보는점": [6, 6, 0.9], "세로화각": 46, "컷": "k03f", "배치인물": [{"누구": "sae", "자리": [5, 6], "자세": "서기"}, {"누구": "sin", "자리": [6, 6], "자세": "두팔들기"}]},
                {"id": "부동산앞_컷k03a", "자리": [5.5, 0.8, 1.4], "보는점": [5.5, 6, 1.7], "세로화각": 50},
                {"id": "부동산앞_전경", "자리": [5.5, 0.8, 1.4], "보는점": [5.5, 6, 1.7], "세로화각": 50}]
        sh = {x["id"]: [p["누구"] for p in x["인물"]] for x in B.scene3d_list(S, {"카메라": cams})}
        ok &= sh["부동산앞_컷k03f"] == ["sae", "sin"] and sh["부동산앞_컷k03a"] == ["sae", "seller"] and sh["부동산앞_전경"] == ["sae", "broker", "seller"]
        print("  인형 대조:", c1.get("더"), c2.get("일치"), c3.get("빠짐"), sh)
    finally: shutil.rmtree(d, ignore_errors=True)
    print("인형 수 ↔ 콘티 자체검사:", "통과" if ok else "실패"); return bool(ok)


def chain_selftest():
    import tempfile, shutil
    d = tempfile.mkdtemp(prefix="뼈대이음_"); ok = True
    try:
        n, b = next_request("첫장", "식탁", "밤", "sae", "중간", 1)
        ok &= b["인자"] == ["식탁", "밤", "sae", "중간", "--전체"] and b["파일"] == "뼈대시험"
        ok &= next_request("첫장", "식탁", "밤", "sae", "중간", 0) is None and next_request("전체", "식탁", "밤", "sae", "중간", 0) is None
        n2, b2 = next_request("전체", "식탁", "밤", "sae", "중간", 3); ok &= b2["파일"] == "컷그리기요청" and b2["인자"] == ["시작", "--이음"]
        ok &= put_request(d, n, b) == n and put_request(d, n + "_둘", b) is None and len(os.listdir(os.path.join(d, "요청"))) == 1
    finally: shutil.rmtree(d, ignore_errors=True)
    print("자동 이음 자체검사:", "통과" if ok else "실패"); return bool(ok)


def main(a):
    if a and a[0] == "자체검사": return 0 if (RC.self_test() and CK.self_test() and chain_selftest() and cast_selftest()) else 1
    chain = "--이음끔" not in a; a = [x for x in a if x != "--이음끔"]
    flags = [x for x in a if x.startswith("--")]; pos = [x for x in a if not x.startswith("--")]
    place, t, who, ang = (pos + ["식탁", "밤", "sae", "중간"][len(pos):])[:4]
    if not B.blender_exe(): print("블렌더 없음(D:\\art_train\\blender\\blender.exe) — 시험 못 함"); return 1
    sp = os.path.join(B.ART, "세트", f"{EP}_{place}.json"); S = B._load(sp)
    if not S: print("세트 명세 없음", sp); return 2
    root = os.path.join(B.ART, "입체", "뼈대시험", f"{place}_{t}"); mp, src = RC.load_map(); rec_p = os.path.join(root, "시험기록.json"); rec = B._load(rec_p, {}) or {}
    rec["맵핑표"] = {"읽은곳": src, "버전": mp.get("버전"), "건너뛴옛표": [{"경로": p_, "까닭": w_} for p_, w_ in RC.MAP_REJECTED]}   # 고침 2026-12-01(뼈대 원인 ②): 어느 표를 읽었는지 매번 남김
    J = B.shoot_order(S, [ang], [who], t); J["배우표시"] = [who]; cid = J["카메라"][0]["id"]
    first = os.path.join(root, "뼈대", "합격판정.json")
    if "--동작" in flags or "--전체" in flags or "--소품" in flags:
        ok = (B._load(first, {}) or {}).get("통과")
        if not ok: print("첫 장이 아직 합격하지 않음 — 먼저 인자 없이 돌릴 것(작업방식 표준: 첫 장 먼저)"); return 3
    if not flags:
        rb, tb = shoot_to(S, J, sp, os.path.join(root, "덩어리"), None, "덩어리판")
        if rb.get("엔진") != "블렌더": print("덩어리판이 블렌더로 안 찍힘"); return 1
        rr, tr = shoot_to(S, J, sp, os.path.join(root, "뼈대"), {"맵핑표": None}, "뼈대판")
        res = CK.evaluate(os.path.join(root, "뼈대"), os.path.join(root, "덩어리"), cid, mp)
        try: CK.bone_view(os.path.join(root, "뼈대", f"{cid}_배우뼈.png"), os.path.join(root, "뼈대", "뼈색보기.png"))
        except Exception: pass
        rec["첫장"] = {"맵핑표": src, "덩어리판초": tb, "뼈대판초": tr, "통과": res["통과"], "실패": res["실패"]}; B._dump(rec_p, rec)
        for i in res["항목"]: print(" ", "통과" if i["통과"] else "실패", i["항목"], str(i["내용"])[:120], flush=True)
        print("첫 장", "합격" if res["통과"] else "불합격 — " + " / ".join(res["실패"]))
        nx = next_request("첫장", place, t, who, ang, 1 if res["통과"] else 0) if chain else None
        if nx: put_request(B.ART, *nx)
        return 0 if res["통과"] else 1
    code = 0
    if "--동작" in flags:
        ov = {who: {"동작": "앉았다일어나기", "칸": 60}}
        rr, tr = shoot_to(S, J, sp, os.path.join(root, "뼈대동작"), {"맵핑표": None, "자세덮기": ov}, "동작 한 칸")
        res = CK.evaluate(os.path.join(root, "뼈대동작"), None, cid, mp); rec["동작"] = {"통과": res["통과"], "실패": res["실패"], "초": tr}
        print("동작 한 칸", "합격" if res["통과"] else "불합격 — " + " / ".join(res["실패"]))
        out = os.path.join(root, "가져오기시험.json"); bvh = os.path.join(os.environ.get("JJ_BVH_DIR") or os.path.join(B.ART, "자세", "동작_원본"), "16_15.bvh")
        r = subprocess.run([B.blender_exe(), "-b", "--factory-startup", "--disable-autoexec", "-P", os.path.join(CODE, "set_rig_import_test.py"), "--", bvh, "204", out],
                           capture_output=True, text=True, errors="ignore", timeout=900, creationflags=B.NOWIN)
        gi = B._load(out, {}) or {}; rec["내장가져오기"] = {"통과": gi.get("통과"), "최대": gi.get("최대"), "오류": gi.get("오류")}
        print("내장 BVH 가져오기 ↔ 자체 읽기:", gi.get("통과"), gi.get("최대"), gi.get("오류") or "")
        code = 0 if res["통과"] else 1
    if "--소품" in flags:
        props = ["휴대폰", "견적서", "서류", "안경", "형광펜", "줄자", "열쇠"]; rows = []
        for i, pn in enumerate(props):   # 한 번에 한 가지 소품(손은 번갈아) — 소품마다 컷 하나라 같은 블렌더 한 번에 묶음
            Jp = dict(J, 카메라=[dict(J["카메라"][0], id=f"{place}_소품{pn}")])
            rr, tr = shoot_to(S, Jp, sp, os.path.join(root, "소품", pn), {"맵핑표": None, "손소품덮기": {who: [{"이름": pn, "손": "오른" if i % 2 == 0 else "왼"}]}}, "소품 " + pn)
            res = CK.evaluate(os.path.join(root, "소품", pn), None, f"{place}_소품{pn}", mp); rows.append({"소품": pn, "통과": res["통과"], "실패": res["실패"]})
        ex = B._load(os.path.join(B.ART, "입체", "움직이는소품_예시.json")) or B._load(os.path.join(CODE, "..", "..", "art", "입체", "움직이는소품_예시.json"))
        # 고침 2026-12-01(뼈대 원인 ②): 예시 파일이 대표 컴퓨터에 없으면 말없이 넘어가 분모가 8 → 7 이 됐다. 이제 배달부가 art/입체 → D:\art_train\입체 로 보내고, 없으면 실패 한 줄로 셈
        if not ex:
            print("경첩 시험 건너뜀 — 움직이는소품_예시.json 없음(D:\\art_train\\입체)", flush=True); rows.append({"소품": "경첩(노트북 뚜껑)", "통과": False, "실패": ["경첩 시험 건너뜀: 움직이는소품_예시.json 없음"]})
        if ex:
            S2 = dict(S, 움직이는소품=ex); sp2 = os.path.join(root, "세트_경첩.json"); B._dump(sp2, S2)
            c0 = J["카메라"][0]; Jh = dict(J, 카메라=[dict(c0, id=f"{place}_뚜껑닫힘", 열림={"노트북뚜껑": 0}), dict(c0, id=f"{place}_뚜껑열림", 열림={"노트북뚜껑": 100})])
            rr, tr = shoot_to(S2, Jh, sp2, os.path.join(root, "경첩"), None, "경첩")
            bj = B._load(os.path.join(root, "경첩", "블렌더_기록.json"), {}) or {}; hm = (bj.get("점검") or {}).get("경첩측정")
            okh = isinstance(hm, list) and hm and all(h["끝오차_m"] <= mp["합격"]["경첩끝오차_m"] for h in hm)
            rows.append({"소품": "경첩(노트북 뚜껑)", "통과": bool(okh), "실패": [] if okh else [str(hm)[:160]]})
        rec["소품"] = rows; print("소품·경첩", f"{sum(r['통과'] for r in rows)}/{len(rows)}", [r["소품"] for r in rows if not r["통과"]])
        code = code or (0 if all(r["통과"] for r in rows) else 1)
    if "--전체" in flags:
        act_p = os.path.join(B.ART, "배치_동작", f"{EP}_{place}.json"); act = B._load(act_p)
        if not act: print("배치 파일 없음", act_p); return 2
        cams = []; nocam = []   # 고침 2026-12-02(정7): 분모는 배치 파일의 컷 수 — 카메라가 없는 컷은 말없이 빠지지 않고 「실패: 카메라 없음」
        for s in act["장"]:
            c = (S.get("컷카메라") or {}).get(s["id"])
            if not (c and "자리" in c): nocam.append(f"{place}_컷{s['id']}"); continue
            if c and "자리" in c: cams.append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [B.W0, B.H0], "id": f"{place}_컷{s['id']}", "각도": f"컷 {s['id']}",
                                               "컷": s["id"], "배치인물": [dict(p) for p in s.get("인물") or []], "보는대상": list((s.get("카메라") or {}).get("보는대상") or [])})
            # 고침 2026-12-02(03-6): 카메라에 그 컷 콘티 인물을 실어 보냄 — set_build.cut_people 이 이 사람만 세움(행인 인형이 모든 컷에 서던 것)
        if not cams:   # 찍을 컷이 0 이면 블렌더를 안 띄우고 실패로 끝냄(예전엔 종료 값 0·이음 없음으로 조용히 끝남)
            rec["전체"] = {"컷": [{"컷": x, "통과": False, "실패": ["카메라 없음(세트 컷카메라에 이 컷이 없거나 「자리」 없음)"]} for x in nocam],
                          "통과": f"0/{len(nocam)}", "건너뜀": 0, "카메라없음": len(nocam)}
            B._dump(rec_p, rec); print("배치 전체: 찍을 컷 0 — 카메라 없음", len(nocam), "컷", flush=True); return 1
        J2 = dict(J, 카메라=cams); rr, tr = shoot_to(S, J2, sp, os.path.join(root, "전체"), {"맵핑표": None, "배치": act_p}, "배치 전체")
        rows = [{"컷": x, "통과": False, "실패": ["카메라 없음(세트 컷카메라에 이 컷이 없거나 「자리」 없음)"]} for x in nocam]
        skip = {x["컷"]: x["까닭"] for x in (rr.get("건너뛴컷") or [])}   # 고침 2026-12-01(뼈대 원인 ①): 깊이 포화로 건너뛴 컷은 까닭을 그대로 적음
        for c in cams:
            if c["id"] in skip: rows.append({"컷": c["id"], "통과": False, "실패": ["건너뜀: " + skip[c["id"]]]}); continue
            res = CK.evaluate(os.path.join(root, "전체"), None, c["id"], mp)
            row = {"컷": c["id"], "통과": res["통과"], "실패": list(res["실패"]), "콘티인물": [p.get("누구") for p in c["배치인물"]]}
            cen = cast_gate(os.path.join(root, "전체", c["id"]), c)   # 그리기 전에: 인형 수 ≠ 콘티 인물 수면 이 컷은 불합격(컷그리기가 안 씀)
            row["인형"] = cen
            if cen.get("일치") is False:
                row["통과"] = False; row["실패"].append(cen_msg(cen))
            rows.append(row)
        rec["전체"] = {"컷": rows, "통과": f"{sum(r['통과'] for r in rows)}/{len(rows)}", "건너뜀": len(skip), "카메라없음": len(nocam), "블렌더끝코드": rr.get("블렌더끝코드"), "초": tr}; print("배치 전체", rec["전체"]["통과"], "· 건너뜀", len(skip))
        code = code or (0 if all(r["통과"] for r in rows) else 1)
        B._dump(rec_p, rec)   # 기록을 먼저 써야 컷그리기가 뼈대 컷을 읽음
        nx = next_request("전체", place, t, who, ang, sum(r["통과"] for r in rows)) if chain else None
        if nx: put_request(B.ART, *nx)
    B._dump(rec_p, rec); return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
