# -*- coding: utf-8 -*-
"""분투기 블로그 글(4화~) 초안을 집 큐원에게 맡겨 쓴다 (2026-12-17 대표 「이거 서브에이전트에 맡겨도 되지 않나」)

대상: 블로그 대장(data/blog-ledger.json)에서 상태 「대기」, 종류 「분투기」인 글(ep/sNN.json 글감)만.
글은 큐원이 쓰고, 통과 기준(blog_check.py)은 그대로 따른다 — 틀리면 큐원에게 이유를 되돌려 최대 3번 고쳐 쓰게 한다.
3060 양보 규칙을 그대로 따른다: 큐원.묻기() 가 「큐원없음」(바쁨·꺼짐)을 던지면 그 자리에서 조용히 멈춘다
(억지로 기다리거나 재촉하지 않는다 — 애니 작업이 우선이라는 기존 방침 그대로).

쓰임: python3 tools/blog/ep_write_qwen.py           (대표 컴퓨터에서, 큐원이 한가할 때)
      python3 tools/blog/ep_write_qwen.py --글번호 s04   (한 화만 시험)

결과: blog-draft/<글번호>/index.html + 그림(영상 표지만), 대장 「초안」. 발행(붙여넣기)은 그대로 대표 몫.
"""
import argparse
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "blog"))
sys.path.insert(0, str(ROOT / "tools" / "local_llm"))
from blog_ledger import BlogLedgerManager  # noqa: E402
import blog_check  # noqa: E402
import blog_draft  # noqa: E402
import 큐원  # noqa: E402

체계 = """너는 집지니(인테리어 코디네이터 서비스) 네이버 블로그를 쓰는 담당이다.
반드시 지킬 것:
- 숫자는 아래 "글감"에 적힌 실제숫자만 쓴다. 이야기 속 대사에 나오는 금액은 그 대사 그대로 옮기되, 정보 문단에서는 "이야기용 예시"라고 밝히고서만 언급한다. 새 숫자를 지어내지 않는다.
- 문체: "저희는 ~합니다" 운영자 말투, 짧은 문장(최대 두 문장씩, 길면 줄바꿈). 법원 서면처럼 요지 먼저, 단정 대신 숫자를 나란히 놓고 판단은 읽는 사람에게 맡긴다.
- 금지: 이모지, 느낌표, "혁신적인·완벽한·한눈에·업계 1위·보장합니다·100%" 같은 꾸밈말·장담, 영어 낱말, 물음표로 끝나는 소제목(최대 1개까지만 허용).
- 소제목은 서술형(예: "견적서에 없던 숫자")으로, 번호 없이 쓴다(번호는 시스템이 붙인다).
- 분투기 글이므로: 이야기(화 줄거리·대사를 간추려 소개) + 그 줄거리가 보여주는 실제 문제 + 집지니로 그 문제를 어떻게 푸는지, 세 갈래를 담는다.
- 결과는 JSON 하나만 출력한다. 다른 말은 쓰지 않는다.

JSON 형식(키 이름 그대로):
{
  "요지": ["대상(이번 화 소재)", "핵심 숫자 한 줄", "빠진 범위·부가세 10% 별도", "이 글에서 볼 것"],
  "제목": "20~60자, 사실로 끝나는 제목(물음표 금지)",
  "본문": [
    {"소제목": "..."},
    {"글": "..."},
    {"소제목": "..."},
    {"글": "..."},
    {"표": [["항목", "내용"], ["...", "..."]]},
    ... (소제목 4~7개, 표 1개 이상, 전체 글자 수 1,200~3,000자가 되게 충분히)
  ],
  "근거": ["숫자 하나마다 어디서 나왔는지 — 예: 「같은 84㎡ 올수리 견적 2,080만~3,657만 원은 집지니 실견적 비교 기준」"]
}"""


def _today():
    import time
    return time.strftime("%Y-%m-%d")


