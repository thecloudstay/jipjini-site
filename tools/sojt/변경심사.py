# -*- coding: utf-8 -*-
"""S-OJT 변경 요청 심사 (2026-12-23 감사 15·25번) — 변경 요청이 자기가 들고 온 검사기·기준으로 자기를 통과시키지 못하게 한다.

사용: python3 <본 가지>/tools/sojt/변경심사.py --before 본가지폴더 --after 변경요청폴더 [--shots 폴더]
  검사기·기준이 그대로면   본 가지의 검사기와 기준으로 변경 요청의 쪽을 검사한다
  검사기·기준이 바뀌었으면 ① 기준이 느슨해졌는지 견주고(일지에 적힌 줄이 있어야 통과) ② 새 검사기로 쪽을 검사하고
                           ③ 새 깨뜨리기와 본 가지의 옛 깨뜨리기 둘 다로 새 검사기를 시험한다
일지에 새로 적혀야 하는 줄:  - 기준 변경: 날짜 · 정한 사람 · 앞 값 → 뒤 값 · 까닭
                             - 대표 승인: 날짜 · 무엇을 · 대표가 한 말
"""
import argparse, json, os, re, subprocess, sys
T = "tools/sojt/"
TOOLS = ("check.py", "기준.json", "깨뜨리기.py", "변경심사.py")
LINE = r"(?m)^\s*-\s*{}:\s*20\d\d-\d\d-\d\d\s*·\s*\S.{{9,}}$"


def read(d, f):
    p = os.path.join(d, f); return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def compare(a, b, added):
    """기준 a → b 에서 대표 승인이 필요한 것과 기록만 필요한 것을 가려, 일지에 없는 것을 돌려준다."""
    boss, note = [], []
    def digits(R): return {v for x in R["숫자"]["허용"].values() for e in x for v in [e if isinstance(e, str) else e["값"]] if re.search(r"\d", v)}
    boss += [f"새 숫자 {x}" for x in sorted(digits(b) - digits(a))]
    for k in ("사례_업체", "비용_허용_문장", "검색_표시", "로봇_막음_줄", "전화", "우리_이름"):
        if k in a and a[k] != b.get(k): boss.append(f"{k} {a[k]} → {b.get(k)}")
    for g in ("접수_폼", "계산기"):
        boss += [f"{g}.{k}" for k in a[g] if a[g][k] != b.get(g, {}).get(k)]
    gone = lambda k: [f"{k}에서 뺌: {str(x)[:40]}" for x in a.get(k, []) if x not in b.get(k, [])]
    more = lambda k: [f"{k}에 더함: {str(x)[:40]}" for x in b.get(k, []) if k in a and x not in a[k]]
    note += gone("꼭_있는_문장") + gone("금지_낱말") + gone("단원") + more("꾸밈글_허용") + more("업체_아닌_낱말") + more("영어_허용")
    for k in ("약속_표현꼴", "비용_언급꼴", "업체_이름꼴", "확인_결과글", "머리_정보", "바깥_파일", "본문_최소_글자"):
        if k in a and a[k] != b.get(k): note.append(k + " 바뀜")
    x, y = a["검사별_묻지않고_고침"], b["검사별_묻지않고_고침"]
    note += [f"검사 없앰: {k}" for k in x if k not in y] + [f"대표 확인 → 묻지 않고 고침: {k}" for k in x if x[k] is False and y.get(k)]
    p, q = a["화면"], b["화면"]
    note += [f"{k} {p[k]} → {q.get(k)}" for k in p if (isinstance(p[k], (int, float)) and q.get(k, 0) < p[k]) or (isinstance(p[k], str) and p[k] != q.get(k)) or (k.endswith("폭") and set(p[k]) - set(q.get(k, []))) or (k == "옆으로_미는_상자" and p[k] != q.get(k))]
    if a["숫자"] != b["숫자"]: note.append("숫자 옆 글·출처 표 바뀜")
    out = [] if not boss or re.search(LINE.format("대표 승인"), added) else ["대표 승인 줄이 일지에 없음 — " + " / ".join(boss[:8])]
    return out + ([] if not (note or boss) or re.search(LINE.format("기준 변경"), added) else ["기준 변경 줄이 일지에 없음 — " + " / ".join((note + boss)[:8])])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--shots", default="")
    a = ap.parse_args(); A, B = os.path.abspath(a.before), os.path.abspath(a.after)
    changed = [f for f in TOOLS if read(A, T + f) != read(B, T + f)]
    ready = os.path.exists(os.path.join(A, T + "변경심사.py"))       # 이 심사가 들어오기 전의 본 가지인지
    bad = []
    def run(what, *cmd, soft=False):
        print(f"\n== {what}", flush=True); c = subprocess.run([sys.executable, *cmd]).returncode
        if c and not soft: bad.append(f"{what}: 종료 코드 {c}")
    chk = lambda d: os.path.join(d, T + "check.py")
    shots = ["--shots", a.shots] if a.shots else []
    if not changed:
        run("본 가지의 검사기·기준으로 변경 요청의 쪽 검사", chk(A), "--root", B, "--base", os.path.join(B, "sojt/index.html"), *shots)
    else:
        print("바뀐 것:", ", ".join(changed))
        if not read(B, T + "기준.json") or not all(read(B, T + f) for f in TOOLS): bad.append("검사기 파일이 빠짐")
        else:
            old = set(read(A, T + "일지.md").splitlines()); added = "\n".join(x for x in read(B, T + "일지.md").splitlines() if x not in old)
            for x in compare(json.loads(read(A, T + "기준.json")), json.loads(read(B, T + "기준.json")), added): bad.append(x)
            if ready: run("참고: 본 가지의 검사기·기준으로 보면(기준이 바뀌었으면 달라질 수 있음)", chk(A), "--root", B, "--base", os.path.join(B, "sojt/index.html"), soft="기준.json" in changed)
            run("새 검사기로 쪽 검사", chk(B), "--root", B, *shots)
            # 글과 기준만 바뀐 요청은 시험 열두 가지만 돈다. 검사기 코드가 바뀌면 전부 돈다(전부는 일요일에도 돈다)
            quick = [] if set(changed) - {"기준.json"} else ["--only", "p1,p2,p3,p4,r1,r2,r3,r4,n1,f2,s1,w3b"]
            run("새 깨뜨리기로 새 검사기 시험" + (" (열두 가지)" if quick else ""), os.path.join(B, T + "깨뜨리기.py"), "--check", chk(B), "--root", B, *quick)
            if ready and "깨뜨리기.py" in changed: run("본 가지의 깨뜨리기로 새 검사기 시험", os.path.join(A, T + "깨뜨리기.py"), "--check", chk(B), "--root", B, "--loose")
    print("\n심사 " + ("막음" if bad else "통과")); [print("  " + x) for x in bad]
    return 1 if bad else 0


if __name__ == "__main__": sys.exit(main())
