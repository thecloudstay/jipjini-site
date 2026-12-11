#!/usr/bin/env python3
"""트렌드 연관어 거름 시험 — python3 tools/mk/test_trends.py (네트워크 없이 돈다).
2026-12-11 추천에 「따르면」「수출」「부담」이 섞인 일을 다시 막는지 본다."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import trends as T  # noqa: E402


def test_stop_and_verbish():
    toks = T.tokens("국토부에 따르면 생활비 부담이 커졌다고 밝혔다. 이번 대책에 대해 관련 업계는 열린 자세")
    for bad in ("따르면", "밝혔다", "부담", "대해", "관련", "이번", "열린"):
        assert bad not in toks, (bad, toks)


def test_same_sentence_only():
    seeds = T.FIELDS["이사"]
    pack = [{"제목": "포장재 수출 늘어 무역 흑자", "요약": "포장 업계 수출 호조. 무역 협회 발표."}] * 5   # 포장재 기사 — 씨앗어 없음
    move = [{"제목": "포장이사 견적 비교, 사다리차 비용 아끼는 법", "요약": "포장 이사 때 사다리차 요금을 확인하세요. 수출 실적은 별개."}] * 4
    words = {r["말"] for r in T.related_words("이사", seeds, pack + move)}
    assert "수출" not in words and "무역" not in words, words
    assert "사다리차" in words, words


def test_rel_score_prefers_rising():
    a = {"말": "가", "기사수": 10, "상승률": 40}
    b = {"말": "나", "기사수": 12, "상승률": None}
    c = {"말": "다", "기사수": 12, "상승률": -30}
    assert T.rel_score(a) > T.rel_score(b) == T.rel_score(c)


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_") and callable(f):
            f(); n += 1
    print(f"트렌드 시험 {n}개 통과")
