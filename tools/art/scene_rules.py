# -*- coding: utf-8 -*-
"""생활 규칙 입히기 — 장소에 따라 신발 같은 차림을 그림 지시문에 저절로 붙인다(생활규칙.json). 검수 항목도 내준다.
   규칙(지시문, 인물들) → (붙일 글, 장소 이름, 검수 항목).   python3 scene_rules.py 점검"""
import json, os
R = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "생활규칙.json"), encoding="utf-8"))
OUT = ("집밖", "가게·사무실")
def place_of(text, place=None):
    if place in R["장소"]: return place
    t = (text or "").lower()
    for k in ("현관", "가게·사무실", "집밖", "집안"):   # 겹치면 이 차례로(사무실에도 창문이 있고, 현관에도 「밖」이 나온다)
        if any(w.lower() in t for w in R["장소"][k]["낱말"]): return k
    return None
def rule(text, who=(), place=None):
    p = place_of(text, place)
    if not p: return "", None, []
    v = R["장소"][p]; side = "밖" if p in OUT else "안"
    per = [f"the {'woman' if w == 'sae' else 'man' if w == 'sin' else 'older woman'} wears {R['인물신발'][w][side]}" for w in who if w in R["인물신발"]]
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
    print("자체 검사 통과: 장소", len(R["장소"]), "곳")
