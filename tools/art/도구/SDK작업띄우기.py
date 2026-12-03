# -*- coding: utf-8 -*-
r"""SDK 작업 하나를 창 없이 띄움 (2026-12-03 대표 「지시만 할게」 — 큰 일은 Agent SDK 로).

쓰기: python SDK작업띄우기.py <작업폴더이름> [모델]
  → D:\art_train\기록\SDK작업\<이름>\지시.md 를 읽고 수행하라는 지시로 에이전트를 돌림
  → 같은 폴더에 상태.json(시작·끝·비용·종료값) · 답.txt(에이전트 마지막 말)
12-03 16:07 대표: 보고서 쓰지 않음(자료 파일만).
12-03 18:34 대표: 「항상 조사부터 먼저, 특히 오류 발생 시」 → 웹 조사 도구를 열고 지시문에 조사 먼저 규칙을 넣음.
"""
import os, sys, json, time

# 디스크 양보 (2026-12-03 21:17 감독): 일꾼과 그 아래 프로그램은 디스크·처리 순위를 낮춰 그림 줄이 하드디스크를 먼저 쓰게 한다.
try:
    import ctypes as _ct
    _ct.windll.kernel32.SetPriorityClass(_ct.windll.kernel32.GetCurrentProcess(), 0x00100000)
    _ct.windll.kernel32.SetPriorityClass(_ct.windll.kernel32.GetCurrentProcess(), 0x4000)
except Exception:
    pass
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 에이전트호출 as AG

ART = r"D:\art_train"

RULE_FEW = "시험 그림은 한 묶음에 5장 이내(대표 12-03 19:37). 앞 묶음 판정을 보고 다음 묶음을 정한다. "
RULE_FIXED = (" [확정값] 일을 시작하기 전에 D:\\art_train\\설정\\확정값.json 을 읽고 그 값으로 주문을 만든다. 주문을 만든 뒤에도 그리기 직전에 다시 읽는다. "
              "확정된 값을 다시 시험하지 않는다. 일부러 다른 값을 시험해야 하면 주문 항목에 \"시험값고정\": true 를 적고 까닭을 비고에 쓴다.")
RULE_LOCK = "줄 잠금(요청\\기록\\잠금.lock)·진행 표시는 줄 처리 전용이다. 시험을 위해 줄을 멈추고 싶으면 잠금을 쥐지 말고 요청을 보류\\ 로 잠시 옮겨라. 네가 띄운 하위 프로그램은 일을 마치거나 멈출 때 모두 끝내라."
RULE_RESEARCH = ("조사 먼저(대표 12-03 18:34): 새 방법을 쓰거나 오류·실패가 나면 고치기 전에 먼저 조사한다 — "
                 "① 우리 기록(기록\\이슈대장.md · 기록\\SDK작업\\*\\ · 노하우\\)에서 같은 일이 있었는지, "
                 "② 웹(깃허브 이슈·공식 문서·허깅페이스 모델 카드)에서 같은 증상·해법이 있는지 찾고, "
                 "찾은 근거(주소·요지)를 자료 파일에 적은 뒤 원인 자리에서 고친다. 추측으로 여러 번 다시 돌리지 않는다. ")


def role_rules(text):
    """2026-12-03 재사용구조설계: 지시.md 에 각본·콘티·자세·소품·본 제작 말이 있으면 그 담당의 한 줄 규칙(규격서\\일꾼규칙_재사용.json)을 붙임."""
    try:
        R = json.load(open(os.path.join(ART, "규격서", "일꾼규칙_재사용.json"), encoding="utf-8"))
        return "".join(" " + r["규칙"] for r in R["담당"] if any(w in text for w in r["찾는말"]))
    except Exception:
        return ""


def main(name, model="opus"):
    # 2026-12-03 추가개선진단(다): 일꾼과 그 아래(에이전트·변환·블렌더·검수)는 「보통보다 낮음」 — 그림 서버(보통보다 높음)가 처리 장치를 먼저 씀.
    #   윈도는 부모가 BELOW_NORMAL 이면 자식이 그 등급을 물려받는다(CreateProcess dwCreationFlags 설명). 되돌리기: .우선순위전_1203 사본.
    if os.name == "nt":
        try: import ctypes; ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
        except Exception: pass
    d = os.path.join(ART, "기록", "SDK작업", name); st = os.path.join(d, "상태.json")
    def dump(x): json.dump(x, open(st, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = {"작업": name, "모델": model, "시작": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid(), "상태": "도는 중"}; dump(s)
    prompt = (f"{d}\\지시.md 를 읽고 그대로 끝까지 수행하라. 사람에게 묻지 않는다. 모든 글은 한국어로. "
              + RULE_RESEARCH + RULE_FEW + RULE_LOCK + RULE_FIXED + " " +
              f"결과는 판정·목록 같은 자료 파일로만 {d}\\ 에 남긴다. 보고서(보고.md·중간기록 글)는 쓰지 않는다 — "
              f"대표 지시(12-03 16:07): 보고는 대화창에서 바로 한다. 마지막 말은 다섯 줄 안의 숫자 요약.")
    try: prompt += role_rules(open(os.path.join(d, "지시.md"), encoding="utf-8").read())
    except Exception: pass
    txt, cost, rc = AG.run(prompt, model=model, cwd=ART, add_dirs=[ART], timeout=4 * 3600,
                           allowed=["Read", "Write", "Edit", "Glob", "Grep", "Bash", "WebSearch", "WebFetch"],
                           disallowed=["Bash(rm *)", "Bash(del *)", "Bash(rmdir *)", "Bash(Remove-Item *)", "Bash(git *)", "Bash(winget *)",
                                       "Bash(npm *)", "Bash(pip *)"])
    open(os.path.join(d, "답.txt"), "w", encoding="utf-8").write(txt)
    s.update(상태="끝" if rc == 0 else "실패", 끝=time.strftime("%Y-%m-%d %H:%M:%S"), 비용달러=round(cost, 4), 종료값=rc); dump(s)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "opus")
