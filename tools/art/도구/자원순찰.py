# -*- coding: utf-8 -*-
r"""자원 순찰 — 그래픽 카드·CPU·메모리를 재고, 놀고 있으면 기록한다(2026-12-01 순찰 담당).

  python 자원순찰.py            ← 20초 동안 4번 재서 한 줄 기록 + 놀고 있으면 놀고있음.json 갱신
  python 자원순찰.py 감시       ← 5분마다 반복(창 없이 띄울 것)
  python 자원순찰.py 자체검사   ← 판정 규칙만 시험

낸 것: D:\art_train\기록\자원순찰.jsonl (한 줄씩) · 놀고있음.json (지금 놀고 있는 자원과 연속 횟수)
놀고 있다는 기준(2026-12-01 고침): 두 카드 평균으로 판정하지 않는다. 판정은 3060(주 카드, 그래픽 메모리가 가장 큰 카드) 단독.
  3060: 4번 잰 평균 사용률 50% 미만 → 「덜 쓰는 중」, 15% 미만 → 「놀고 있음」. 원인을 함께 가른다 —
        ① 메모리만 찬 상태(그래픽 메모리 80% 이상인데 연산이 빔: 모델은 올라가 있고 일감이 없음)
        ② 처리장치 병목 의심(CPU 80% 이상이고 본 줄이 그리기 중 — 그래픽 카드가 CPU를 기다림)
        ③ CPU 일이 본 줄을 차지(CPU 80% 이상이고 본 줄이 「실행」(블렌더 등) — 그래픽 일감이 안 들어옴)
        ④ 띄엄띄엄 돎(최대는 80% 이상인데 평균이 낮음 — 일과 일 사이 빈틈) ⑤ 일감 없음(위 어디에도 안 맞음)
  1050(보조 카드): 판정·평균에 섞지 않는다. 사용률 25% 미만이면 「보조 카드 한가함」 참고 항목으로 기록만 한다.
  CPU: 25% 미만 → 놀고 있음(예전 그대로).
  표본 한 번이면 바로 기록(놀고있음.json 「지금」·남는자리에 원인과 함께), 두 번(약 10분) 이어지면 「보고」·감독요약 판단필요로 올린다.
남는 자리(2026-12-01 대표 지시): 일하는 중이어도 그래픽 메모리·CPU·메모리가 남으면 「더 얹을 수 있음」으로 올린다(예: 12기가 중 6기가만 씀 → 6기가 남음).
줄 막힘: 지금 돌 수 있는 대기 요청이 있는데 세 줄(그림·계산·가벼운) 어디에도 도는 일이 없거나 감시 기록에 같은 오류가 이어지면 「줄 막힘」으로 올린다.
  (2026-12-02 정15: 「준비됨」을 기다리는 공정표 요청·「뒤에」로 기다리는 요청은 대기로 안 셈, 계산·가벼운 줄도 도는 일로 셈 — 헛알림 막기)
살아있음(2026-12-02 효2): 감시로 돌 때 30초마다 기록\자원순찰_살아있음.txt(번호)를 고친다 → 요청 처리기의 10분 대기 처리가 15분 넘게 안 바뀌면 다시 세움.
빠른 공급(효3): 30초마다 상비 공급을 부르는 조건 = 상비 공급의 「본 줄 바쁨」(main_busy)과 같음 — 준비 안 된 공정표 요청만 있으면 빈틈으로 봄.
상비 줄 먹이기(2026-12-01): 감시로 돌 때 한 바퀴마다 standby_feed.py 를 한 번 부른다 — 본 줄이 비면 상비 일감 하나를 본 줄로 옮김(규칙은 그쪽 것 그대로, 본 작업이 먼저).
  까닭: 상비 줄에 36건이 있었는데 5분마다 부르는 쪽이 없어 13:03 뒤로 한 건도 안 옮겨졌고, 그동안 그래픽 카드가 놀았다.
본편 공급(2026-12-02): 상비 공급을 부르는 두 자리(한 바퀴마다 · 30초마다) 바로 앞에서 도구\본편공급.py 를 먼저 부른다 — 1화 공정의 다음 일감
  (그리기 → 검사 → 재작업 → 조정 → 조각 조립 → 최종 조립)이 있으면 그것이 먼저 줄에 들어가고, 없을 때만 상비 공급이 빈 줄을 메움.
  30초 자리는 본 줄이 보조(상비_)로 바빠도 부른다(본편이 보조를 선점). 까닭: 대표 「예정표 없이 그때그때 한다」 — 다음 본편 일감을 감독이 손으로 넣던 자리.
문제 알림(2026-12-02): 한 바퀴 끝에 도구\긴급접수.py 접수를 한 번 부른다 → 3060 두 번 연속(약 10분) 「놀고 있음」 등 문제면 기록\알림대기\문제_*.json.
  까닭: 12-02 14:12~15:08 3060 이 30분 놀았는데 감독요약·긴급 표에만 올라 텔레그램이 한 건도 안 감.
다른 작업을 멈추거나 지우지 않는다. 인증 키 등은 다루지 않음.
"""
import json, os, subprocess, sys, time

