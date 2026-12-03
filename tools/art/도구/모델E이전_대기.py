# -*- coding: utf-8 -*-
r"""E: 이전 — 복사가 끝나길 기다렸다가 그림 줄이 비는 틈에 바꿈 (2026-12-03 23:16 감독)
그동안 그래픽 카드는 본 제작 전 정리 시험을 돈다(대표 「그래픽카드 놀고 있을 때 미리 하자」).
① 기록\모델E이전.json 이 「복사 끝」(확인 없음 비었음)이 될 때까지 기다림(최대 90분)
② 요청\공정멈춤.txt 를 둬 새 그림을 안 집게 하고, 도는 그림(진행중.json)이 끝나길 기다림(최대 25분)
③ 모델E이전.py 바꿈 (시스템 파이썬으로 — 그림 프로그램 파이썬은 모두 멈춤)
④ 멈춤 표시를 치우고, E: 에서 처음 읽는 측정 그림 1장을 줄 맨 앞에 넣음
기록: 기록\모델E이전_대기.json
"""
import json, os, subprocess, sys, time
ART = r"D:\art_train"; LOG = os.path.join(ART, "기록", "모델E이전.json"); ME = os.path.join(ART, "기록", "모델E이전_대기.json")
STOP = os.path.join(ART, "요청", "공정멈춤.txt"); RUN = os.path.join(ART, "요청", "진행중.json")
S = {"시작": time.strftime("%H:%M:%S")}
def 적기(**k):
    S.update(k); S["때"] = time.strftime("%H:%M:%S"); json.dump(S, open(ME, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
t0 = time.time()
while True:
    try: d = json.load(open(LOG, encoding="utf-8"))
    except Exception: d = {}
    st = d.get("단계", "")
    if st == "복사 끝" and not d.get("복사확인_없음"): break
    if "실패" in st: 적기(단계="복사 실패라 멈춤", 복사단계=st); sys.exit(1)
    if time.time() - t0 > 90 * 60: 적기(단계="복사 90분 넘음 — 멈춤"); sys.exit(1)
    적기(단계="복사 기다림", 복사단계=st); time.sleep(30)
open(STOP, "w", encoding="utf-8").write("모델E이전_대기 — E: 로 바꿔 끼우는 동안 새 그림 멈춤")
t1 = time.time()
while os.path.exists(RUN) and time.time() - t1 < 25 * 60:
    적기(단계="그림 끝나길 기다림"); time.sleep(10)
r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(ART, "코드", "도구", "모델E이전.py"), "바꿈"], capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
try: 결과 = json.load(open(LOG, encoding="utf-8"))
except Exception: 결과 = {}
if os.path.exists(STOP): os.remove(STOP)
ok = 결과.get("단계") == "바꿈 끝" and all(all(v) if isinstance(v, list) else v for v in (결과.get("확인") or {"x": False}).values())
if ok:
    src = os.path.join(ART, "주문", "두번째묶음_인물_화그림.json")
    o = json.load(open(src, encoding="utf-8"))
    for g in o["그림"]: g["id"] = g["id"].replace("두번째묶음", "E첫묶음")
    o["설명"] = "감독: E: 로 옮긴 뒤 첫 묶음 — 서버 켜기·모델 올리기 시간 측정 1장"
    json.dump(o, open(os.path.join(ART, "주문", "E측정_인물_화그림.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"작업": "실행", "파일": "깊이제어시험", "인자": ["E측정_인물_화그림"], "먼저": True, "새치기": True, "메모": "감독: E: 첫 묶음 측정 1장"},
              open(os.path.join(ART, "요청", "0_E측정_인물.json"), "w", encoding="utf-8"), ensure_ascii=False)
적기(단계="끝" if ok else "바꿈 실패(되돌림 확인)", 바꿈결과=결과.get("단계"), 종료값=r.returncode, 오류=(r.stderr or "")[-400:])
