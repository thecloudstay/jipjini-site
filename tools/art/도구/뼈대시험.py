# -*- coding: utf-8 -*-
r"""뼈대 인형 시험 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 3D 감독).

  {"작업":"실행","파일":"뼈대시험","인자":[]}                              ← 첫 장: 식탁·밤·배우 sae 1명·각도 「중간」 한 컷(덩어리판 ↔ 뼈대판)
  {"작업":"실행","파일":"뼈대시험","인자":["식탁","밤","sae","중간"]}       ← 같은 뜻(장소·시간·배우·각도 바꿀 수 있음)
  {"작업":"실행","파일":"뼈대시험","인자":["--동작"]}                       ← 첫 장 통과 뒤: 같은 컷에 동작 기록 한 칸(앉았다일어나기 60칸)을 입힘 + 내장 가져오기 비교
  {"작업":"실행","파일":"뼈대시험","인자":["--전체"]}                       ← 첫 장 통과 뒤: 배치_동작\s01L_<장소>.json 의 컷 카메라(세트의 컷카메라가 있는 컷)를 뼈대 인형으로
  python 뼈대시험.py 자체검사                                              ← 블렌더 없이(계산·판정 규칙)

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


def main(a):
    if a and a[0] == "자체검사": return 0 if (RC.self_test() and CK.self_test()) else 1
    flags = [x for x in a if x.startswith("--")]; pos = [x for x in a if not x.startswith("--")]
    place, t, who, ang = (pos + ["식탁", "밤", "sae", "중간"][len(pos):])[:4]
    if not B.blender_exe(): print("블렌더 없음(D:\\art_train\\blender\\blender.exe) — 시험 못 함"); return 1
    sp = os.path.join(B.ART, "세트", f"{EP}_{place}.json"); S = B._load(sp)
    if not S: print("세트 명세 없음", sp); return 2
    root = os.path.join(B.ART, "입체", "뼈대시험", f"{place}_{t}"); mp, src = RC.load_map(); rec_p = os.path.join(root, "시험기록.json"); rec = B._load(rec_p, {}) or {}
    J = B.shoot_order(S, [ang], [who], t); J["배우표시"] = [who]; cid = J["카메라"][0]["id"]
    first = os.path.join(root, "뼈대", "합격판정.json")
    if "--동작" in flags or "--전체" in flags:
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
        print("첫 장", "합격" if res["통과"] else "불합격 — " + " / ".join(res["실패"])); return 0 if res["통과"] else 1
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
    if "--전체" in flags:
        act_p = os.path.join(B.ART, "배치_동작", f"{EP}_{place}.json"); act = B._load(act_p)
        if not act: print("배치 파일 없음", act_p); return 2
        cams = []
        for s in act["장"]:
            c = (S.get("컷카메라") or {}).get(s["id"])
            if c and "자리" in c: cams.append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0, "화면": [B.W0, B.H0], "id": f"{place}_컷{s['id']}", "각도": f"컷 {s['id']}"})
        J2 = dict(J, 카메라=cams); rr, tr = shoot_to(S, J2, sp, os.path.join(root, "전체"), {"맵핑표": None, "배치": act_p}, "배치 전체")
        rows = []
        for c in cams:
            res = CK.evaluate(os.path.join(root, "전체"), None, c["id"], mp); rows.append({"컷": c["id"], "통과": res["통과"], "실패": res["실패"]})
        rec["전체"] = {"컷": rows, "통과": f"{sum(r['통과'] for r in rows)}/{len(rows)}", "초": tr}; print("배치 전체", rec["전체"]["통과"])
        code = code or (0 if all(r["통과"] for r in rows) else 1)
    B._dump(rec_p, rec); return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
