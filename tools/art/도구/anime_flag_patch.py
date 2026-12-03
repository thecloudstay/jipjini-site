# -*- coding: utf-8 -*-
"""2026-11-30 대표 「평면도는 애니 작업 시 모두 종료」: 애니(그림·영상) 작업이 도는 동안 평면도 쪽 자동 작업이 스스로 물러나게 한다.
game_check.py 에 anime_on() 을 더하고 gaming() 이 그것도 보게 한다. flag_on() 만 보는 두 곳(plan_ledger, run_all)도 함께 보게 한다."""
import io, os, sys
C = r"D:\art_train\코드"
def patch(name, old, new, must=True):
    p = os.path.join(C, name); s = io.open(p, encoding="utf-8").read()
    if new in s: print(name, "이미 적용"); return
    if old not in s:
        print(name, "못 찾음"); 
        if must: sys.exit(1)
        return
    io.open(p + ".애니전", "w", encoding="utf-8").write(s)
    io.open(p, "w", encoding="utf-8", newline="").write(s.replace(old, new, 1)); print(name, "적용")
patch("game_check.py", "def gaming(tasklist_out=None):\n    if os.name != \"nt\": return False\n    if flag_on(): return True\n",
 "def anime_on():\n    \"\"\"2026-11-30 대표 「평면도는 애니 작업 시 모두 종료」: art_jobs 감시가 작업 중일 때 30초마다 anime_on.txt 를 새로 쓴다. 3분 안이고 off 가 아니면 애니 작업 중.\"\"\"\n    p = os.path.join(BASE, \"anime_on.txt\")\n    try:\n        t = open(p, encoding=\"utf-8\", errors=\"ignore\").read().strip().lower()\n        if t.startswith(\"until:\"): return time.time() < float(t[6:])   # 손으로 정한 시각까지\n        if time.time() - os.path.getmtime(p) >= 180: return False\n        return not t.startswith(\"off\")\n    except ValueError:\n        return False\n    except OSError:\n        return False\n\n\ndef gaming(tasklist_out=None):\n    if os.name != \"nt\": return False\n    if flag_on() or anime_on(): return True\n")
for n in ("plan_ledger.py", "run_all.py"):
    patch(n, "        import game_check\n        return game_check.flag_on()\n", "        import game_check\n        return game_check.flag_on() or game_check.anime_on()   # 2026-11-30 애니 작업 중에도 쉰다\n")

import time
io.open(r"D:\croll\anime_on.txt", "w", encoding="utf-8").write("until:%d" % (time.time() + 45 * 60))
sys.path.insert(0, C); import importlib, game_check; importlib.reload(game_check)
print("anime_on", game_check.anime_on(), "gaming", game_check.gaming(), "flag_on", game_check.flag_on())