ART = r"D:\art_train"; REC = os.path.join(ART, "기록"); NOWIN = 0x08000000 if os.name == "nt" else 0
GPU선 = 20.0; CPU선 = 25.0; 연속 = 2      # GPU선은 옛 기준(지금은 안 씀, 다른 곳이 읽을까 봐 남김)
주카드_덜씀 = 50.0; 주카드_놀음 = 15.0       # 3060 단독 기준
보조카드_한가 = 25.0                        # 1050 참고 기준(판정에 안 씀)
메모리참 = 80.0; CPU병목 = 80.0; 띄엄최대 = 80.0
주카드MB = 8000.0                           # 이보다 큰 그래픽 메모리를 가진 카드가 주 카드 후보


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


def 돌수있는대기(q):
    """정15(2026-12-02): 지금 돌 수 있는 대기 요청 이름들 — 「준비됨」 미충족(공정표가 미리 세운 요청)·「뒤에」 칸의 앞 요청이 아직 줄에 있는 것은 뺌."""
    if not os.path.isdir(q): return []
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import lanes as LN
    except Exception: LN = None
    names = {f[:-5]: f for f in os.listdir(q) if f.endswith(".json") and f not in ("감시중.json", "진행중.json")}
    out = []
    for n, f in names.items():
        try: j = json.load(open(os.path.join(q, f), encoding="utf-8")) or {}
        except Exception: j = {}
        if LN is not None and isinstance(j, dict):
            if not LN.prereq(j, os.path.dirname(q))[0]: continue
            if LN.deps_waiting(j, set(names) - {n}, set()): continue
        out.append(f)
    return out


def 카드별(표본):
    """표본마다의 카드 값을 카드별로 모은다 → [{'번호','이름','평균','최대','최소','메모리%','메모리최대%','쓴MB','전체MB','표본수'}].
    표본에 'g'(nvidia-smi 원본)가 있으면 카드 번호로 맞추고, 'gpu'(사용률 목록)만 있으면 순서로 맞춘다. 카드끼리는 절대 섞지 않는다."""
    모음 = {}
    for s in 표본:
        if s.get("g"):
            줄 = [(x["번호"], x) for x in s["g"]]
        else:
            줄 = [(i, {"번호": i, "이름": f"그래픽{i}", "사용률": v}) for i, v in enumerate(s.get("gpu") or [])]
        for n, x in 줄:
            m = 모음.setdefault(n, {"번호": n, "이름": x.get("이름", f"그래픽{n}"), "사용률": [], "메모리": [], "쓴MB": None, "전체MB": None})
            m["사용률"].append(float(x["사용률"]))
            if x.get("전체MB"):
                m["메모리"].append(x["쓴MB"] / x["전체MB"] * 100); m["쓴MB"] = x["쓴MB"]; m["전체MB"] = x["전체MB"]
    r = []
    for n in sorted(모음):
        m = 모음[n]; u = m["사용률"]
        r.append({"번호": n, "이름": m["이름"], "평균": round(sum(u) / len(u), 1), "최대": round(max(u), 1), "최소": round(min(u), 1),
                  "메모리%": round(m["메모리"][-1], 1) if m["메모리"] else None, "메모리최대%": round(max(m["메모리"]), 1) if m["메모리"] else None,
                  "쓴MB": m["쓴MB"], "전체MB": m["전체MB"], "표본수": len(u)})
    return r


