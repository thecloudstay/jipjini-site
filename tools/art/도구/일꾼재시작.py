# -*- coding: utf-8 -*-
r"""일꾼 재시작 (2026-12-03 19:38 감독) — 감독이 지시를 고쳐 일꾼을 다시 띄울 때 쓰는 한 곳.

19:37 사고: 지시.md 쓰기가 실패했는데 그대로 다시 띄워 일꾼이 옛 지시로 1분 돎.
이 도구는 ① 지시.md 가 「방금(기본 10분 안)」 고쳐졌는지와 넣으려던 문구가 실제로 들어 있는지 확인하고
② 기존 일꾼을 하위 프로그램까지(/T) 끄고 ③ 줄 잠금이 그 일꾼 것이면 치우고 ④ 다시 띄운 뒤 ⑤ 살아 있는지 확인한다.
확인이 하나라도 틀리면 띄우지 않고 까닭을 남긴다.

쓰기: python 일꾼재시작.py <이름> [모델=opus] [--문구 "지시에 반드시 있어야 할 글"]
결과: D:\art_train\기록\SDK작업\<이름>\재시작.json
"""
import json, os, subprocess, sys, time

ART = r"D:\art_train"; PYW = r"C:\Users\thecl\AppData\Local\Programs\Python\Python313\pythonw.exe"
LAUNCH = os.path.join(ART, "코드", "도구", "SDK작업띄우기.py")


def _procs():
    t = subprocess.run('wmic process where "name like \'python%\'" get ProcessId,CommandLine /format:csv',
                       capture_output=True, text=True, shell=True, encoding="cp949", errors="replace").stdout
    return [l for l in t.splitlines() if "SDK작업띄우기.py" in l]


def main(name, model="opus", must=None, fresh=600):
    d = os.path.join(ART, "기록", "SDK작업", name); f = os.path.join(d, "지시.md"); r = {"이름": name, "때": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        age = time.time() - os.path.getmtime(f); txt = open(f, encoding="utf-8").read()
    except OSError as e:
        r["결과"] = f"지시.md 없음 — 안 띄움 ({e})"; return r
    if age > fresh: r["결과"] = f"지시.md 가 {int(age)}초 전 그대로 — 고친 지시가 안 들어감, 안 띄움"; return r
    if must and must not in txt: r["결과"] = f"넣으려던 문구가 지시.md 에 없음 — 안 띄움"; return r
    killed = []
    for l in _procs():
        if f" {name} " in l + " ":
            pid = l.strip().split(",")[-1]; subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True); killed.append(pid)
    time.sleep(2)
    lock = os.path.join(ART, "요청", "기록", "잠금.lock")
    if os.path.exists(lock):
        lt = open(lock, encoding="utf-8", errors="replace").read()
        if not lt.startswith("art_jobs "):
            try: os.remove(lock); r["잠금치움"] = lt[:40]
            except OSError: pass
    subprocess.Popen([PYW, LAUNCH, name, model], creationflags=0x08000000 | 0x00000008)
    time.sleep(4)
    alive = any(f" {name} " in l + " " for l in _procs())
    r.update({"끔": killed, "지시나이초": int(age), "살아있음": alive, "결과": "다시 띄움" if alive else "띄웠으나 안 보임 — 확인 필요"})
    return r


if __name__ == "__main__":
    a = sys.argv[1:]; must = None
    if "--문구" in a: i = a.index("--문구"); must = a[i + 1]; a = a[:i] + a[i + 2:]
    r = main(a[0], a[1] if len(a) > 1 else "opus", must)
    os.makedirs(os.path.join(ART, "기록", "SDK작업", a[0]), exist_ok=True)
    json.dump(r, open(os.path.join(ART, "기록", "SDK작업", a[0], "재시작.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(r, ensure_ascii=False))
