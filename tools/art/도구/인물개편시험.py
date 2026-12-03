# -*- coding: utf-8 -*-
# 인물개편 시험 드라이버(SDK작업 인물개편 2026-12-03, 새 파일 — qwen_edit.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "인물개편시험", "인자": ["<주문 이름>"]}
#  주문서 맨 위 「개편」 칸:
#    「덧칠할것」: [id…]  — 이 장만 덧칠한다. 덧칠은 합성본(<id>.png, 셀 지도 위)이 아니라 흰 바탕 층(<id>_흰바탕.png)의 사본
#                         <id>_흰바탕덧칠.png 에 한다(지금 길은 합성본만 덧칠해 정작 쓰는 흰 바탕 층은 덧칠이 안 됨 — 시험에서 밝힘).
#                         목록에 없는 장은 덧칠하지 않는다(= 덧칠 0). 주문서점검 공정점검이 「덧칠」 칸을 요구하므로 주문에는 「덧칠」 칸을 두고,
#                         실제로 덧칠할 장은 여기서 고른다.
#    「그림체참고」: 그림 경로(art_train 기준) · 「그림체참고할것」: [id…] — 이 장들은 그 그림을 마지막 참고 그림(<imageN>)으로 덧붙이고
#                         「그림체만 가져온다」는 문장을 지시문 끝에 붙인다(흰바탕 길은 덧참고를 주문에서 받지 않아 여기서 붙임).
import io, json, os, sys
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import qwen_edit as Q

STYLE_SAY = (" <image{n}> is only a drawing-style sample from the same show: take from it only the drawing style — the ink line weight, "
             "the flat two-tone cel paint, the shape of the hard shadows, the way the eyes and the hair locks are drawn. "
             "The people in this picture are only {who}, placed exactly on the flat figures; the person, face, pose, clothes and framing of <image{n}> are not used.")


def main(rn):
    path = os.path.join(Q.ART, "주문", rn + ".json")
    order = json.load(io.open(path, encoding="utf-8"))
    cfg = order.get("개편") or {}
    paint = set(cfg.get("덧칠할것") or [])
    sref = cfg.get("그림체참고"); sref = os.path.join(Q.ART, sref) if (sref and not os.path.isabs(sref)) else sref
    sids = set(cfg.get("그림체참고할것") or [])
    if sids: assert sref and os.path.exists(sref), f"그림체참고 그림 없음 {sref}"
    plan0, ret0 = Q.ep_plan, Q._ep_retouch

    def plan(order_, rn_, *a, **k):
        p = plan0(order_, rn_, *a, **k)
        for j in p["본"]:
            if j["이름"] in sids:
                n = 1 + bool(j.get("pose")) + bool(j.get("layout")) + 1
                who = "the characters from <image2>" + (" and <image3>" if j.get("layout") else "")
                j["덧참고"] = [sref]
                j["prompt"] = j["prompt"].rstrip() + STYLE_SAY.format(n=n, who=who)
                j.setdefault("기록", {})["그림체참고"] = sref
                print(f"  {j['이름']}: 그림체 참고 <image{n}> 덧붙임", flush=True)
        return p

    def retouch(mjobs, rd):
        import shutil
        todo = []
        for j in mjobs:
            if j["이름"] not in paint: continue
            w = j["dst"][:-4] + "_흰바탕.png"
            src = w if os.path.exists(w) else j["dst"]
            if not os.path.exists(src): continue
            dst = j["dst"][:-4] + "_흰바탕덧칠.png"
            if not os.path.exists(dst[:-4] + ".json"): shutil.copyfile(src, dst)
            todo.append(dict(j, dst=dst, 이름=j["이름"] + "_흰바탕덧칠"))
        print(f"  ── 개편시험 덧칠: {len(todo)}장(흰 바탕 층 사본) · 나머지 {len(mjobs) - len(todo)}장은 덧칠 안 함", flush=True)
        return ret0(todo, rd) if todo else 0

    Q.ep_plan, Q._ep_retouch = plan, retouch
    Q.main_episode(rn)


if __name__ == "__main__":
    main(sys.argv[1])