def _latest_trend():
    fs = sorted(glob.glob(str(ROOT / "mk" / "trends" / "*.json")))
    return Path(fs[-1]).relative_to(ROOT).as_posix() if fs else None


def _trend_terms(rel_path, 종류_단서="인테리어"):
    """그 트렌드 파일에서 실제로 있는 검색어 하나를 고른다(지어내지 않음)."""
    d = json.loads((ROOT / rel_path).read_text(encoding="utf-8"))
    분야 = (d.get("분야") or {}).get(종류_단서) or next(iter((d.get("분야") or {}).values()), {})
    for 칸 in ("상승검색어", "연관어"):
        for x in (분야.get(칸) or []):
            말 = str(x.get("말", "")).strip()
            if 말 and len(말) >= 2:
                return [말]
    return []


def _ep_key(글번호):
    m = re.search(r"(s\d+)$", 글번호)
    return m.group(1) if m else None


def _build_post(rec, ep, 트렌드파일, 트렌드어):
    글번호 = rec["글번호"]
    글감경로 = f"tools/blog/ep/{_ep_key(글번호)}.json"
    물음 = (
        f"다음 화 글감으로 네이버 블로그 글 하나를 써라.\n\n글감(JSON, 이 안의 숫자만 쓴다):\n"
        + json.dumps(ep, ensure_ascii=False)
        + f"\n\n이 화의 트렌드 검색어(제목이나 소제목 중 하나에 반드시 그대로 넣을 것): {트렌드어[0] if 트렌드어 else '(없음 — 생략 가능)'}"
    )
    rec_ = 큐원.묻기(물음, 체계=체계, json=True, 최대=2200, 온도=0.4, 기다림=60, 시간=900, 일종류="블로그분투기", 출처=글번호)
    d = json.loads(rec_)
    영상 = ep.get("영상") or {}
    본문 = [{"영상": 영상.get("유튜브", ""), "설명": ep.get("화", {}).get("제목", "")}] + list(d.get("본문") or [])
    post = {
        "글번호": 글번호, "주제키": rec.get("주제키") or f"ep:{_ep_key(글번호)}", "종류": "분투기",
        "예정일": rec.get("예정일") or ep.get("예정일") or _today(),
        "글감": 글감경로,
        "제목": d.get("제목", ""),
        "태그": ["신혼집인테리어분투기", "셀인대행", "반셀프인테리어", "인테리어물량산출", "집지니CAD",
                 "아파트인테리어비용", "인테리어견적비교", "집지니"][:10],
        "집지니주소": "https://jipjini.com/",
        "트렌드근거": {"파일": 트렌드파일, "검색어": 트렌드어} if 트렌드파일 else {},
        "요지": d.get("요지") or [],
        "본문": 본문,
        "근거": d.get("근거") or [],
    }
    return post


def _retry_prompt(bad):
    return "방금 쓴 글이 아래 검사에서 걸렸다. 같은 형식 JSON으로 고쳐 다시 써라(걸린 것만 고치고 나머지는 유지):\n- " + "\n- ".join(bad)


