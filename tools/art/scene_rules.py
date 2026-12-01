# -*- coding: utf-8 -*-
"""생활 규칙 입히기 — 장소에 따라 신발 같은 차림을 그림 지시문에 저절로 붙인다(생활규칙.json). 검수 항목도 내준다.
   규칙(지시문, 인물들) → (붙일 글, 장소 이름, 검수 항목).   python3 scene_rules.py 점검"""
import json, os, re
R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "생활규칙.json"), encoding="utf-8"))
OUT = ("집밖", "가게·사무실")
def place_of(text, place=None):
    if place in R["장소"]: return place
    t = (text or "").lower()
    for k in ("현관", "가게·사무실", "집밖", "집안"):   # 겹치면 이 차례로(사무실에도 창문이 있고, 현관에도 「밖」이 나온다)
        if any(w.lower() in t for w in R["장소"][k]["낱말"]): return k
    return None
TIGHT = ("close-up", "close up", "close shot", "chest-up", "chest up", "bust shot", "waist up", "waist-up", "upper body", "from the chest", "from the waist",
         "over-the-shoulder", "over the shoulder", "face", "insert shot", "근접", "가슴", "허리", "얼굴", "어깨너머")
WIDE = ("full body", "full-body", "head to feet", "wide shot", "long shot", "feet", "foot", "shoes", "전신", "멀리", "발")
def tight(text):
    """발이 화면에 안 나오는 크기인가(가까운 화면). 발·전신 낱말이 있으면 아니다."""
    t = " ".join(re.split(r"(?<=[.!?])\s+", (text or "").lower())[:3])   # 화면 설명은 앞 세 문장. 뒤쪽 배경 묘사의 「shoes」 같은 낱말에 걸리지 않게
    return any(w in t for w in TIGHT) and not any(w in t for w in WIDE)
CROP = (" Framing rule: keep this exact shot size; crop the picture tightly as described, the legs and feet are outside the frame and must not be shown; "
        "do not pull the camera back to a full body view.")
NOUN = {"sae": "woman", "sin": "man", "엄마": "mother"}   # 2026-12-01: 엄마를 「older woman」이라 부르면 회색 머리로 끌려감 → mother
def rule(text, who=(), place=None, shoes=None):
    """shoes(2026-12-01 본편 4차): {인물: 신발 낱말} — 의상 대장 벌의 「지시어_신발」(주문 「신발」). 있으면 생활규칙 「인물신발」보다 먼저."""
    p = place_of(text, place)
    if not p: return (CROP if tight(text) else ""), None, []
    if tight(text): return CROP, p, []   # 발이 안 나오는 화면에 신발 글을 붙이면 신발을 보여 주려고 전신으로 물러난다(2026-11-30 원인)
    v = R["장소"][p]; side = "밖" if p in OUT else "안"
    pick = lambda w: (shoes or {}).get(w) or (R["인물신발"].get(w) or {}).get(side)
    per = [f"the {NOUN.get(w, 'person')} wears {pick(w)}" for w in who if pick(w)]
    say = " Footwear rule (this overrides the footwear in the reference images): " + v["신발"] + ("; " + "; ".join(per) if per else "") + "."
    return say, p, v["검수"]
def motion(text):
    """영상 지시문에 붙일 동작 규칙 글(뛰기·달리기·앉기 낱말이 있으면)과 검수 항목."""
    t = (text or "").lower(); add = [v["붙일글"] for v in R["동작"]["낱말"].values() if any(w.lower() in t for w in v["찾는말"])]
    return (" " + " ".join(add) if add else ""), R["동작"]["검수"]
if __name__ == "__main__":
    m = motion("the man jumps high with joy"); assert "lands on the floor" in m[0] and motion("she smiles")[0] == ""
    a = rule("... Background: an evening apartment living room with a low sofa", ["sae", "sin"]); assert a[1] == "집안" and "no shoes" in a[0]
    b = rule("she looks up at a tall old gray apartment building", ["sae"]); assert b[1] == "집밖" and "sneakers" in b[0]
    c = rule("Background: a small real estate office with a desk", ["sae", "sin"]); assert c[1] == "가게·사무실"
    d = rule("Background: an apartment entrance hall with an open front door", ["엄마", "sae"]); assert d[1] == "현관"
    assert rule("plain white background", ["sae"])[1] is None
    e = rule("Chest-up close shot. Background: a small real estate office with a desk", ["sae", "sin"]); assert "sneakers" not in e[0] and "must not be shown" in e[0]
    f = rule("Full body shot. Background: an evening apartment living room with a sofa", ["sae"]); assert "slippers" in f[0]
    g = rule("Full body shot. Background: an evening apartment living room with a sofa", ["sin", "엄마"], shoes={"sin": "black slippers"})
    assert "the man wears black slippers" in g[0] and "the mother wears white socks" in g[0] and "older woman" not in g[0]
    print("자체 검사 통과: 장소", len(R["장소"]), "곳")