def 주카드고르기(카드):
    """주 카드(3060) = 그래픽 메모리가 가장 크고 8기가 넘는 카드. 메모리 정보가 없으면 0번. 나머지는 보조 카드."""
    if not 카드: return None, []
    큰 = [c for c in 카드 if (c.get("전체MB") or 0) >= 주카드MB]
    주 = max(큰, key=lambda c: c["전체MB"]) if 큰 else (카드[0] if all(c.get("전체MB") is None for c in 카드) else max(카드, key=lambda c: c.get("전체MB") or 0))
    return 주, [c for c in 카드 if c is not 주]


def 주카드판정(표본, 본줄작업=None):
    """3060 단독 판정 → {'상태': 바쁨|덜 쓰는 중|놀고 있음|모름, '원인': [...], '카드': 3060 값, 'CPU평균', '보조': [1050 참고]}.
    본줄작업 = 진행중.json 의 요청.작업('그리기'·'실행' 등, 없으면 None)."""
    카드 = 카드별(표본); 주, 보조들 = 주카드고르기(카드)
    c = [s["cpu"] for s in 표본 if s.get("cpu") is not None]; cpu = round(sum(c) / len(c), 1) if c else None
    보조 = [{"번호": b["번호"], "이름": b["이름"], "평균": b["평균"], "최대": b["최대"], "메모리%": b["메모리%"],
             "한가함": b["평균"] < 보조카드_한가} for b in 보조들]
    if 주 is None: return {"상태": "모름", "원인": ["그래픽 카드 값을 못 읽음(nvidia-smi 응답 없음)"], "카드": None, "CPU평균": cpu, "보조": 보조}
    평 = 주["평균"]
    if 평 >= 주카드_덜씀: return {"상태": "바쁨", "원인": [], "카드": 주, "CPU평균": cpu, "보조": 보조}
    상태 = "놀고 있음" if 평 < 주카드_놀음 else "덜 쓰는 중"; 원인 = []
    if 주["메모리%"] is not None and 주["메모리%"] >= 메모리참:
        원인.append(f"메모리만 찬 상태(메모리 {주['메모리%']:.0f}%·연산 {평:.0f}%) — 모델은 올라가 있는데 연산 일감이 없음")
    if cpu is not None and cpu >= CPU병목:
        if 본줄작업 == "그리기": 원인.append(f"처리장치 병목 의심(CPU {cpu:.0f}%·본 줄 그리기 중) — 그래픽 카드가 CPU를 기다림")
        elif 본줄작업: 원인.append(f"CPU 일이 본 줄을 차지(CPU {cpu:.0f}%·본 줄 「{본줄작업}」) — 그래픽 일감이 안 들어옴")
        else: 원인.append(f"CPU {cpu:.0f}%인데 본 줄은 비어 있음 — 줄 밖의 CPU 일(무엇인지 모름), 처리장치 병목인지 가릴 수 없음")
    if 주["최대"] >= 띄엄최대: 원인.append(f"띄엄띄엄 돎(최대 {주['최대']:.0f}%·평균 {평:.0f}%) — 일과 일 사이 빈틈")
    if not 원인: 원인.append("일감 없음(메모리·CPU 모두 여유)")
    return {"상태": 상태, "원인": 원인, "카드": 주, "CPU평균": cpu, "보조": 보조}


def 손볼곳(원인):
    """원인 문구 → 감독이 손댈 자리(짧게)."""
    r = []
    for x in 원인:
        if x.startswith("메모리만 찬"): r.append("이미 올라간 모델로 상비 그리기 얹기(곁줄의 「그래픽 메모리 8GB 미만」 조건이 이 상태를 막음)")
        elif x.startswith("처리장치 병목"): r.append("그리기와 동시에 도는 CPU 일(블렌더·영상 조립) 줄이기")
        elif x.startswith("CPU 일이 본 줄"): r.append("곁줄로 그리기 곁들이기")
        elif x.startswith("띄엄띄엄"): r.append("줄 비는 틈에 상비 일감 바로 올리기")
        elif x.startswith("일감 없음"): r.append("상비 일감 채우기")
    return "; ".join(dict.fromkeys(r))


