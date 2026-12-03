# -*- coding: utf-8 -*-
r"""평면도 양보 (2026-12-03 23:30 감독, 대표 「평면도 작업은 자동으로 꺼지게 하자, 애니 작업 우선 조건」)

애니 작업이 도는 동안 평면도 자동 작업(D:\croll\코드 의 수집·변환·학습)을 「일시 정지」하고, 애니가 3분 쉬면 다시 풀어 준다.
  - 끄지 않고 얼려 두는 것(프로세스 일시 정지)이라 하던 일을 잃지 않는다. 풀면 그 자리부터 이어 간다.
  - 애니 작업 중 = 요청\진행중.json 이 있거나, 요청\ 에 기다리는 그림 요청이 있거나, E: 이전 복사(robocopy)가 돌거나, 기록\애니우선.txt 가 있을 때.
  - 대상 = 명령줄이 D:\croll\코드\ 의 평면도 프로그램(run_all·plan_*·pc_convert·art_collect·sorter)인 파이썬. 애니(art_jobs·lanes·second_lane·train_style·자원순찰·관제창·배달부)는 건드리지 않음.
  - 15초마다 확인. 새로 뜬 평면도 프로그램도 바로 얼림. 창 없이.
쓰기: pythonw 평면도양보.py          (상시)
      python 평면도양보.py 풀기     (모두 풀고 끝냄)
기록: D:\art_train\기록\평면도양보.json
"""
import ctypes, csv, io, json, os, subprocess, sys, time
ART = r"D:\art_train"; REQ = os.path.join(ART, "요청"); LOG = os.path.join(ART, "기록", "평면도양보.json")
대상 = ("run_all.py", "plan_ledger.py", "plan_learn.py", "plan_archive.py", "plan_queue_worker.py", "pc_convert.py", "art_collect.py", "sorter.py")
쉼초 = 180
nt = ctypes.WinDLL("ntdll"); k32 = ctypes.WinDLL("kernel32")


def 목록():
    raw = subprocess.run("wmic process get ProcessId,CommandLine /format:csv", capture_output=True, text=True, shell=True,
                         encoding="cp949", errors="replace", timeout=60, creationflags=0x08000000).stdout
    out = []
    for r in csv.reader(io.StringIO(raw.strip())):
        if len(r) < 3 or not r[-1].isdigit(): continue
        cl = ",".join(r[1:-1])
        if "\\croll\\" in cl.lower().replace("/", "\\") and any(x in cl for x in 대상): out.append((int(r[-1]), cl[-90:]))
    return out


def 얼림(pid, 풀기=False):
    h = k32.OpenProcess(0x0800, False, pid)   # PROCESS_SUSPEND_RESUME
    if not h: return False
    r = (nt.NtResumeProcess if 풀기 else nt.NtSuspendProcess)(h); k32.CloseHandle(h); return r == 0


def 애니중():
    if os.path.exists(os.path.join(REQ, "진행중.json")): return "그림 줄 도는 중"
    if any(f.endswith(".json") and f not in ("감시중.json", "진행중.json") for f in os.listdir(REQ)): return "그림 요청 대기"
    if os.path.exists(os.path.join(ART, "기록", "애니우선.txt")): return "애니우선 표시"
    r = subprocess.run('tasklist /FI "IMAGENAME eq robocopy.exe" /NH', capture_output=True, text=True, shell=True, encoding="cp949", errors="replace", creationflags=0x08000000).stdout
    if "robocopy" in r.lower(): return "E: 복사 중"
    return None


def 상시():
    얼린 = {}; 마지막애니 = 0; S = {"시작": time.strftime("%Y-%m-%d %H:%M:%S")}
    while True:
        try:
            why = 애니중(); now = time.time()
            if why: 마지막애니 = now
            ps = 목록()
            if why:
                for pid, cl in ps:
                    if pid not in 얼린 and 얼림(pid): 얼린[pid] = cl
            elif now - 마지막애니 > 쉼초 and 얼린:
                for pid in list(얼린):
                    얼림(pid, 풀기=True); 얼린.pop(pid, None)
            살아있음 = {p for p, _ in ps}
            for pid in list(얼린):
                if pid not in 살아있음: 얼린.pop(pid, None)
            S.update(때=time.strftime("%H:%M:%S"), 애니=why, 얼린수=len(얼린), 얼린것=list(얼린.values())[:12])
            json.dump(S, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as e:
            S["오류"] = str(e)[:200]
        time.sleep(15)


if __name__ == "__main__":
    if "풀기" in sys.argv[1:]:
        n = sum(얼림(p, 풀기=True) for p, _ in 목록()); print("풂", n)
    else:
        상시()
