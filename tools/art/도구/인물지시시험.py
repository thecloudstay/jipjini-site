# -*- coding: utf-8 -*-
# 인물 지시 개편 관문 시험 드라이버(SDK작업 인물지시개편 2026-12-03, 새 파일 — qwen_edit.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "인물지시시험", "인자": ["<주문 이름>"]}  ·  미리보기(그리지 않음): python 인물지시시험.py <주문 이름> 보기
#  주문서 각 항목의 「참고그림」 칸:
#    없으면 — 늘 쓰던 큐원 기준 그림(규격서\인물\<인물>_큐원기준.png)
#    [경로, 경로] — 인물 기준 그림 자리(<image2>·<image3>)를 이 그림으로 바꿈(art_train 기준 경로)
#    []      — 참고 그림을 하나도 넣지 않음(<image1> 인형 캔버스만). 지시문의 <image2>·<image3>·「reference image」 말을 글 묘사로 바꿈.
#  덧칠은 하지 않는다(덧칠 0). 크기 맞춤도 하지 않는다 — 판정은 <id>_흰바탕.png(그린 그대로)로.
import io, json, os, re, sys
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import qwen_edit as Q

NOREF = [   # 참고 그림 없는 갈래: 자동으로 붙는 꼬리 문장의 그림 번호 말을 글 묘사로
    (r"Keep the same (?:two )?characters? as <image2>(?: and <image3>)?\.\s*", ""),
    (r" with the character from <image2> and the flat (\w[\w\- ]*?) figure with the character from <image3>: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>,",
     r" and the flat \1 figure with the characters described above: the face, hairstyle, clothes and colors written above, in the art style written above,"),
    (r" with the character from <image2>: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>,",
     r" with the character described above: the face, hairstyle, clothes and colors written above, in the art style written above,"),
    (r"(?:the woman|the man|the mother) from <image[23]>", lambda m: m.group(0).split(" from ")[0]),
    (r"every piece of clothing uses only the colors of that character's reference image", "every piece of clothing uses only the colors written above"),
    (r"Fixed character design that overrides the reference images", "Fixed character design"),
    (r" exactly like in the reference image", ""),
    (r"\s*\(?<image[23]>\)?", ""),
]

def noref(p):
    for a, b in NOREF: p = re.sub(a, b, p)
    return p

def main(rn, look=False):
    path = os.path.join(Q.ART, "주문", rn + ".json")
    order = json.load(io.open(path, encoding="utf-8"))
    byid = {g.get("id"): g for g in order.get("그림") or []}
    ap = lambda q: q if os.path.isabs(q) else os.path.join(Q.ART, q.replace("/", os.sep))
    plan0 = Q.ep_plan

    def plan(order_, rn_, *a, **k):
        p = plan0(order_, rn_, *a, **k)
        for j in p["본"]:
            g = byid.get(j["이름"]) or {}
            if "참고그림" not in g: continue
            refs = [ap(x) for x in g["참고그림"]]
            for x in refs: assert os.path.exists(x), f"{j['이름']}: 참고 그림 없음 {x}"
            j["pose"] = refs[0] if refs else None
            j["layout"] = refs[1] if len(refs) > 1 else None
            if not refs: j["prompt"] = noref(j["prompt"])
            j.setdefault("기록", {})["참고그림"] = refs
            print(f"  {j['이름']}: 참고 그림 {len(refs)}장 {[os.path.basename(x) for x in refs]}", flush=True)
        return p

    Q.ep_plan = plan
    Q._ep_retouch = lambda mjobs, rd: (print("  ── 인물지시시험: 덧칠 0", flush=True), 0)[1]
    if look:
        p = plan(order, rn)
        for j in p["본"]:
            print("\n==", j["이름"], "| 캔버스", j["ref"], "| 참고", j.get("pose"), j.get("layout"), "| 씨앗", j["seed"])
            print(j["prompt"])
            bad = re.findall(r"<image\d>", j["prompt"])
            n = 1 + bool(j.get("pose")) + bool(j.get("layout"))
            over = [b for b in bad if int(b[6:-1]) > n]
            if over: print("  !! 없는 그림 번호:", sorted(set(over)))
        return
    Q.main_episode(rn)


if __name__ == "__main__":
    main(sys.argv[1], look=len(sys.argv) > 2 and sys.argv[2] == "보기")
