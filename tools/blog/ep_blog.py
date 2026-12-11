# -*- coding: utf-8 -*-
"""분투기 화마다 네이버 블로그 글 1편 — 같은 화 쇼츠(유튜브)·릴스와 같은 날 (2026-12-11 대표 「그와 비슷한 논리를 블로그에도」)

mk/reels/예약.json(릴스 날짜) 에 있는 화마다 글감 파일 tools/blog/ep/sNN.json 을 만들고, 블로그 대장에 「대기」(예정일 = 그 화 릴스 날)로 올린다.
글감 = 그 화 줄거리·용어·대사(이야기용 예시) + 그 화 주제에 맞는 실제 숫자(mk/facts.json) + 이번 주 트렌드 추천(mk/trends 최신) + 영상(유튜브 번호·표지).
글은 작성 담당이 글감만 보고 blog-draft/<글번호>/post.json 으로 쓰고 → python3 tools/blog/blog_draft.py <post.json>
(검사 tools/blog/blog_check.py 통과해야 초안 쪽이 생기고, 대장이 「초안」이 되면 콘솔이 대표에게 알린다. 네이버는 글쓰기 연동이 없어 발행은 붙여넣기).
같은 화는 한 번만(대장 주제키 ep:sNN)."""
import json, sys, glob, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blog_ledger import BlogLedgerManager  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "tools" / "blog" / "ep"
# 화 내용 낱말 → 이어 붙일 실제 소재(facts.json id). 위에서부터 맞는 것 모두, 없으면 기본.
MAP = [
    (r"견적|합계|업체|상담|할인|계약|다섯|답", ["quote_gap", "cost84", "cost59"]),
    (r"평당|총액|엄마|백만", ["cost84", "cost59", "sash"]),
    (r"물량|수량|줄자|욕실|제곱미터|도면", ["plans", "quote_gap"]),
    (r"추가금|철거|괴담", ["quote_gap", "sash"]),
    (r"셀인|코디|발품", ["coordi", "cost84"]),
    (r"누수|천장|배관", ["leak_cost", "leak_pipe"]),
]


def main():
    led = json.loads((ROOT / "mk" / "reels" / "예약.json").read_text(encoding="utf-8")) if (ROOT / "mk" / "reels" / "예약.json").exists() else {"화": {}}
    eps = {e["n"]: e for e in json.loads((ROOT / "mk" / "story" / "episodes.json").read_text(encoding="utf-8"))}
    facts = {f["id"]: f for f in json.loads((ROOT / "mk" / "facts.json").read_text(encoding="utf-8"))["소재"]}
    tf = sorted(glob.glob(str(ROOT / "mk" / "trends" / "*-W*.json")))
    trend = json.loads(Path(tf[-1]).read_text(encoding="utf-8")) if tf else {}
    m = BlogLedgerManager()
    have = {r.get("주제키") for r in m.records}
    OUT.mkdir(parents=True, exist_ok=True)
    made = []
    for sid, v in sorted(led["화"].items(), key=lambda kv: kv[1]["예약시각"]):
        e = eps.get(v["n"])
        if not e: continue
        day = v["예약시각"][:10]
        pid = f"{day}-ep-{sid}"
        blob = e["title"] + e.get("summary", "") + " ".join(t[0] for t in e.get("terms", []))
        ids = []
        for pat, fs in MAP:
            if re.search(pat, blob): ids += [f for f in fs if f not in ids]
        ids = (ids or ["quote_gap", "cost84"])[:4]
        g = {
            "글번호": pid, "주제키": f"ep:{sid}", "종류": "분투기", "예정일": day,
            "쓰는법": "mk/채널기준.md 6절 + tools/blog/STYLE.md. 영상 칸 {\"영상\": {\"유튜브\": 번호, \"표지\": 주소}} 하나, 이 파일의 실제숫자로 정보 글을 쓰고, 이야기 속 금액은 「이야기용 예시」로만. post.json 에 \"글감\": \"tools/blog/ep/" + sid + ".json\", \"예정일\", \"트렌드근거\" 를 넣는다.",
            "화": {"n": e["n"], "제목": e["title"], "줄거리": e.get("summary", ""), "용어": e.get("terms", []), "대사_이야기용예시": e.get("lines", []), "안내": e.get("cta", [])},
            "영상": {"유튜브": e["youtube"], "표지": f"https://jipjini.com/mk/reels/{sid}.jpg", "릴스": f"https://jipjini.com/mk/reels/{sid}.mp4"},
            "실제숫자": [{"id": i, "한줄": facts[i]["한줄"], "숫자": facts[i].get("숫자"), "출처": facts[i].get("출처", "")} for i in ids if i in facts],
            "집지니주소": "https://jipjini.com" + (e.get("cta") or ["", "", "/"])[2],
            "트렌드": {"파일": str(Path(tf[-1]).relative_to(ROOT)) if tf else "", "추천": [p["말"] for p in trend.get("추천", [])[:12]],
                     "분야": {k: {"상승": [r["말"] for r in f.get("상승검색어", [])[:5]], "연관어": [r["말"] for r in f.get("연관어", [])[:5]]}
                             for k, f in trend.get("분야", {}).items() if k in ("인테리어", "아파트", "이사", "부동산")}},
        }
        (OUT / f"{sid}.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
        if f"ep:{sid}" not in have:
            m.add(**{"글번호": pid, "종류": "분투기", "주제키": f"ep:{sid}", "제목": e["title"], "상태": "대기", "예정일": day,
                     "집지니주소": f"https://jipjini.com/story/{e['n']}/"})
            made.append(f"{day} {e['n']}화")
    print(f"블로그 글감 {len(led['화'])}화 · 대장에 새로 {len(made)}편" + (": " + ", ".join(made) if made else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
