# -*- coding: utf-8 -*-
"""현장 도구(/pro/) 공정 자료 만들기 — 콘솔의 「세부공정 표준」(phase_detail.gs)을 읽어 data/pro-phases.json 으로 옮긴다.
표준이 바뀌면 다시 돌린다:  python3 tools/pro_phases.py ../jipjini-console/console/src/phase_detail.gs
공정표 작성기·작업일보가 이 파일 하나를 읽는다(세부 순서·검수 포인트·주문 마감일이 콘솔과 같아진다)."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "pro-phases.json")

# 공정표 작성기 묶음. days = 20평대 이하 / 30평대 / 40평대 이상 작업일. noise = 소음 공정(휴일 배제).
# after = [앞 묶음, 그 묶음이 끝난 뒤 비워야 하는 달력일, 이유] · with = 같은 날 같이 들어가는 묶음(기간이 겹친다)
BLOCKS = [
    {"id": "prep",  "label": "보양·사전 준비", "phase": 1, "days": [1, 1, 1], "noise": False, "must": True},
    {"id": "demo",  "label": "철거",           "phase": 2, "days": [1, 2, 3], "noise": True},
    {"id": "sash",  "label": "창호",           "phase": 3, "days": [1, 1, 2], "noise": True,  "pick": "창호"},
    {"id": "pipe",  "label": "설비·욕실 방수", "phase": 3, "days": [2, 2, 3], "noise": True,  "pick": "설비|방수"},
    {"id": "elec",  "label": "전기 배선",      "phase": 3, "days": [1, 1, 2], "noise": True,  "pick": "전기", "with": "pipe"},
    {"id": "wood",  "label": "목공·문",        "phase": 4, "days": [3, 4, 6], "noise": True},
    {"id": "tile",  "label": "타일",           "phase": 5, "days": [2, 3, 4], "noise": True,  "pick": "타일", "after": ["pipe", 3, "욕실 방수 양생 48~72시간"]},
    {"id": "paint", "label": "도장·필름",      "phase": 5, "days": [2, 3, 4], "noise": False, "pick": "도장|필름", "with": "tile"},
    {"id": "floor", "label": "바닥(마루·장판)", "phase": 6, "days": [1, 2, 3], "noise": True,  "pick": "바닥"},
    {"id": "bath",  "label": "욕실 도기·천장", "phase": 6, "days": [1, 1, 2], "noise": False, "pick": "욕실", "with": "floor", "after": ["tile", 1, "줄눈 양생 24시간"]},
    {"id": "paper", "label": "도배",           "phase": 7, "days": [2, 2, 3], "noise": False},
    {"id": "furn",  "label": "싱크대·가구",    "phase": 8, "days": [1, 1, 2], "noise": True,  "pick": "싱크|가구|붙박이", "after": ["paper", 1, "도배 건조 24~48시간(환기 금지)"]},
    {"id": "light", "label": "조명·마감 기구", "phase": 8, "days": [1, 1, 1], "noise": False, "pick": "조명|도어락", "with": "furn"},
    {"id": "clean", "label": "청소·준공 검수", "phase": 8, "days": [1, 1, 2], "noise": False, "must": True, "pick": "청소|준공"},
]
# 주문 마감(그 묶음 시작일 기준 달력일) — 콘솔 PD_ORDER_LEAD 와 같은 값
LEAD_BLOCK = {"창호(샷시)": "sash", "욕실 방수재·배관 자재": "pipe", "문·문틀(ABS/멤브레인)": "wood", "목자재·몰딩·석고보드": "wood", "타일(욕실·주방·현관)": "tile",
              "도장재·필름": "paint", "도기(양변기·세면대·수전·악세서리)": "bath", "마루·장판": "floor", "욕실 천장(SMC)·환풍기": "bath", "벽지·부자재": "paper",
              "싱크대·붙박이장": "furn", "조명 기구·스위치·콘센트 커버": "light", "도어락·거울·커튼·블라인드": "light"}

def parse(src):
    s = open(src, encoding="utf-8").read()
    body = s[s.index("var PHASE_DETAIL"):s.index("// ─", s.index("var PHASE_DETAIL"))]
    phases = {}
    for m in re.finditer(r"(\d+):\s*\{\s*label:\s*'([^']+)',\s*items:\s*\[(.*?)\]\s*\}", body, re.S):
        items = []
        for row in re.findall(r"\[((?:'[^']*'\s*,?\s*)+)\]", m.group(3)):
            c = re.findall(r"'([^']*)'", row)
            if len(c) >= 7:
                items.append({"name": c[0], "who": c[1], "dur": c[2], "pre": c[3], "cure": c[4], "check": c[5], "cust": c[6] == "○"})
        phases[int(m.group(1))] = {"label": m.group(2), "items": items}
    leads = [{"item": a, "days": int(b), "note": c, "block": LEAD_BLOCK.get(a, "")}
             for a, b, c in re.findall(r"\{ phase: \d+, item: '([^']+)', days: (\d+), note: '([^']*)' \}", s)]
    return phases, leads

def main():
    if len(sys.argv) < 2:
        sys.exit("콘솔 phase_detail.gs 경로를 주세요")
    phases, leads = parse(sys.argv[1])
    assert len(phases) == 8 and sum(len(p["items"]) for p in phases.values()) >= 40, "세부공정 표준을 다 읽지 못했습니다"
    assert all(l["block"] for l in leads) and len(leads) >= 10, "주문 마감 항목이 묶음과 안 맞습니다"
    blocks = []
    for b in BLOCKS:
        b = dict(b); pick = b.pop("pick", None)
        its = phases[b["phase"]]["items"]
        if pick: its = [i for i in its if re.search(pick, i["name"] + " " + i["who"])]
        elif b["id"] in ("prep", "demo", "wood", "paper"): pass
        b["items"] = its
        blocks.append(b)
    used = {i["name"] for b in blocks for i in b["items"]}
    allnames = {i["name"] for p in phases.values() for i in p["items"]}
    out = {"built": __import__("datetime").date.today().isoformat(), "source": "집지니 세부공정 표준",
           "phases": [{"no": k, "label": v["label"], "count": len(v["items"])} for k, v in sorted(phases.items())],
           "blocks": blocks, "leads": leads, "counts": {"phases": 8, "items": len(allnames), "in_blocks": len(used), "leads": len(leads)}}
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("pro-phases.json:", out["counts"], "빠진 세부공정:", sorted(allnames - used))

if __name__ == "__main__":
    main()
