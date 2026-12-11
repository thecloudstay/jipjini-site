#!/usr/bin/env python3
"""환기 글(시사 갈고리) 시험 — python3 tools/mk/test_hwangi.py (네트워크 없이 돈다).
금지 목록·인물 거름·수집 7일·첫 줄 화두·집 이야기 다리·반복 제한·한 주 2편·블로그 한 번씩 규칙을 본다."""
import json, pathlib, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import hwangi as H  # noqa: E402
import trends as T  # noqa: E402

TMP = pathlib.Path(tempfile.mkdtemp())
HOT = TMP / "hot.json"
HOT.write_text(json.dumps({"수집일": "2026-12-11", "목록": [
    {"말": "수능 부정행위", "분류": "시험", "수집일": "2026-12-11", "뉴스": [{"제목": "수능 부정행위 적발 건수 늘어"}], "금지": False},
    {"말": "크리스마스", "분류": "명절·행사", "수집일": "2026-12-11", "뉴스": [], "금지": False},
    {"말": "안세영 경기", "분류": "스포츠", "수집일": "2026-12-11", "뉴스": [], "금지": True, "금지이유": ["실존 인물 이름으로 보임"]},
]}, ensure_ascii=False), encoding="utf-8")


def post(**kw):
    p = {"id": "t1", "예약시각": "2026-12-15 19:30", "유형": "환기", "제목": "수능 부정행위 뉴스에 가슴 철렁했냐",
         "화두": {"검색어": "수능 부정행위", "파일": str(HOT), "다리": "시험 감독 → 공사 감독"},
         "스레드": "수능 부정행위 뉴스에 가슴 철렁했냐\n시험장엔 감독이 있는데 우리 집 공사엔 감독이 없음. 견적서 한 장 믿고 도장 찍으면 그게 눈탱이임\n너네 공사 때 현장 누가 봤음?",
         "본문": "시험장엔 감독관, 우리 집 공사엔?\n견적서 항목부터 같이 보자.\n#수능 #인테리어 #인테리어견적",
         "카드": [{"k": "hook", "t": "수능 부정행위 뉴스 보고 철렁"}, {"k": "num", "t": "공사 감독"}, {"k": "cta", "t": "집지니"}]}
    p.update(kw); return p


def test_ban_list():
    for w in ("수험생 사망", "아파트 화재", "탄핵 표결", "대법원장 가결", "연예인 열애", "보이스피싱 피해자", "극단적 선택"):
        ok, why = H.judge(w)
        assert not ok, (w, why)
    ok, why = H.judge("수능 부정행위", "수능 부정행위 적발 건수 늘어")
    assert ok, why
    ok, why = H.judge("수능", "수능 마친 수험생 숨져")   # 검색어는 멀쩡해도 붙은 뉴스가 비극
    assert not ok


def test_person_filter():
    assert H.person_like("안세영 경기", H.category("안세영 경기"))
    assert H.person_like("카를로스 테베스", "스포츠")
    assert not H.person_like("한국시리즈", "스포츠")          # 행사명은 가능
    assert not H.person_like("오징어 게임 시즌3", "드라마·방송")  # 작품명은 가능
    assert not H.person_like("크리스마스", H.category("크리스마스"))
    # 2026-12-11 첫 실제 수집에서 빠져나간 것들
    for w in ("마이클 조던", "김수현, 지뢰 부상장병에 3억 기부", "장동혁 대표의 규탄 발언", "안세영, 월드투어 충격패"):
        assert not H.judge(w)[0], w
    assert not H.judge("권한대행 심정", "천대엽 대법원장 권한대행 참담한 심정")[0]   # 붙은 뉴스가 정치·사법
    for w in ("nba", "김장철 배추값", "수능 등급컷", "한국시리즈", "공무원", "합격"):
        assert H.judge(w)[0], (w, H.judge(w))
    assert not H.judge("코스피 5% 급락 마감")[0]   # 남의 손해를 갈고리로 쓰지 않음


