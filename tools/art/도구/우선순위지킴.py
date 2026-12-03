# -*- coding: utf-8 -*-
r"""3060 일 우선순위 지킴(2026-12-03 추가개선진단 다 — 감독 지시 「그림 서버는 보통보다 높음, 일꾼의 무거운 처리 장치 일은 보통보다 낮음」).

  python 우선순위지킴.py            ← 한 번 보고 고침(바꾼 것만 json 한 줄로 찍음)
  python 우선순위지킴.py 보기       ← 고치지 않고 지금 상태만
  python 우선순위지킴.py 자체검사

규칙
  · 그림 서버(명령줄에 ComfyUI\main.py) → 「보통보다 높음」(ABOVE_NORMAL). 「높음」(HIGH) 이상은 쓰지 않는다(게임 중 영향 — 지시).
  · 일꾼(SDK작업띄우기.py) 아래 모든 프로그램(에이전트·변환·블렌더·검수 등) 중 「보통」 이상 → 「보통보다 낮음」(BELOW_NORMAL).
    「유휴」·「보통보다 낮음」은 그대로 둔다(더 낮은 것은 올리지 않음). 일꾼 아래에서 뜬 그림 서버는 서버 규칙이 먼저.
  · 새로 뜨는 일꾼은 SDK작업띄우기.py 가 처음부터 자기를 「보통보다 낮음」으로 낮춰 띄우므로 자식이 물려받는다
    (윈도: 부모가 BELOW_NORMAL·IDLE 이면 자식은 그 등급을 물려받음 — CreateProcess 문서 dwCreationFlags 설명).
    이 지킴은 그 전에 뜬 일꾼·명시적으로 「보통」으로 띄운 것을 주기적으로(자원순찰 한 바퀴마다) 바로잡는다.
되돌리기: 자원순찰.py·SDK작업띄우기.py 의 .우선순위전_1203 사본. 서버를 보통으로 돌리려면 이 파일을 보류로 옮기면 자원순찰이 부르지 않음.
"""
import ctypes, json, os, subprocess, sys, time

NOWIN = 0x08000000
등급 = {0x40: "유휴", 0x4000: "보통보다 낮음", 0x20: "보통", 0x8000: "보통보다 높음", 0x80: "높음", 0x100: "실시간"}
순위 = {0x40: 0, 0x4000: 1, 0x20: 2, 0x8000: 3, 0x80: 4, 0x100: 5}
ABOVE, BELOW = 0x8000, 0x4000


def 프로세스목록():
    """[{pid, ppid, 이름, 명령줄}] — 파워셸 CIM(명령줄이 필요해서). 실패하면 []."""
    ps = ("Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress")
    try:
        o = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + ps],
                           capture_output=True, timeout=60, creationflags=NOWIN).stdout.decode("utf-8", "ignore")
        j = json.loads(o or "[]")
    except Exception:
        return []
    if isinstance(j, dict): j = [j]
    return [{"pid": int(x["ProcessId"]), "ppid": int(x["ParentProcessId"] or 0), "이름": x.get("Name") or "", "명령줄": x.get("CommandLine") or ""} for x in j]


def 등급읽기(pid):
    k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)   # QUERY_LIMITED_INFORMATION
    if not h: return None
    try: return k.GetPriorityClass(h) or None
    finally: k.CloseHandle(h)


def 등급쓰기(pid, cls):
    k = ctypes.windll.kernel32; h = k.OpenProcess(0x0200 | 0x1000, False, pid)   # SET_INFORMATION
    if not h: return False
    try: return bool(k.SetPriorityClass(h, cls))
    finally: k.CloseHandle(h)


def 서버인가(p): return "comfyui\\main.py" in p["명령줄"].lower().replace("/", "\\")
def 일꾼인가(p): return "sdk작업띄우기.py" in p["명령줄"].lower()


def 계획(목록, 등급표):
    """→ [(pid, 지금, 바꿀등급, 까닭)] — 읽기·쓰기와 떨어뜨려 자체검사가 가짜 목록으로 시험."""
    자식 = {}
    for p in 목록: 자식.setdefault(p["ppid"], []).append(p)
    out, 본 = [], set()
    for p in 목록:
        if 서버인가(p):
            g = 등급표.get(p["pid"])
            if g is not None and g != ABOVE: out.append((p["pid"], g, ABOVE, "그림 서버")); 본.add(p["pid"])
    for w in [p for p in 목록 if 일꾼인가(p)]:
        쌓 = [w]
        while 쌓:
            q = 쌓.pop()
            for c in 자식.get(q["pid"], []):
                if c["pid"] == q["pid"]: continue
                쌓.append(c)
                if c["pid"] in 본 or 서버인가(c): continue
                g = 등급표.get(c["pid"])
                if g is not None and 순위.get(g, 2) >= 순위[0x20]:
                    out.append((c["pid"], g, BELOW, "일꾼 아래 " + (c["이름"] or "?"))); 본.add(c["pid"])
            g = 등급표.get(q["pid"])
            if q is w and g is not None and 순위.get(g, 2) >= 순위[0x20] and q["pid"] not in 본:
                out.append((q["pid"], g, BELOW, "일꾼")); 본.add(q["pid"])
    # 부모가 이미 끝난 고아 계산 프로그램(일꾼이 띄우고 일꾼·셸이 먼저 끝난 변환 등 — 20:50 실측 변환 pid 27232 가 「보통」 고아)
    살 = {p["pid"] for p in 목록}
    for p in 목록:
        if p["pid"] in 본 or 서버인가(p) or p["ppid"] in 살: continue
        if p["이름"].lower() not in ("python.exe", "pythonw.exe", "blender.exe", "ffmpeg.exe"): continue
        g = 등급표.get(p["pid"])
        if g is not None and 순위.get(g, 2) >= 순위[0x20]:
            out.append((p["pid"], g, BELOW, "고아 " + p["이름"])); 본.add(p["pid"])
    return out