def process_one(rec, led, 트렌드파일, 트렌드어, 시험=False):
    글번호 = rec["글번호"]
    키 = _ep_key(글번호)
    ep_path = ROOT / "tools" / "blog" / "ep" / f"{키}.json"
    if not ep_path.is_file():
        print(f"[건너뜀] {글번호}: 글감 파일 없음 {ep_path}")
        return False
    ep = json.loads(ep_path.read_text(encoding="utf-8"))

    post = _build_post(rec, ep, 트렌드파일, 트렌드어)
    for 시도 in range(3):
        bad = blog_check.check(post)
        if not bad:
            break
        print(f"[{글번호}] 검사 {len(bad)}건 걸림({시도 + 1}/3): {bad}")
        수정 = 큐원.묻기(_retry_prompt(bad), 체계=체계, json=True, 최대=2200, 온도=0.3,
                       기다림=60, 시간=900, 일종류="블로그분투기_재작성", 출처=글번호)
        d = json.loads(수정)
        post["제목"] = d.get("제목", post["제목"])
        post["요지"] = d.get("요지") or post["요지"]
        post["근거"] = d.get("근거") or post["근거"]
        영상블록 = post["본문"][0] if post["본문"] and "영상" in post["본문"][0] else None
        post["본문"] = ([영상블록] if 영상블록 else []) + list(d.get("본문") or [])
    else:
        print(f"[{글번호}] 3번 고쳐도 검사 통과 못 함 — 사람 손 필요. 마지막 결과: {bad}")
        (ROOT / "tools" / "blog" / f"_qwen_실패_{키}.json").write_text(
            json.dumps({"post": post, "마지막검사": bad}, ensure_ascii=False, indent=1), encoding="utf-8")
        return False

    tmp = ROOT / "tools" / "blog" / f"_post_{키}.json"
    tmp.write_text(json.dumps(post, ensure_ascii=False, indent=1), encoding="utf-8")
    if 시험:
        print(f"[{글번호}] 시험 모드 — {tmp} 에 저장만 하고 올리지 않음")
        return True
    rc = blog_draft.build(str(tmp))
    if rc == 0:
        _git_push(글번호)
    return rc == 0


def _git_push(글번호):
    """초안 쪽 + 대장만 main 에 올린다(RUNBOOK 4단계). 올라가야 콘솔 텔레그램(blog_watch.gs)이
    8~21시 사이 대표에게 「할 일 · 블로그 초안」으로 알린다 — 실제 네이버 발행은 그 뒤 대표가 직접 한다."""
    try:
        subprocess.run(["git", "-C", str(ROOT), "add", f"blog-draft/{글번호}", "data/blog-ledger.json"], check=True)
        diff = subprocess.run(["git", "-C", str(ROOT), "diff", "--cached", "--quiet"])
        if diff.returncode == 0:
            return  # 바뀐 게 없음
        subprocess.run(["git", "-C", str(ROOT), "-c", "user.name=집 큐원", "-c", "user.email=qwen@local",
                         "commit", "-m", f"블로그 초안(큐원): {글번호}"], check=True)
        subprocess.run(["git", "-C", str(ROOT), "push", "origin", "HEAD:main"], check=True)
        print(f"[{글번호}] main 에 올림 — 콘솔이 텔레그램으로 검수 요청 보낼 것")
    except subprocess.CalledProcessError as e:
        print(f"[{글번호}] 깃허브 올리기 실패({e}) — 로컬엔 초안 있음, 다음에 사람이 올려야 함")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--글번호")  # 접미사(s04)나 전체 글번호. 비우면 대기 전부
    ap.add_argument("--시험", action="store_true")
    a = ap.parse_args()

    led = BlogLedgerManager()
    대기 = [r for r in led.records if r.get("상태") == "대기" and r.get("종류") == "분투기"]
    대기.sort(key=lambda r: r.get("만든날") or "")
    if a.글번호:
        대기 = [r for r in 대기 if a.글번호 in r["글번호"]]
    if not 대기:
        print("쓸 것 없음 — 분투기 「대기」 글 없음")
        return 0

    트렌드파일 = _latest_trend()
    트렌드어 = _trend_terms(트렌드파일) if 트렌드파일 else []

    done, skipped = 0, 0
    for rec in 대기:
        try:
            ok = process_one(rec, led, 트렌드파일, 트렌드어, 시험=a.시험)
            done += 1 if ok else 0
        except 큐원.큐원없음 as e:
            print(f"집 큐원 없음 — 여기서 멈춤({e}). 나머지는 다음에 다시 시도한다.")
            skipped = len(대기) - done
            break
    print(f"끝 — 쓴 글 {done}편, 못 쓴 글(큐원 없어서) {skipped}편")
    return 0


if __name__ == "__main__":
    sys.exit(main())
