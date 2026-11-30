# -*- coding: utf-8 -*-
"""
모달 무료 30달러 지킴이 — 유료 초과 없이 쓰기 위한 월 누적 장부 (tools/art/cloud/모달_사용기록.json)

  python3 budget.py check  <이름> <최대초>   → 시작해도 되면 0, 안 되면 2 (이유 출력)
  python3 budget.py reserve <이름> <최대초>  → 최대 요금을 먼저 「예약」으로 장부에 올림(도중에 죽어도 크게 잡힌 채 남음)
  python3 budget.py settle <이름> <실제초> [상태]  → 예약을 실제 요금으로 바꿈

규칙(대표 확정 2026-11-30):
  ① 월 누적이 25달러(여유 5달러)에 닿으면 새 실행 없음
  ② 이번 실행의 최대 요금(카드+처리기+메모리, 최대 시간 기준 + 고정 덧셈)을 더해 25달러를 넘으면 시작 안 함
  ③ 실행 중 강제 종료는 modal_train.py 의 timeout
  ④ 장부는 저장소 파일, 달이 바뀌면 0부터
요금(modal.com/pricing, 2026-11-30 확인): L4 $0.000222/초, 처리기 $0.0000131/코어·초, 메모리 $0.00000222/GiB·초
"""
import json
import sys
import time
from pathlib import Path

LEDGER = Path(__file__).resolve().parent / "모달_사용기록.json"
CAP = 25.0                       # 무료 30달러 중 여기까지만
GPU_S, CPU_S, MEM_S = 0.000222, 0.0000131, 0.00000222
CPU, MEM_GIB = 4.0, 32.0         # modal_train.py 와 같음
FIXED = 0.15                     # 실행마다 덧셈(이미지 만들기·올리고 받기·저장 등 셈 밖 몫)


def rate_per_sec():
    return GPU_S + CPU_S * CPU + MEM_S * MEM_GIB


def cost(sec):
    return round(sec * rate_per_sec() + FIXED, 4)


def load():
    month = time.strftime("%Y-%m", time.gmtime())
    d = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {}
    if d.get("month") != month:          # 달이 바뀌면 0부터(지난달은 기록만 남김)
        hist = d.get("history", [])
        if d.get("month"):
            hist.append({"month": d["month"], "total_usd": d.get("total_usd", 0)})
        d = {"month": month, "cap_usd": CAP, "total_usd": 0.0, "runs": [], "history": hist[-12:]}
    return d


def save(d):
    d["total_usd"] = round(sum(r["usd"] for r in d["runs"]), 4)
    d["left_usd"] = round(CAP - d["total_usd"], 4)
    LEDGER.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    act, name, sec = sys.argv[1], sys.argv[2], float(sys.argv[3])
    d = load()
    if act == "check":
        need, total = cost(sec), sum(r["usd"] for r in d["runs"])
        print(f"이달 누적 ${total:.2f} · 이번 최대 ${need:.2f} · 한도 ${CAP:.2f} (시간당 ${rate_per_sec()*3600:.3f})")
        if total >= CAP:
            print("멈춤: 이달 누적이 한도에 닿음"); sys.exit(2)
        if total + need > CAP:
            print(f"멈춤: 이번 실행 최대 요금이 남은 ${CAP-total:.2f} 를 넘음"); sys.exit(2)
        print("시작 가능")
    elif act == "reserve":
        d["runs"].append({"name": name, "start": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
                          "state": "예약", "sec": sec, "usd": cost(sec)})
        save(d)
    elif act == "settle":
        state = sys.argv[4] if len(sys.argv) > 4 else "끝"
        for r in reversed(d["runs"]):
            if r["name"] == name and r["state"] == "예약":
                r.update({"state": state, "sec": round(sec), "minutes": round(sec / 60, 1), "usd": cost(sec)})
                break
        save(d)
        print(f"정산 {name}: {sec/60:.1f}분 ${cost(sec):.2f} · 이달 누적 ${d['total_usd']:.2f}")


if __name__ == "__main__":
    main()