def 판정(표본, 대기수, 돌고있음, 본줄작업=None):
    """표본 = [{'gpu':[사용률...],'cpu':값(,'g':[nvidia-smi 원본])}] → 놀고 있는 자원 목록.
    「그래픽카드」는 3060 단독 판정(덜 쓰는 중·놀고 있음)일 때만 넣는다 — 두 카드 평균은 쓰지 않는다. 1050은 넣지 않는다."""
    놀 = []
    if 주카드판정(표본, 본줄작업)["상태"] in ("덜 쓰는 중", "놀고 있음"): 놀.append("그래픽카드")
    c = [s["cpu"] for s in 표본 if s.get("cpu") is not None]
    if c and sum(c) / len(c) < CPU선: 놀.append("CPU")
    return 놀


def 본줄바쁨():
    """효3(2026-12-02): 빠른 공급(30초) 조건을 상비 공급의 main_busy 와 같게 — 예전엔 요청 폴더가 완전히 비어야 해서
    공정표가 미리 세운(준비 안 된) 요청이 늘 있으면 사실상 5분에 한 건만 옮겼다. 상비 공급을 못 불러오면 예전 조건."""
    q = os.path.join(ART, "요청")
    try:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import standby_feed as SF
        return SF.main_busy(SF.paths(ART))[0]
    except Exception:
        return os.path.exists(os.path.join(q, "진행중.json")) or bool([f for f in os.listdir(q) if f.endswith(".json") and f != "감시중.json"])


