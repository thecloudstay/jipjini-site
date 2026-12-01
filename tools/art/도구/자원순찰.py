# -*- coding: utf-8 -*-
r"""자원 순찰 — 그래픽 카드·CPU·메모리를 재고, 놀고 있으면 기록한다(2026-12-01 순찰 담당).

  python 자원순찰.py            ← 20초 동안 4번 재서 한 줄 기록 + 놀고 있으면 놀고있음.json 갱신
  python 자원순찰.py 감시       ← 5분마다 반복(창 없이 띄울 것)
  python 자원순찰.py 자체검사   ← 판정 규칙만 시험

낸 것: D:\art_train\기록\자원순찰.jsonl (한 줄씩) · 놀고있음.json (지금 놀고 있는 자원과 연속 횟수)
놀고 있다는 기준: 그래픽 카드 사용률 20% 미만 / CPU 25% 미만. 두 번(약 10분) 이어지면 「놀고 있음」으로 올린다.
읽기 전용 — 다른 작업을 멈추거나 건드리지 않는다. 인증 키 등은 다루지 않음.
"""
import json, os, subprocess, sys, time

ART = r"D:\art_train"; REC = os.path.join(ART, "기록"); NOWIN = 0x08000000 if os.name == "nt" else 0
GPU선 = 20.0; CPU선 = 25.0; 연속 = 2


def _run(cmd, t=20):
    try: return subprocess.run(cmd, capture_output=True, text=True, errors="ignore", timeout=t, creationflags=NOWIN).stdout
    except Exception: return ""


def gpu():
    out = _run(["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"])
    r = []
    for l in out.strip().splitlines():
        p = [x.strip() for x in l.split(",")]
        if len(p) >= 5:
            try: r.append({"번호": int(p[0]), "이름": p[1], "사용률": float(p[2]), "쓴MB": float(p[3]), "전체MB": float(p[4])})
            except ValueError: pass
    return r


def cpu_mem():
    ps = "$c=(Get-CimInstance Win32_Processor|Measure-Object LoadPercentage -Average).Average;$o=Get-CimInstance Win32_OperatingSystem;\"$c $($o.TotalVisibleMemorySize) $($o.FreePhysicalMemory)\""
    p = _run(["powershell", "-NoProfile", "-Command", ps]).split()
    try: t = float(p[1]); f = float(p[2]); return float(p[0]), round((t - f) / t * 100, 1)
    except Exception: return None, None


def 판정(표본, 대기수, 돌고있음):
    """표본 = [{'gpu':[사용률...],'cpu':값}] → 놀고 있는 자원 목록. 대기수·돌고있음은 요청 대기열 상태."""
    놀 = []
    g = [sum(s["gpu"]) / max(len(s["gpu"]), 1) for s in 표본 if s["gpu"]]
    if g and sum(g) / len(g) < GPU선: 놀.append("그래픽카드")
    c = [s["cpu"] for s in 표본 if s["cpu"] is not None]
    if c and sum(c) / len(c) < CPU선: 놀.append("CPU")
    return 놀


def 한바퀴():
    표본 = []
    for _ in range(4):
        g = gpu(); c, m = cpu_mem(); 표본.append({"gpu": [x["사용률"] for x in g], "cpu": c, "mem": m, "g": g}); time.sleep(5)
    q = os.path.join(ART, "요청"); 대기 = [f for f in os.listdir(q) if f.endswith(".json") and f != "감시중.json" and f != "진행중.json"] if os.path.isdir(q) else []
    놀 = 판정(표본, len(대기), os.path.exists(os.path.join(q, "진행중.json")))
    g0 = 표본[-1]["g"]; 한줄 = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "그래픽": [{"번호": x["번호"], "이름": x["이름"], "평균": round(sum(s["g"][i]["사용률"] for s in 표본 if len(s["g"]) > i) / len(표본), 1), "메모리%": round(x["쓴MB"] / x["전체MB"] * 100, 1)} for i, x in enumerate(g0)],
                                  "CPU평균": round(sum(s["cpu"] for s in 표본 if s["cpu"] is not None) / max(1, sum(1 for s in 표본 if s["cpu"] is not None)), 1), "메모리%": 표본[-1]["mem"], "대기": len(대기), "놀고있음": 놀}
    os.makedirs(REC, exist_ok=True)
    with open(os.path.join(REC, "자원순찰.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(한줄, ensure_ascii=False) + "\n")
    p = os.path.join(REC, "놀고있음.json")
    try: 앞 = json.load(open(p, encoding="utf-8"))
    except Exception: 앞 = {}
    횟수 = {k: (앞.get("횟수", {}).get(k, 0) + 1 if k in 놀 else 0) for k in ("그래픽카드", "CPU")}
    json.dump({"갱신": 한줄["때"], "지금": 한줄, "횟수": 횟수, "보고": [k for k, v in 횟수.items() if v >= 연속]}, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 한줄


def 자체검사():
    a = 판정([{"gpu": [5.0], "cpu": 10.0}] * 3, 0, False); b = 판정([{"gpu": [90.0], "cpu": 80.0}] * 3, 0, True)
    ok = a == ["그래픽카드", "CPU"] and b == []; print("자체검사", "통과" if ok else "실패"); return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    if a and a[0] == "감시":
        while True:
            try: 한바퀴()
            except Exception as e: print("순찰 오류", e, flush=True)
            time.sleep(280)
    print(json.dumps(한바퀴(), ensure_ascii=False))