def test_category():
    assert H.category("수능 등급컷") == "시험"
    assert H.category("첫눈") == "날씨"
    assert H.category("크리스마스 이브") == "명절·행사"


def test_good_post_passes():
    assert H.rules("t1", post()) == [], H.rules("t1", post())


def test_stale_term():
    b = H.rules("t1", post(예약시각="2026-12-19 19:30"))   # 8일 뒤
    assert any("7일" in x for x in b), b


def test_not_collected_and_banned():
    b = H.rules("t1", post(화두={"검색어": "월드컵 조추첨", "파일": str(HOT), "다리": "x"}))
    assert any("수집 목록에 없음" in x for x in b), b
    b = H.rules("t1", post(제목="안세영 경기 봤냐", 화두={"검색어": "안세영 경기", "파일": str(HOT), "다리": "x"}))
    assert any("금지" in x for x in b), b


def test_needs_first_line_bridge_and_no_stuffing():
    p = post(제목="견적서 이거 봐", 스레드="견적서 이거 봐\n아무 말\n수능 부정행위 수능 부정행위 수능 부정행위?", 카드=[{"k": "hook", "t": "철렁"}, {"k": "cta", "t": "끝"}])
    b = H.rules("t1", p)
    assert any("첫 줄" in x for x in b), b
    assert any("3번" in x for x in b), b
    p = post(스레드="수능 부정행위 뉴스에 가슴 철렁했냐\n나도 철렁했음. 다들 고생했다?", 본문="#수능", 카드=[{"k": "hook", "t": "수능 부정행위"}, {"k": "cta", "t": "끝"}], 화두={"검색어": "수능 부정행위", "파일": str(HOT), "다리": ""})
    b = H.rules("t1", p)
    assert any("다리" in x for x in b) and any("집 이야기" in x for x in b), b


def test_week_limit():
    assert H.week_rules([post(), post(), post()])
    assert not H.week_rules([post(), post(), {"유형": "일반"}])


def test_blog_once():
    bp = {"유형": "환기", "제목": "수능 부정행위 뉴스 뒤에 보는 84㎡ 견적서 항목 7개", "화두": {"검색어": "수능 부정행위", "파일": str(HOT)},
          "본문": [{"글": "수능 부정행위 뉴스로 시험 감독 이야기가 많다. 공사에도 감독이 있어야 한다."}, {"소제목": "견적서 항목"}, {"글": "견적서는 항목별로 본다."}]}
    assert H.blog_rules(bp) == [], H.blog_rules(bp)
    bp["본문"][2]["글"] += " 수능 부정행위 얘기 또."
    assert any("첫 문단 뒤" in x for x in H.blog_rules(bp))


def test_collect_hot_offline():
    T.google_trending = lambda: [{"말": "수능 등급컷", "뉴스": [{"제목": "수능 등급컷 발표", "출처": "가"}]}, {"말": "카를로스 테베스", "뉴스": [{"제목": "테베스 은퇴경기", "출처": "나"}]}]
    T.hot_signal = lambda: ["대법원장 가결", "크리스마스"]
    T.hot_nate = lambda: (_ for _ in ()).throw(RuntimeError("막힘"))
    T.hot_zum = lambda: []
    T.hot_naver_news = lambda: ["크리스마스 앞두고 케이크 예약 몰려"]
    h = T.collect_hot()
    assert "수능 등급컷" in h["쓸수있음"] and "크리스마스" in h["쓸수있음"], h["쓸수있음"]
    gone = {x["말"] for x in h["걸러짐"]}
    assert {"카를로스 테베스", "대법원장 가결"} <= gone, gone
    assert h["출처상태"]["네이트 실시간 이슈"].startswith("실패") and all(r["수집일"] == h["수집일"] for r in h["목록"])


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_") and callable(f):
            f(); n += 1
    print(f"환기 시험 {n}개 통과")
