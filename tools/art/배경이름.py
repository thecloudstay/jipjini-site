# -*- coding: utf-8 -*-
r"""배경 지시문에 3D 지도 속 물건 이름 넣기(대표 12-02 19:35 「1~3번 동시 적용」 중 2번).
컷 3D 지도(<배치>_셀.png)와 같은 자리의 <..>_식별.png · <..>_식별표.json 을 읽어, 화면에 보이는 물건을 왼쪽부터 영어 이름으로 늘어놓는다.
식별표 색은 선형값, 식별 그림은 sRGB 로 저장돼 있어 바꿔서 대조한다(12-02 19:45 확인 — 그대로 대조하면 하나도 안 맞음).
qwen_edit 의 배경(인물 「배경」) 지시문 끝에 붙는다. 파일이 없거나 실패하면 빈 글(그리기는 그대로 돎).
"""
import json, os

ART = r"D:\art_train"
EN = {"현관문": "an apartment steel front door", "난간기둥": "railing posts", "방범창": "window security bars",
 "차체": "a small parked 1990s Korean car", "차대": "a small 1-ton pickup truck", "나무": "a street tree with a leafy crown", "관목": "low shrubs",
 "주차턱": "parking curb stops", "분리수거함": "recycling bins", "전선": "power lines", "먼건물": "distant apartment buildings", "화분": "a potted plant",
 "화단": "a raised concrete flower bed with plants", "전봇대": "a concrete utility pole", "자전거": "a bicycle with a front basket",
 "입간판": "a small A-frame real estate sign board on the sidewalk", "볼라드": "short yellow bollards", "건물": "an old four-story apartment building",
 "물탱크": "a rooftop water tank", "계단실": "the stairwell entrance", "난간": "a metal railing", "보도": "the sidewalk", "가로등": "a street lamp",
 "경비실": "a small guard booth", "게시판": "a notice board", "스티로폼 텃밭": "styrofoam vegetable boxes", "널어 둔 이불": "a blanket hung out to air",
 "TV 안테나": "TV antennas", "부동산건물": "the small real estate agency building", "차양": "a shop awning", "부동산문": "the agency glass door",
 "유리창": "the agency front window with listing papers", "가게건물": "a small corner shop", "가게유리문": "the shop glass door", "가게차양": "the shop awning",
 "평상": "a low wooden pyeongsang bench platform", "옆건물": "the neighboring building", "인도": "the sidewalk", "오토바이": "a delivery scooter",
 "자판기": "a drink vending machine", "우체통": "a red post box", "가게앞상자": "crates in front of the shop", "큰 화분": "a large potted plant",
 "공중전화": "a public phone booth", "쓰레기 봉투": "trash bags", "현수막": "a cloth banner", "맨홀": "a manhole cover", "간판": "a shop sign",
 "돌출간판": "a projecting shop sign", "식탁": "a small dining table", "식탁의자": "dining chairs", "냉장고": "a fridge", "싱크대": "the kitchen counter",
 "가스레인지": "a gas stove", "전자레인지": "a microwave", "상부장": "upper kitchen cabinets", "이삿짐상자": "moving boxes", "쓰레기통": "a small trash can",
 "형광등": "a fluorescent ceiling light", "TV 장식장": "a TV cabinet", "소파": "a sofa with a lace cover", "거실탁자": "a glass coffee table",
 "브라운관 TV": "a CRT TV", "액자": "a framed picture", "커튼": "curtains", "신발장": "a shoe cabinet", "거울": "a wall mirror", "인터폰": "an intercom",
 "벽걸이 옷걸이": "a wall coat hook", "걸어 둔 겉옷": "a coat on the hook", "장우산": "a long umbrella", "우산꽂이": "an umbrella stand",
 "벽걸이 달력": "a wall calendar", "벽시계": "a wall clock", "노트북본체": "a laptop", "메모판": "a memo board", "전기밥솥": "a rice cooker",
 "책상": "a desk", "책상의자": "a desk chair", "침대": "a bed", "이불": "a blanket", "옷장": "a wardrobe", "서랍장": "a chest of drawers", "스탠드": "a desk lamp"}
SKIP_GROUP = {"벽:북", "벽:서", "벽:남", "벽:동", "바닥", "천장", "창밖"}
MIN_SHARE = 0.004


def _srgb(c):
    import numpy as np
    c = np.asarray(c, float) / 255
    return np.where(c > 0.0031308, 1.055 * c ** (1 / 2.4) - 0.055, 12.92 * c) * 255


def visible(base):
    """base = 지도 경로에서 「_셀.png」를 뗀 것 → 보이는 물건 영어 이름(왼쪽부터)."""
    import numpy as np
    from PIL import Image
    tab = json.load(open(base + "_식별표.json", encoding="utf-8"))
    im = Image.open(base + "_식별.png").convert("RGB"); W = im.size[0]
    a = np.asarray(im).reshape(-1, 3).astype(float)
    T = np.array([_srgb(x["색"]) for x in tab])
    u, inv = np.unique(a, axis=0, return_inverse=True)
    d = ((u[:, None, :] - T[None]) ** 2).sum(-1); j = d.argmin(1); ok = np.sqrt(d.min(1)) < 4
    inv = inv.reshape(-1); lab = np.where(ok[inv], j[inv], -1); xs = np.arange(len(lab)) % W; out = {}
    for ti, t in enumerate(tab):
        if t.get("묶음") in SKIP_GROUP: continue
        en = EN.get(t.get("종류"))
        if not en: continue
        m = lab == ti; s = float(m.mean())
        if s < MIN_SHARE: continue
        if en not in out or out[en][0] < s: out[en] = (s, float(xs[m].mean()))
    return [k for k, v in sorted(out.items(), key=lambda kv: kv[1][1])]


def say(g, art=ART):
    """그림 항목 g(「배치」가 3D 지도) → 지시문에 붙일 글. 실패하면 빈 글."""
    p = g.get("배치") or ""
    if not p.endswith("_셀.png"): return ""
    p = p if os.path.isabs(p) else os.path.join(art, p.replace("/", os.sep))
    try: things = visible(p[:-len("_셀.png")])
    except Exception: return ""
    t = ""
    if things: t += " The flat colored shapes in <image1> are, from left to right: " + "; ".join(things) + ". Draw each of them as that real thing at exactly its shape, place and size."
    return t + " Empty scene: no people, no figures, no statues, no mannequins anywhere."
