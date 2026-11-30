# -*- coding: utf-8 -*-
"""대표 컴퓨터 상태 한눈에 — 그래픽카드 메모리, 그림·작업 프로세스, 디스크, 작업 줄. {"작업":"실행","파일":"진단"}"""
import json, os, shutil, subprocess, sys, time
NOWIN = 0x08000000 if os.name == "nt" else 0
def sh(cmd, t=40):
    try: return subprocess.run(cmd, capture_output=True, text=True, timeout=t, creationflags=NOWIN, encoding="utf-8", errors="replace").stdout.strip()
    except Exception as e: return f"(실패 {e})"
print(time.strftime("%Y-%m-%d %H:%M:%S"), "진단", flush=True)
print("── 그래픽카드\n" + sh(["nvidia-smi", "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu", "--format=csv,noheader"]))
print("── 그래픽카드를 쓰는 프로세스\n" + sh(["nvidia-smi", "--query-compute-apps=pid,used_memory,name", "--format=csv,noheader"]))
ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | %{ '{0} {1}MB {2}' -f $_.ProcessId, [int]($_.WorkingSetSize/1MB), ($_.CommandLine -replace '\\s+',' ').Substring(0, [Math]::Min(170, ($_.CommandLine -replace '\\s+',' ').Length)) }"
print("── 파이썬 프로세스(번호 메모리 명령)\n" + sh(["powershell", "-NoProfile", "-Command", ps], 60))
print("── 본체 메모리\n" + sh(["powershell", "-NoProfile", "-Command", "$o=Get-CimInstance Win32_OperatingSystem; '전체 {0}GB · 남음 {1}GB' -f [int]($o.TotalVisibleMemorySize/1MB), [math]::Round($o.FreePhysicalMemory/1MB,1)"]))
for d in ("C:\\", "D:\\"):
    try: u = shutil.disk_usage(d); print(f"── 디스크 {d} 남음 {u.free / 2**30:.0f}GB / {u.total / 2**30:.0f}GB")
    except Exception as e: print("디스크", d, e)
print("── 게임 관련 프로세스\n" + sh(["powershell", "-NoProfile", "-Command", "Get-Process | ?{ $_.Name -match 'riot|league|vgc|vgtray' } | %{ $_.Name } | sort -Unique"]))
REQ = r"D:\art_train\요청"
try:
    print("── 작업 줄:", [x for x in os.listdir(REQ) if x.endswith(".json")])
    for n in ("진행중.json", "감시중.json"):
        p = os.path.join(REQ, n)
        if os.path.exists(p): print("  ", n, open(p, encoding="utf-8").read()[:200])
except Exception as e: print("작업 줄 읽기 실패", e)
