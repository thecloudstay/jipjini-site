# -*- coding: utf-8 -*-
# 관제창 띄우개(경로에 한글이 없는 자리) — 순찰을 창 없이 세우고 관제창을 이 창에 띄운다. 2026-12-01
import os, runpy, subprocess, sys, traceback
D = r"D:\croll\코드\도구"
try:
    os.system("title 미술팀 관제창")
    subprocess.Popen([sys.executable, "-u", os.path.join(D, "자원순찰.py"), "감시"], creationflags=0x08000000 | 0x00000008 | 0x00000200, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sys.argv = [os.path.join(D, "관제창.py")] + sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
except SystemExit: pass
except BaseException:
    traceback.print_exc(); input("오류로 멈췄습니다. 이 창의 글을 감독에게 알려 주세요. (엔터를 누르면 닫힘)")
