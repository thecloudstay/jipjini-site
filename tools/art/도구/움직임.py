# -*- coding: utf-8 -*-
r"""층 나눠 움직이기(layer_motion.py)를 요청 줄에서 부르는 얇은 입구 — 창 없이(art_jobs 가 창 없는 깃발로 띄움), 잠금·기록은 layer_motion 이 함.
{"작업":"실행","파일":"움직임","인자":["판","<회차>"]}    큐원 눈·입 판(그래픽 카드)
{"작업":"실행","파일":"움직임","인자":["영상","<회차>"]}  칸 그림·mp4·판정(그래픽 카드 없이)
주문: D:\art_train\주문\<회차>.json (움직임표). 결과: D:\art_train\결과\<회차>_평가용 폴더"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
a = sys.argv[1:]
if len(a) < 2 or a[0] not in ("판", "영상"): print("인자: 판|영상 <회차>"); sys.exit(2)
sys.exit(subprocess.call([sys.executable, "-u", os.path.join(CODE, "layer_motion.py"), a[0], a[1]], cwd=CODE,
                         creationflags=0x08000000 if os.name == "nt" else 0))