def 한바퀴():
    표본 = []
    for _ in range(4):
        g = gpu(); c, m = cpu_mem(); 표본.append({"gpu": [x["사용률"] for x in g], "cpu": c, "mem": m, "g": g}); time.sleep(5)
    q = os.path.join(ART, "요청"); 대기 = 돌수있는대기(q)
    돌 = any(os.path.exists(os.path.join(q, *x)) for x in (("진행중.json",), ("줄", "계산.json"), ("줄", "가벼운.json")))   # 정15: 세 줄 모두
    try: 본줄작업 = ((json.load(open(os.path.join(q, "진행중.json"), encoding="utf-8")) or {}).get("요청") or {}).get("작업") if 돌 else None
    except Exception: 본줄작업 = None
    주 = 주카드판정(표본, 본줄작업)
    놀 = 판정(표본, len(대기), 돌, 본줄작업)
    카드 = 카드별(표본)
    한줄 = {"때": time.strftime("%Y-%m-%d %H:%M:%S"),
          "그래픽": [{"번호": x["번호"], "이름": x["이름"], "평균": x["평균"], "최대": x["최대"], "최소": x["최소"], "메모리%": x["메모리%"],
                    "메모리최대%": x["메모리최대%"], "쓴MB": x["쓴MB"], "전체MB": x["전체MB"]} for x in 카드],
          "CPU평균": 주["CPU평균"], "메모리%": 표본[-1]["mem"], "대기": len(대기), "본줄작업": 본줄작업, "놀고있음": 놀,
          "3060판정": {"상태": 주["상태"], "원인": 주["원인"], "평균": (주["카드"] or {}).get("평균"), "최대": (주["카드"] or {}).get("최대"),
                     "메모리%": (주["카드"] or {}).get("메모리%")},
          "보조카드": 주["보조"]}   # 1050 참고 — 판정에 안 씀
    try: 기록줄 = open(os.path.join(q, "기록", "감시_기록.txt"), encoding="utf-8", errors="ignore").read().splitlines()[-4:]
    except Exception: 기록줄 = []
    한줄["남는자리"] = 남는자리([x for x in 카드 if x.get("전체MB")], 한줄["CPU평균"], 남은램)
    if 주["상태"] in ("덜 쓰는 중", "놀고 있음"):   # 표본 한 번이면 바로 관제창에 보이게(관제창은 남는자리를 바로 보여 줌)
        k = 주["카드"]; 한줄["남는자리"].insert(0, f"3060 {주['상태']} {k['평균']:.0f}%(최대 {k['최대']:.0f}%) — " + " / ".join(x.split(" — ")[0] for x in 주["원인"]))
    한줄["줄막힘"] = 줄막힘(len(대기), 돌, 기록줄)
    os.makedirs(REC, exist_ok=True)
    with open(os.path.join(REC, "자원순찰.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(한줄, ensure_ascii=False) + "\n")
    p = os.path.join(REC, "놀고있음.json")
    try: 앞 = json.load(open(p, encoding="utf-8"))
    except Exception: 앞 = {}
    횟수 = {k: (앞.get("횟수", {}).get(k, 0) + 1 if k in 놀 else 0) for k in ("그래픽카드", "CPU")}
    횟수["줄막힘"] = 앞.get("횟수", {}).get("줄막힘", 0) + 1 if 한줄["줄막힘"] else 0
    횟수["보조카드한가"] = 앞.get("횟수", {}).get("보조카드한가", 0) + 1 if any(b["한가함"] for b in 한줄["보조카드"]) else 0
    json.dump({"갱신": 한줄["때"], "지금": 한줄, "횟수": 횟수, "보고": [k for k, v in 횟수.items() if v >= 연속 and k != "보조카드한가"],
               "지금덜씀": ([f"3060 {한줄['3060판정']['상태']}: " + "; ".join(한줄["3060판정"]["원인"])] if "그래픽카드" in 놀 else []),
               "참고": (["보조 카드 한가함(1050, 판정에 안 씀)"] if 횟수["보조카드한가"] else [])},
              open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try: 감독요약(한줄, 횟수)
    except Exception as e: print("감독요약 오류", e, flush=True)
    try: 문제접수()
    except Exception as e: print("문제 접수 오류", e, flush=True)
    return 한줄


def 문제접수():
    """2026-12-02 대표 「텔레그램은 문제가 생길 때만」: 놀고있음.json 을 쓴 바로 뒤 긴급 접수를 한 번 부른다 — 3060 10분 놀음·요청 사라짐·
    엉뚱한 그림·30분 안 풀림이면 기록\\알림대기\\문제_*.json 이 생김(글·1시간 한 번·8시 규칙은 긴급접수 한 곳). 긴급대응 지킴이 멈춰도 순찰이 대신 접수.
    겹침은 긴급접수의 접수.lock 이 막음."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 긴급접수 as E
    return E.collect(ART)


def 감독요약(한줄, 횟수):
    """감독(사람 대신 일을 판단하는 쪽)이 읽을 한 장짜리 요약. 이상이 없으면 「이상 없음」 한 줄 — 감독은 이 파일 하나만 읽고 끝낸다(토큰 절약).
    순찰·배달부·상비 공급이 알아서 하는 일은 「자동처리」로만 적고, 판단이 필요한 것만 「판단필요」에 올린다."""
    일 = []
    if 횟수.get("줄막힘", 0) >= 2: 일.append("줄 막힘 이어짐: " + "; ".join(한줄.get("줄막힘") or [])[:80])
    sb = os.path.join(ART, "상비요청"); 상비 = len([f for f in os.listdir(sb) if f.endswith(".json") and f != "상태.json"]) if os.path.isdir(sb) else 0
    판 = 한줄.get("3060판정") or {}
    if 횟수.get("그래픽카드", 0) >= 연속 and 판.get("상태") in ("덜 쓰는 중", "놀고 있음"):   # 3060 단독 — 1050은 여기 안 섞음
        덧 = " · 1050도 한가함" if any(b.get("한가함") for b in 한줄.get("보조카드") or []) else ""
        일.append(f"3060 {판['상태']} {횟수['그래픽카드']}회 이어짐(평균 {판.get('평균')}%·최대 {판.get('최대')}%·메모리 {판.get('메모리%')}%·CPU {한줄.get('CPU평균')}%{덧}) "
                 f"— 원인: {'; '.join(판.get('원인') or [])} → 손볼 곳: {손볼곳(판.get('원인') or [])}")
    if 횟수.get("그래픽카드", 0) >= 3 and 상비 < 5: 일.append(f"3060 놀고 상비 일감 {상비}개뿐 — 일감을 채워야 함")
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
    # 2026-12-01 공정표: 공정 연쇄가 조용히 서지 않게 — 처리기가 재시도 뒤에도 결과가 안 생긴 단계를 공정_판단필요.json 에 남김 → 여기 판단필요로 올림
    공정 = None
    try:
        하루 = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - 86400))   # 24시간 지난 항목은 안 올림(감독이 처리했거나 묵은 것)
        for x in [x for x in (json.load(open(os.path.join(REC, "공정_판단필요.json"), encoding="utf-8")).get("항목") or []) if str(x.get("때", "")) >= 하루][-5:]:
            일.append(f"공정 멈춤({x.get('때', '')[5:16]}): {x.get('글', '')}"[:160])
    except Exception: pass
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), "공정표.py")):   # 아직 배달 전이면 조용히 건너뜀
            import 공정표; 공정 = 공정표.one_line()    # 공정표 상태를 다시 계산해 한 줄(조각별 끝나는 시각 예측)
    except Exception as e: 공정 = f"공정표 읽기 실패 {type(e).__name__}"
    out = {"갱신": 한줄["때"], "한줄": ("이상 없음" if not 일 else f"판단 필요 {len(일)}건"), "판단필요": 일, "공정표": 공정,
           "자동처리": {"상비 줄": 상비, "대기": 한줄.get("대기"), "그래픽": [x["평균"] for x in 한줄.get("그래픽", [])], "CPU": 한줄.get("CPU평균"),
                      "3060": 판.get("상태"), "참고_보조카드": [f"{b['이름'][-8:]} {b['평균']}%" + (" 한가함" if b.get("한가함") else "") for b in 한줄.get("보조카드") or []]}}
    json.dump(out, open(os.path.join(REC, "감독요약.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def 자체검사():
    a = 판정([{"gpu": [5.0], "cpu": 10.0}] * 3, 0, False); b = 판정([{"gpu": [90.0], "cpu": 80.0}] * 3, 0, True)
    c = 남는자리([{"이름": "RTX 3060", "평균": 40.0, "쓴MB": 6000.0, "전체MB": 12288.0}], 70.0, 13.0); d = 줄막힘(1, False, [])
    ok = a == ["그래픽카드", "CPU"] and b == [] and len(c) == 2 and "6.1기가" in c[0] and len(d) == 1 and 줄막힘(0, False, []) == []
    print("자체검사(옛 판정)", "통과" if ok else "실패")
    ok2 = 판정시험(); print("자체검사(3060 단독 판정)", "통과" if ok2 else "실패")
    return 0 if (ok and ok2) else 1


def _표본(u3060, u1050, cpu, 쓴3060=11417.0, 순서뒤집기=False):
    """시험용 표본 4개. 3060 12288MB, 1050 4096MB(1050 메모리는 가정 — 실제 값은 대표 컴퓨터 기록으로 확인할 것)."""
    r = []
    for i in range(4):
        a = {"번호": 0, "이름": "NVIDIA GeForce RTX 3060", "사용률": u3060[i], "쓴MB": 쓴3060, "전체MB": 12288.0}
        b = {"번호": 1, "이름": "NVIDIA GeForce GTX 1050", "사용률": u1050[i], "쓴MB": 900.0, "전체MB": 4096.0}
        if 순서뒤집기: a["번호"], b["번호"] = 1, 0
        g = [b, a] if 순서뒤집기 else [a, b]
        r.append({"gpu": [x["사용률"] for x in g], "cpu": cpu, "mem": 60.0, "g": g})
    return r


def 판정시험():
    import tempfile, shutil
    실패 = []
    def 봐(이름, 조건):
        if not 조건: 실패.append(이름)
    # 1) 증상 재현: 3060 21%·메모리 92.9%·1050 8.8%·CPU 84%, 본 줄 블렌더(실행)
    s = _표본([30.0, 20.0, 18.0, 16.0], [8.8] * 4, 84.0)
    j = 주카드판정(s, "실행")
    봐("증상 상태", j["상태"] == "덜 쓰는 중" and j["카드"]["평균"] == 21.0 and j["카드"]["최대"] == 30.0 and j["카드"]["메모리%"] == 92.9)
    봐("증상 메모리만 참", any(x.startswith("메모리만 찬") for x in j["원인"]))
    봐("증상 CPU 일 본 줄", any(x.startswith("CPU 일이 본 줄") for x in j["원인"]))
    봐("증상 판정", 판정(s, 0, True, "실행") == ["그래픽카드"])
    봐("증상 1050 참고", j["보조"] and j["보조"][0]["한가함"] is True)
    # 2) 같은 수치인데 본 줄이 그리기 → 처리장치 병목 의심
    봐("병목", any(x.startswith("처리장치 병목") for x in 주카드판정(s, "그리기")["원인"]))
    # 3) 3060 바쁨(90%)·1050 놀음(2%) → 평균 46%라도 3060 정상, 판정 없음
    s = _표본([90.0] * 4, [2.0] * 4, 60.0)
    봐("바쁨 오판 없음", 판정(s, 0, True, "그리기") == [] and 주카드판정(s)["상태"] == "바쁨")
    # 4) 3060 놀음(10%)·1050 바쁨(95%) → 평균 52.5%가 3060 한가함을 가리면 안 됨
    s = _표본([10.0] * 4, [95.0] * 4, 30.0, 쓴3060=3000.0)
    봐("가림 없음", 판정(s, 0, False) == ["그래픽카드"] and 주카드판정(s)["상태"] == "놀고 있음")
    봐("일감 없음", 주카드판정(s)["원인"] == ["일감 없음(메모리·CPU 모두 여유)"])
    # 5) 띄엄띄엄
    s = _표본([95.0, 5.0, 5.0, 5.0], [0.0] * 4, 40.0, 쓴3060=5000.0)
    봐("띄엄", any(x.startswith("띄엄띄엄") for x in 주카드판정(s)["원인"]))
    # 6) 카드 번호가 바뀌어도(1050이 0번) 3060을 주 카드로 고름
    s = _표본([90.0] * 4, [3.0] * 4, 50.0, 순서뒤집기=True)
    봐("번호 뒤집힘", 판정(s, 0, True) == [] and "3060" in 주카드판정(s)["카드"]["이름"])
    # 7) 카드별 기록: 평균·최대·최소·메모리가 카드마다 따로
    k = 카드별(_표본([30.0, 20.0, 18.0, 16.0], [8.8] * 4, 84.0))
    봐("카드별", len(k) == 2 and k[0]["평균"] == 21.0 and k[0]["최소"] == 16.0 and k[1]["평균"] == 8.8 and k[1]["메모리%"] == 22.0)
    # 8) 감독요약: 3060 정상이면 1050 한가해도 판단필요에 안 올림 / 3060 덜 씀 두 번이면 원인과 함께 올림
    global ART, REC
    옛 = (ART, REC); t = tempfile.mkdtemp()
    try:
        ART = t; REC = os.path.join(t, "기록"); os.makedirs(REC)
        def 요약(u3060, 횟수):
            s = _표본(u3060, [2.0] * 4, 84.0); j = 주카드판정(s, "실행")
            한줄 = {"때": "2026-12-01 00:00:00", "그래픽": 카드별(s), "CPU평균": j["CPU평균"], "대기": 0,
                  "3060판정": {"상태": j["상태"], "원인": j["원인"], "평균": j["카드"]["평균"], "최대": j["카드"]["최대"], "메모리%": j["카드"]["메모리%"]}, "보조카드": j["보조"]}
            감독요약(한줄, 횟수); return json.load(open(os.path.join(REC, "감독요약.json"), encoding="utf-8"))["판단필요"]
        p = 요약([90.0] * 4, {"그래픽카드": 0, "CPU": 0, "줄막힘": 0, "보조카드한가": 5})
        봐("정상 3060 + 한가 1050 안 올림", not any("1050" in x or "3060" in x or "그래픽" in x for x in p))
        p = 요약([21.0] * 4, {"그래픽카드": 1, "CPU": 0, "줄막힘": 0})
        봐("한 번은 안 올림", not any(x.startswith("3060") for x in p))
        p = 요약([21.0] * 4, {"그래픽카드": 2, "CPU": 0, "줄막힘": 0})
        봐("두 번 올림", any(x.startswith("3060 덜 쓰는 중 2회") and "메모리만 찬" in x and "곁줄" in x for x in p))
    finally:
        ART, REC = 옛; shutil.rmtree(t, ignore_errors=True)
    # 9) 정15·효3: 준비 안 된 공정표 요청은 대기로 안 셈(줄 막힘 헛알림 없음) · 빠른 공급은 그런 요청만 있으면 「안 바쁨」
    t = tempfile.mkdtemp(); 옛 = (ART, REC)
    try:
        ART = t; REC = os.path.join(t, "기록"); q = os.path.join(t, "요청"); os.makedirs(q)
        json.dump({"작업": "실행", "파일": "컷그리기요청", "준비됨": [{"파일": "입체/없음.json", "칸": "전체"}]}, open(os.path.join(q, "5_공정03_3그리기.json"), "w", encoding="utf-8"))
        json.dump({"작업": "실행", "파일": "시사조립", "뒤에": ["5_공정03_3그리기"]}, open(os.path.join(q, "5_공정03_4조립.json"), "w", encoding="utf-8"))
        봐("준비 안 된 요청은 대기 아님", 돌수있는대기(q) == [] and 줄막힘(len(돌수있는대기(q)), False, []) == [])
        봐("빠른 공급: 준비 안 된 요청만 있으면 안 바쁨", 본줄바쁨() is False)
        json.dump({"작업": "그리기", "회차": "x"}, open(os.path.join(q, "b.json"), "w", encoding="utf-8"))
        봐("돌 수 있는 요청은 대기", 돌수있는대기(q) == ["b.json"] and 본줄바쁨() is True)
    finally:
        ART, REC = 옛; shutil.rmtree(t, ignore_errors=True)
    # 10) 문제 알림: 순찰이 두 번 연속 「놀고 있음」을 적으면 순찰 쪽 접수만으로도 알림 대기에 문제 글이 생김(긴급대응 지킴이 없어도)
    t = tempfile.mkdtemp(); 옛 = (ART, REC)
    try:
        ART = t; REC = os.path.join(t, "기록"); os.makedirs(REC)
        json.dump({"갱신": "2026-12-02 14:22:00", "횟수": {"그래픽카드": 2}, "지금": {"3060판정": {"상태": "놀고 있음", "평균": 3.0, "원인": ["일감 없음(메모리·CPU 모두 여유)"]}}},
                  open(os.path.join(REC, "놀고있음.json"), "w", encoding="utf-8"), ensure_ascii=False)
        문제접수(); 문제접수()
        글 = [json.load(open(f, encoding="utf-8")) for f in __import__("glob").glob(os.path.join(REC, "알림대기", "문제_3060놀음_*.json"))]
        봐("순찰 → 문제 글 하나", len(글) == 1 and 글[0]["문제"] is True and 글[0]["글"].startswith("3060 10분째 놀음"))
    finally:
        ART, REC = 옛; shutil.rmtree(t, ignore_errors=True)
    if 실패: print("  실패 항목:", ", ".join(실패))
    return not 실패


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
        bonpyeon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "본편공급.py")   # 본편 공급: 상비 공급보다 늘 먼저
        def 살아있음():
            try: open(pf, "w").write(str(os.getpid()))
            except Exception: pass
        while True:
            살아있음()
            if os.path.exists(bonpyeon): _run([sys.executable, bonpyeon], 60)
            if os.path.exists(feed): _run([sys.executable, feed], 60)
            hd = os.path.dirname(os.path.abspath(__file__))
            bd = os.path.join(hd, "배달부.py"); dz = os.path.join(hd, "배포대조.py")
            if os.path.exists(bd): _run([sys.executable, bd], 170)   # 배달부: 저장소 최신본을 알아서 옮김(감독 손 안 탐)
            elif os.path.exists(dz) and os.path.exists(os.path.join(REC, "배포목록.json")): _run([sys.executable, dz], 60)
            try: 한바퀴()
            except Exception as e: print("순찰 오류", e, flush=True)
            for _ in range(9):   # 5분 표본 사이에도 30초마다 줄을 본다 — 줄이 비면 상비 일감을 바로 올림(그래픽 카드가 몇 분씩 노는 틈 제거)
                time.sleep(30); 살아있음()   # 효2: 30초마다 살아있음 표시(바깥 한 바퀴가 400초를 넘겨 「이미 하나 돎」 검사가 틀리던 자리도 막음)
                try:
                    sd = os.path.join(hd, "곁줄.py")   # 블렌더 계산이 도는 동안 노는 3060 에 상비 그리기를 곁들임
                    if os.path.exists(sd): _run([sys.executable, sd], 40)
                except Exception: pass
                try:
                    if os.path.exists(bonpyeon): _run([sys.executable, bonpyeon], 60)   # 바쁨 판정은 본편공급이 스스로(보조가 돌면 선점하게 넣음)
                except Exception: pass
                try:
                    if os.path.exists(feed) and not 본줄바쁨():
                        _run([sys.executable, feed], 60)
                except Exception: pass
    print(json.dumps(한바퀴(), ensure_ascii=False))
