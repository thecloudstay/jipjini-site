# -*- coding: utf-8 -*-
r"""세트 찍기 작업 줄 입구 — 미술팀 요청 처리기 「실행」이 창 없이 부른다(2026-12-01 무대 감독, 세트 방식 시험 1).

  {"작업": "실행", "파일": "세트찍기", "인자": ["식탁", "밤", "k08b", "k12e"]}   ← 장소·시간대·(덧붙일 컷 카메라들)
  {"작업": "실행", "파일": "세트찍기", "인자": ["부동산앞", "낮"]}
  {"작업": "실행", "파일": "세트찍기", "인자": ["점검"]}                        ← 블렌더·CC0 자산 묶음 있는지만

하는 일
  ① D:\art_train\세트\s01L_<장소>.json 을 읽어 여섯 각도(대원경·전경·중간·가까이·부감·낮은앙각) + 덧붙인 컷 카메라 촬영 주문을 만듦
  ② 찍기 — 블렌더(D:\art_train\blender\blender.exe)가 있으면 블렌더(자산창고 CC0 가구를 상자 자리에), 없으면 scene3d(형태 조각)
     → D:\art_train\입체\세트\s01L_<장소>_<시간>\ 에 각도마다 색·깊이·윤곽·셀·부위·가림 + 모음.png·부위모음.png·찍기_기록.json
  ③ 칠만 얹는 그림 주문(색 밑그림 세기 0.35·0.5, 덧붙인 컷은 지금 본편 값 0.8 도 — 전·후 비교) → D:\art_train\주문\<회차>.json
  ④ 그 주문을 그리는 요청을 D:\art_train\요청\ 에 스스로 넣음(대표 손 없이 이어짐). 「--그리기끔」 인자를 주면 넣지 않음.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import set_build as B

EP = "s01L"


def main(a):
    if not a or a[0] == "점검": B.check(); return 0
    place, t = a[0], (a[1] if len(a) > 1 else None)
    extra = [x for x in a[2:] if x.startswith("k")]
    sp = os.path.join(B.ART, "세트", f"{EP}_{place}.json")
    S = B._load(sp)
    if not S: print("세트 명세 없음", sp, flush=True); return 2
    t = t or (S.get("시간대") or ["낮"])[0]
    J = B.shoot_order(S, t=t)
    for k in extra:
        c = (S.get("컷카메라") or {}).get(k)
        if not c or "자리" not in c: print("컷 카메라 없음", k, flush=True); continue
        J["카메라"].append({"자리": c["자리"], "보는점": c["보는점"], "세로화각": c["세로화각"], "기울기": c.get("기울기") or 0.0,
                          "화면": [B.W0, B.H0], "id": f"{place}_컷{k}", "각도": f"컷 {k}"})
    tag = f"{EP}_{place}_{t}"; out = os.path.join(B.ART, "입체", "세트", tag); os.makedirs(out, exist_ok=True)
    jp = os.path.join(out, "촬영.json"); B._dump(jp, J)
    led = os.path.join(B.ART, "자산창고", "자산창고_대장.json")
    r = B.shoot(sp, jp, out, "자동", led if os.path.exists(led) else None)
    print(json.dumps({k: v for k, v in r.items() if k != "장"}, ensure_ascii=False), flush=True)
    if r.get("엔진") in (None, "없음"): return 1
    rn = f"{EP}_세트{place}{t}"
    po = B.paint_order(J, f"입체/세트/{tag}", rn, (0.35, 0.5))
    for c in J["카메라"]:   # 덧붙인 컷: 지금 본편 값(0.8)도 — 같은 세트 밑그림에서 세기만 다른 전·후
        if str(c.get("각도", "")).startswith("컷"):
            po["주문"] += B.paint_order(dict(J, 카메라=[c]), f"입체/세트/{tag}", rn, (0.8,))["주문"]
    B._dump(os.path.join(B.ART, "주문", rn + ".json"), po)
    print("주문", rn, len(po["주문"]), "장", flush=True)
    if "--그리기끔" not in a:
        rq = os.path.join(B.ART, "요청", f"9_{rn}.json")
        with open(rq, "w", encoding="utf-8") as f: json.dump({"작업": "그리기", "회차": rn, "단계": "완성"}, f, ensure_ascii=False)
        print("요청 넣음", rq, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
