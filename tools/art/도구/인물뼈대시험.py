# -*- coding: utf-8 -*-
# 인물 뼈대(자세 점 지도) 시험 드라이버(SDK작업 인물뼈대시험 2026-12-03, 새 파일 — qwen_edit.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "인물뼈대시험", "인자": ["<주문 이름>"]}  ·  미리보기: python 인물뼈대시험.py <주문 이름> 보기
#  주문서 각 항목(흰바탕 방식이 아니라 「배치」 + 「배치캔버스」 길 — 캔버스가 곧 <image1>):
#    「배치」      — <image1> 캔버스(흰 판 또는 흰 바탕 위 인형층)
#    「참고그림」  — [경로…] 인물 기준 그림 자리(<image2>·<image3>)
#    「점지도」    — 자세 점 지도. 참고 그림 뒤 마지막 그림(<imageN>)으로 덧붙임(읽기 노드는 16장까지 받음 — 3장 한도 없음)
#    「전문지시」  — 지시문 전문(자동 꼬리 문장을 붙이지 않고 이 글 그대로)
#  덧칠 0 · 크기 맞춤 없음 · 변형 끔.
import io, json, os, re, sys
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import qwen_edit as Q


def main(rn, look=False):
    order = json.load(io.open(os.path.join(Q.ART, "주문", rn + ".json"), encoding="utf-8"))
    byid = {g.get("id"): g for g in order.get("그림") or []}
    ap = lambda q: q if os.path.isabs(q) else os.path.join(Q.ART, q.replace("/", os.sep))
    plan0 = Q.ep_plan

    def plan(order_, rn_, *a, **k):
        p = plan0(order_, rn_, *a, **k)
        for j in p["본"]:
            g = byid.get(j["이름"]) or {}
            refs = [ap(x) for x in g.get("참고그림") or []]
            sk = ap(g["점지도"]) if g.get("점지도") else None
            for x in refs + ([sk] if sk else []): assert os.path.exists(x), f"{j['이름']}: 그림 없음 {x}"
            j["pose"] = refs[0] if refs else None
            j["layout"] = refs[1] if len(refs) > 1 else None
            j["덧참고"] = [sk] if sk else []
            if g.get("전문지시"): j["prompt"] = g["전문지시"]
            j.setdefault("기록", {}).update(참고그림=refs, 점지도=sk, 캔버스그림=j["ref"])
            n = 1 + len(refs) + bool(sk)
            over = sorted({int(b[6:-1]) for b in re.findall(r"<image\d+>", j["prompt"])} - set(range(1, n + 1)))
            assert not over, f"{j['이름']}: 없는 그림 번호 {over}"
            print(f"  {j['이름']}: 캔버스 {os.path.basename(j['ref'])} · 참고 {[os.path.basename(x) for x in refs]} · 점지도 {os.path.basename(sk) if sk else '-'} (그림 {n}장)", flush=True)
        return p

    Q.ep_plan = plan
    Q._ep_retouch = lambda mjobs, rd: (print("  ── 인물뼈대시험: 덧칠 0", flush=True), 0)[1]
    if look:
        for j in plan(order, rn)["본"]:
            print("\n==", j["이름"], "| 캔버스", j["ref"], "| 참고", j.get("pose"), j.get("layout"), "| 덧", j.get("덧참고"), "| 씨앗", j["seed"])
            print(j["prompt"])
        return
    Q.main_episode(rn)


if __name__ == "__main__":
    main(sys.argv[1], look=len(sys.argv) > 2 and sys.argv[2] == "보기")
