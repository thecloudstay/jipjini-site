# -*- coding: utf-8 -*-
r"""배정에서 「집」으로 온 장만 대표 컴퓨터에서 그린다(캐글 몫은 건드리지 않음). 미술팀 요청 처리기가 창 없이 띄움.

  {"작업": "실행", "파일": "집그리기", "인자": ["<회차>", "완성"]}
읽는 것: D:\art_train\주문\<회차>_집ids.txt (draw_assign.py 가 만듦) — 「전체」면 회차 전체(덧칠·큐원 주문은 각자 대본으로)
결과 자리: painter 와 같음 D:\art_train\결과\<회차>\<단계>\
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import painter  # noqa: E402

if __name__ == "__main__":
    rn = sys.argv[1]
    st = sys.argv[2] if len(sys.argv) > 2 else "완성"
    p = os.path.join(painter.ART, "주문", rn + "_집ids.txt")
    ids = set(open(p, encoding="utf-8").read().split()) if os.path.exists(p) else set()
    if not ids:
        print("집으로 배정된 장 없음:", p); sys.exit(0)
    if "전체" in ids:
        print("「전체」 배정 — 회차 전체를 painter 로 그림(큐원·덧칠 주문이면 해당 대본으로 돌릴 것)")
        ids = None
    print("그린 장수:", painter.paint(rn, st, ids))