def 지키기(고침=True):
    목록 = 프로세스목록()
    if not 목록: return {"오류": "프로세스 목록 못 읽음"}
    관련 = [p for p in 목록 if 서버인가(p) or 일꾼인가(p)]
    if not 관련: return {"서버": [], "바꿈": []}
    # 일꾼 아래만 등급을 읽는다(전부 읽으면 느림)
    자식 = {}
    for p in 목록: 자식.setdefault(p["ppid"], []).append(p)
    대상 = {p["pid"] for p in 관련}; 쌓 = [p for p in 관련 if 일꾼인가(p)]
    while 쌓:
        q = 쌓.pop()
        for c in 자식.get(q["pid"], []):
            if c["pid"] not in 대상: 대상.add(c["pid"]); 쌓.append(c)
    살 = {p["pid"] for p in 목록}
    대상 |= {p["pid"] for p in 목록 if p["ppid"] not in 살 and p["이름"].lower() in ("python.exe", "pythonw.exe", "blender.exe", "ffmpeg.exe")}
    표 = {pid: 등급읽기(pid) for pid in 대상}
    할 = 계획(목록, 표); 바꿈 = []
    for pid, g, new, why in 할:
        ok = 등급쓰기(pid, new) if 고침 else None
        바꿈.append({"pid": pid, "전": 등급.get(g, g), "후": 등급.get(new), "까닭": why, "됨": ok})
    서버 = [{"pid": p["pid"], "등급": 등급.get(등급읽기(p["pid"]))} for p in 목록 if 서버인가(p)]
    return {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "서버": 서버, "바꿈": 바꿈, "일꾼수": sum(일꾼인가(p) for p in 목록)}


def 자체검사():
    잘못 = []
    def must(c, m):
        if not c: 잘못.append(m)
    목록 = [{"pid": 1, "ppid": 0, "이름": "python.exe", "명령줄": r"python.exe -s C:\comfy\ComfyUI_windows_portable\ComfyUI\main.py --port 8188"},
          {"pid": 2, "ppid": 0, "이름": "pythonw.exe", "명령줄": r"pythonw.exe D:\art_train\코드\도구\SDK작업띄우기.py 가 opus"},
          {"pid": 3, "ppid": 2, "이름": "python.exe", "명령줄": "에이전트실행기.py"},
          {"pid": 4, "ppid": 3, "이름": "blender.exe", "명령줄": "blender -b"},
          {"pid": 5, "ppid": 3, "이름": "python.exe", "명령줄": "변환.py"},
          {"pid": 6, "ppid": 3, "이름": "python.exe", "명령줄": r"python ComfyUI/main.py --port 8190"},
          {"pid": 7, "ppid": 0, "이름": "python.exe", "명령줄": "art_jobs.py 감시"}]
    목록.append({"pid": 8, "ppid": 999, "이름": "python.exe", "명령줄": "양자화.py"})          # 고아 변환
    목록.append({"pid": 9, "ppid": 999, "이름": "python.exe", "명령줄": r"ComfyUI\main.py"})  # 고아 서버
    표 = {1: 0x20, 2: 0x20, 3: 0x20, 4: 0x40, 5: 0x20, 6: 0x20, 7: 0x4000, 8: 0x20, 9: 0x8000}
    c = {pid: (new, why) for pid, g, new, why in 계획(목록, 표)}
    must(c.get(1, (0,))[0] == ABOVE, "서버 → 보통보다 높음")
    must(c.get(2, (0,))[0] == BELOW and c.get(3, (0,))[0] == BELOW and c.get(5, (0,))[0] == BELOW, "일꾼·에이전트·변환 → 보통보다 낮음")
    must(4 not in c, "유휴 블렌더는 올리지 않음")
    must(c.get(6, (0,))[0] == ABOVE, "일꾼 아래 그림 서버도 서버 규칙(보통보다 높음)")
    must(7 not in c, "이미 보통보다 낮음인 줄 처리기는 그대로")
    must(c.get(8, (0,))[0] == BELOW, "고아 변환 → 보통보다 낮음")
    must(9 not in c, "고아라도 서버는 낮추지 않음")
    must(all(v[0] in (ABOVE, BELOW) for v in c.values()), "높음 이상은 쓰지 않음")
    표[1] = ABOVE; must(1 not in {pid for pid, *_ in 계획(목록, 표)}, "이미 보통보다 높음이면 그대로")
    # 실제 읽기(바꾸지 않음): 이 프로그램 자신의 등급이 읽히는지
    must(등급읽기(os.getpid()) in 등급, "등급 읽기")
    print("자체검사", "통과" if not 잘못 else "실패: " + "; ".join(잘못))
    return 0 if not 잘못 else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "자체검사": sys.exit(자체검사())
    print(json.dumps(지키기(고침=not (a and a[0] == "보기")), ensure_ascii=False))
