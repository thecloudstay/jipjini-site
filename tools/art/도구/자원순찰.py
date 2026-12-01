# -*- coding: utf-8 -*-
r"""자원 순찰 — 그래픽 카드·CPU·메모리를 재고, 놀고 있으면 기록한다(2026-12-01 순찰 담당).

  python 자원순찰.py            ← 20초 동안 4번 재서 한 줄 기록 + 놀고 있으면 놀고있음.json 갱신
  python 자원순찰.py 감시       ← 5분마다 반복(창 없이 띄울 것)
  python 자원순찰.py 자체검사   ← 판정 규칙만 시험

낸 것: D:\art_train\기록\자원순찰.jsonl (한 줄씩) · 놀고있음.json (지금 놀고 있는 자원과 연속 횟수)
놀고 있다는 기준: 그래픽 카드 사용률 20% 미만 / CPU 25% 미만. 두 번(약 10분) 이어지면 「놀고 있음」으로 올린다.
남는 자리(2026-12-01 대표 지시): 일하는 중이어도 그래픽 메모리·CPU·메모리가 남으면 「더 얹을 수 있음」으로 올린다(예: 12기가 중 6기가만 씀 → 6기가 남음).
줄 막힘: 대기 요청이 있는데 도는 일이 없거나 감시 기록에 같은 오류가 이어지면 「줄 막힘」으로 올린다.
상비 줄 먹이기(2026-12-01): 감시로 돌 때 한 바퀴마다 standby_feed.py 를 한 번 부른다 — 본 줄이 비면 상비 일감 하나를 본 줄로 옮김(규칙은 그쪽 것 그대로, 본 작업이 먼저).
  까닭: 상비 줄에 36건이 있었는데 5분마다 부르는 쪽이 없어 13:03 뒤로 한 건도 안 옮겨졌고, 그동안 그래픽 카드가 놀았다.
다른 작업을 멈추거나 지우지 않는다. 인증 키 등은 다루지 않음.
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
    global 남은램
    try: t = float(p[1]); f = float(p[2]); 남은램 = round(f / 1048576, 1); return float(p[0]), round((t - f) / t * 100, 1)
    except Exception: return None, None


남은램 = None


def 남는자리(그래픽, cpu, 램):
    """그래픽 = [{'이름','평균','쓴MB','전체MB'}] → 더 얹을 수 있는 자리 목록(사람이 읽는 말)."""
    r = []
    for g in 그래픽:
        남 = (g["전체MB"] - g["쓴MB"]) / 1024
        if g["전체MB"] >= 8000 and 남 >= 4 and g["평균"] < 60: r.append(f"{g['이름'][-8:]} 메모리 {남:.1f}기가 남음 · 사용률 {g['평균']:.0f}% → 가벼운 그리기·확대·검수 하나 더")
        elif g["전체MB"] < 8000 and 남 >= 2 and g["평균"] < 30: r.append(f"{g['이름'][-8:]} 메모리 {남:.1f}기가 남음 → 확대·눈입 합성·판정 같은 가벼운 일")
    if cpu is not None and cpu < 50: r.append(f"CPU {cpu:.0f}% → 블렌더(세트·뼈) 하나 더")
    if 램 is not None and 램 >= 12: r.append(f"메모리 {램:.0f}기가 남음 → 영상 조립·블렌더 동시 가능")
    return r


def 줄막힘(대기수, 돌고있음, 기록줄):
    까닭 = []
    if 대기수 and not 돌고있음: 까닭.append(f"대기 {대기수}건인데 도는 일 없음")
    def _새(x):
        try: return time.time() - time.mktime(time.strptime(x[:19], "%Y-%m-%d %H:%M:%S")) < 240
        except Exception: return False
    오 = [x for x in 기록줄 if ("오류" in x or "Error" in x) and _새(x)]
    if len(오) >= 3: 까닭.append("감시 기록에 오류 반복: " + 오[-1][-60:])
    return 까닭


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
    돌 = os.path.exists(os.path.join(q, "진행중.json"))
    try: 기록줄 = open(os.path.join(q, "기록", "감시_기록.txt"), encoding="utf-8", errors="ignore").read().splitlines()[-4:]
    except Exception: 기록줄 = []
    한줄["남는자리"] = 남는자리([dict(x, 평균=한줄["그래픽"][i]["평균"]) for i, x in enumerate(g0)], 한줄["CPU평균"], 남은램)
    한줄["줄막힘"] = 줄막힘(len(대기), 돌, 기록줄)
    os.makedirs(REC, exist_ok=True)
    with open(os.path.join(REC, "자원순찰.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(한줄, ensure_ascii=False) + "\n")
    p = os.path.join(REC, "놀고있음.json")
    try: 앞 = json.load(open(p, encoding="utf-8"))
    except Exception: 앞 = {}
    횟수 = {k: (앞.get("횟수", {}).get(k, 0) + 1 if k in 놀 else 0) for k in ("그래픽카드", "CPU")}
    횟수["줄막힘"] = 앞.get("횟수", {}).get("줄막힘", 0) + 1 if 한줄["줄막힘"] else 0
    json.dump({"갱신": 한줄["때"], "지금": 한줄, "횟수": 횟수, "보고": [k for k, v in 횟수.items() if v >= 연속]}, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try: 감독요약(한줄, 횟수)
    except Exception as e: print("감독요약 오류", e, flush=True)
    return 한줄


def 감독요약(한줄, 횟수):
    """감독(사람 대신 일을 판단하는 쪽)이 읽을 한 장짜리 요약. 이상이 없으면 「이상 없음」 한 줄 — 감독은 이 파일 하나만 읽고 끝낸다(토큰 절약).
    순찰·배달부·상비 공급이 알아서 하는 일은 「자동처리」로만 적고, 판단이 필요한 것만 「판단필요」에 올린다."""
    일 = []
    if 횟수.get("줄막힘", 0) >= 2: 일.append("줄 막힘 이어짐: " + "; ".join(한줄.get("줄막힘") or [])[:80])
    sb = os.path.join(ART, "상비요청"); 상비 = len([f for f in os.listdir(sb) if f.endswith(".json") and f != "상태.json"]) if os.path.isdir(sb) else 0
    if 횟수.get("그래픽카드", 0) >= 3 and 상비 < 5: 일.append(f"그래픽 카드 놀고 상비 일감 {상비}개뿐 — 일감을 채워야 함")
    if 상비 < 20: 일.append(f"상비 줄 {상비}개(20개 아래) — 2화 준비 일감 보충")
    try:
        b = json.load(open(os.path.join(REC, "배포어긋남.json"), encoding="utf-8"))
        if b.get("충돌"): 일.append("배달 충돌(이 컴퓨터가 먼저 고쳐짐): " + ", ".join(os.path.basename(x) for x in b["충돌"][:3]))
        if b.get("실패"): 일.append("배달 실패: " + "; ".join(b["실패"][:2])[:80])
    except Exception: pass
    try:
        w = os.path.join(ART, "요청", "감시중.json")
        if time.time() - os.path.getmtime(w) > 300: 일.append("감시(줄 처리기) 멈춘 듯 — 5분 넘게 갱신 없음")
    except Exception: 일.append("감시중.json 없음")
    try:
        import shutil
        여 = shutil.disk_usage(ART[:3]).free / 2**30
        if 여 < 20: 일.append(f"디스크 여유 {여:.0f}GB")
    except Exception: pass
    out = {"갱신": 한줄["때"], "한줄": ("이상 없음" if not 일 else f"판단 필요 {len(일)}건"), "판단필요": 일,
           "자동처리": {"상비 줄": 상비, "대기": 한줄.get("대기"), "그래픽": [x["평균"] for x in 한줄.get("그래픽", [])], "CPU": 한줄.get("CPU평균")}}
    json.dump(out, open(os.path.join(REC, "감독요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def 자체검사():
    a = 판정([{"gpu": [5.0], "cpu": 10.0}] * 3, 0, False); b = 판정([{"gpu": [90.0], "cpu": 80.0}] * 3, 0, True)
    c = 남는자리([{"이름": "RTX 3060", "평균": 40.0, "쓴MB": 6000.0, "전체MB": 12288.0}], 70.0, 13.0); d = 줄막힘(1, False, [])
    ok = a == ["그래픽카드", "CPU"] and b == [] and len(c) == 2 and "6.1기가" in c[0] and len(d) == 1 and 줄막힘(0, False, []) == []; print("자체검사", "통과" if ok else "실패"); return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    if a and a[0] == "감시":
        pf = os.path.join(REC, "자원순찰_살아있음.txt")
        새로 = len(a) > 1 and a[1] == "새로"
        if os.path.exists(pf) and time.time() - os.path.getmtime(pf) < 400:
            if not 새로: sys.exit(0)   # 이미 하나 돌고 있음
            try: _run(["taskkill", "/F", "/PID", str(int(open(pf).read().strip()))])   # 옛 순찰(이 프로그램이 적어 둔 번호)만 끝냄
            except Exception: pass
        feed = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "standby_feed.py")
        while True:
            open(pf, "w").write(str(os.getpid()))
            if os.path.exists(feed): _run([sys.executable, feed], 60)
            hd = os.path.dirname(os.path.abspath(__file__))
            bd = os.path.join(hd, "배달부.py"); dz = os.path.join(hd, "배포대조.py")
            if os.path.exists(bd): _run([sys.executable, bd], 170)   # 배달부: 저장소 최신본을 알아서 옮김(감독 손 안 탐)
            elif os.path.exists(dz) and os.path.exists(os.path.join(REC, "배포목록.json")): _run([sys.executable, dz], 60)
            try: 한바퀴()
            except Exception as e: print("순찰 오류", e, flush=True)
            for _ in range(9):   # 5분 표본 사이에도 30초마다 줄을 본다 — 줄이 비면 상비 일감을 바로 올림(그래픽 카드가 몇 분씩 노는 틈 제거)
                time.sleep(30)
                try:
                    sd = os.path.join(hd, "곁줄.py")   # 블렌더 계산이 도는 동안 노는 3060 에 상비 그리기를 곁들임
                    if os.path.exists(sd): _run([sys.executable, sd], 40)
                except Exception: pass
                try:
                    q = os.path.join(ART, "요청")
                    if os.path.exists(feed) and not os.path.exists(os.path.join(q, "진행중.json")) and not [f for f in os.listdir(q) if f.endswith(".json") and f != "감시중.json"]:
                        _run([sys.executable, feed], 60)
                except Exception: pass
    print(json.dumps(한바퀴(), ensure_ascii=False))
