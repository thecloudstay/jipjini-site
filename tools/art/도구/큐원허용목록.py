# -*- coding: utf-8 -*-
r"""큐원제작 허용목록 — 큐원 4걸음(+자체 모델 덧칠)으로 만든 그림만 화면 배치·기준 그림으로 쓴다(대표 12-02 09:47 절대 규칙).

목록 파일: D:\art_train\규격서\큐원제작_허용목록.json (이 도구가 만든다. 손으로 고쳐도 됨 — 「손추가」 칸은 갱신 때 지우지 않음)
  {"갱신": 시각, "폴더": [큐원 결과 폴더(art_train 기준)], "그림": [허용 그림], "뺌": [결함 — 결과\큐원_전면\결함_목록.txt], "기준": {"sae": "규격서/인물/sae_큐원기준.png", ...},
   "기준원본": {"규격서/인물/sae_큐원기준.png": "결과/.../sae_정면_1.png"}, "손추가": [...],
   "단독그리기_작업": ["그리기", ...],  "단독그리기_도구": ["집그리기", ...],  "곁줄_단독그리기": false}
판정: 그림 경로가 「그림」·「손추가」에 있거나, 「기준」 값이면 허용. 입체\·뼈대\·자세\·세트\ 아래(3D 밑작업·뼈대 지도)는 그림이 아니라 밑작업이라 따로 허용.

쓰는 법: python 큐원허용목록.py 갱신          (결과 폴더를 훑어 목록을 다시 씀)
        python 큐원허용목록.py 기준 <인물> <그림>   (큐원 인물표 그림을 규격서\인물\<인물>_큐원기준.png 로 올림 — 그림이 목록에 있어야 함)
        python 큐원허용목록.py 확인 <그림…>
        python 큐원허용목록.py 자체검사
큐원 결과로 치는 것: 결과\판17·판22·판27·판28·판30*, 결과\*_화그림_평가용 (qwen_edit 화그림 흐름)의 완성\<id>.png 중
  옆 <id>.json 의 「허가」에 Qwen 이 적힌 것(판22 는 큐원 2511 이라 폴더째). 도우미 그림(_시도·_원본·_흰바탕·_인물자리·_자세·검사) 은 뺌.
  03-5·영상째·레트로 덧칠 결과는 넣지 않는다(대표 12-02 09:30 중지 · 영상째 컷은 화면에 쓰지 않음)."""
import glob, json, os, re, sys, time

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass

ART = r"D:\art_train"
목록파일 = os.environ.get("큐원허용목록") or os.path.join(ART, "규격서", "큐원제작_허용목록.json")
판폴더 = re.compile(r"^(판17|판22|판27|판28|판30)")
화그림폴더 = re.compile(r"_화그림_평가용$")
뺄폴더 = re.compile(r"03-5|영상째|레트로|영상시험")
도우미 = re.compile(r"_(시도\d*|원본|흰바탕|흰바탕검사|인물자리|자세|덧칠전|비교|모아보기)|검사|^_")
밑작업 = ("입체", "뼈대", "자세", "세트", "배치_각도", "배치_동작", "인형")
기본 = {"단독그리기_작업": ["그리기", "첫시험", "회차", "묶음", "묶음다시", "묶음주문"],
        "단독그리기_도구": ["집그리기", "자산시험", "빠른그리기시험"],
        "곁줄_단독그리기": False}


def 상대(p, art=None):
    art = art or ART
    p = str(p).replace("/", os.sep)
    a = os.path.abspath(p if os.path.isabs(p) else os.path.join(art, p)); b = os.path.abspath(art)
    if os.path.normcase(a).startswith(os.path.normcase(b) + os.sep): return a[len(b) + 1:].replace(os.sep, "/")
    return a.replace(os.sep, "/")


def 읽기(경로=None):
    try: d = json.load(open(경로 or 목록파일, encoding="utf-8"))
    except Exception: d = {}
    for k, v in 기본.items(): d.setdefault(k, v)
    return d


def 밑작업인가(p, art=None):
    r = 상대(p, art)
    return r.split("/")[0] in 밑작업


def 허용(p, d=None, art=None):
    d = d if d is not None else 읽기()
    r = 상대(p, art).lower()
    if r in {상대(x, art).lower() for x in (d.get("뺌") or [])}: return False   # 큐원이지만 결함(눈검수)으로 배치·기준 금지
    s = {상대(x, art).lower() for x in (d.get("그림") or []) + (d.get("손추가") or []) + list((d.get("기준") or {}).values())}
    return r in s


def _큐원인가(png):
    j = png[:-4] + ".json"
    if not os.path.exists(j): return False
    try: t = open(j, encoding="utf-8", errors="replace").read()
    except Exception: return False
    return "Qwen" in t or "큐원" in t


def 훑기(art=None):
    art = art or ART; res = os.path.join(art, "결과"); 폴더, 그림 = [], []
    for d in sorted(os.listdir(res)) if os.path.isdir(res) else []:
        if 뺄폴더.search(d) or not (판폴더.match(d) or 화그림폴더.search(d)): continue
        done = os.path.join(res, d, "완성")
        if not os.path.isdir(done): continue
        통째 = d.startswith("판22")   # 큐원 그림 고치기 2511 판 — 옆 json 이 없음
        n0 = len(그림)
        for p in sorted(glob.glob(os.path.join(done, "*.png"))):
            b = os.path.basename(p)[:-4]
            if 도우미.search(b): continue
            if 통째 or _큐원인가(p): 그림.append(상대(p, art))
        if len(그림) > n0: 폴더.append(상대(os.path.join(res, d), art))
    return 폴더, 그림


def 갱신(art=None, 경로=None):
    art = art or ART; d = 읽기(경로)
    폴더, 그림 = 훑기(art)
    기준 = {k: v for k, v in (d.get("기준") or {}).items() if os.path.exists(os.path.join(art, v.replace("/", os.sep)))}
    d.update({"갱신": time.strftime("%Y-%m-%d %H:%M:%S"), "폴더": 폴더, "그림": 그림, "기준": 기준,
              "설명": "큐원 4걸음(+자체 모델 덧칠)으로 만든 그림만 허용. 주문서점검이 컷 주문의 기준 그림·배치 그림을 이 목록과 대조하고, 요청 입구(art_jobs)가 단독 그리기를 거절함. 도구\\큐원허용목록.py 갱신 으로 다시 씀."})
    d.setdefault("손추가", []); d.setdefault("뺌", [])
    뺌파일 = os.path.join(art, "결과", "큐원_전면", "결함_목록.txt")   # 눈검수 결함 목록(탭 앞이 그림 경로)
    if os.path.exists(뺌파일):
        d["뺌"] = sorted(set(d["뺌"]) | {l.split("	")[0].strip() for l in open(뺌파일, encoding="utf-8") if l.strip() and not l.startswith("#")})
    os.makedirs(os.path.dirname(경로 or 목록파일), exist_ok=True)
    json.dump(d, open(경로 or 목록파일, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return d


def 기준올리기(who, src, art=None, 경로=None):
    """큐원 인물표 그림 src → 규격서\\인물\\<who>_큐원기준.png. src 가 허용목록에 있어야 함."""
    import shutil
    art = art or ART; d = 읽기(경로)
    if not 허용(src, d, art): d = 갱신(art, 경로)
    if not 허용(src, d, art): raise SystemExit(f"허용목록에 없는 그림이라 기준으로 못 올림: {src}")
    dst = os.path.join(art, "규격서", "인물", f"{who}_큐원기준.png")
    shutil.copyfile(src if os.path.isabs(src) else os.path.join(art, src), dst)
    r = 상대(dst, art); d.setdefault("기준", {})[who] = r; d.setdefault("기준원본", {})[r] = 상대(src, art)
    json.dump(d, open(경로 or 목록파일, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return dst


def 자체검사():
    import tempfile, shutil
    t = tempfile.mkdtemp(); ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    try:
        q = os.path.join(t, "결과", "판17_큐원_평가용", "완성"); os.makedirs(q)
        p = os.path.join(t, "결과", "설정_sae", "완성"); os.makedirs(p)
        v = os.path.join(t, "결과", "s01L03-5_화그림_평가용", "완성"); os.makedirs(v)
        h = os.path.join(t, "결과", "s01L본편_화그림_평가용", "완성"); os.makedirs(h)
        for d_, n, js in ((q, "a", "Qwen Research"), (p, "b", "painter"), (v, "c", "Qwen"), (h, "k01", "Qwen"), (h, "k01_시도0", "Qwen")):
            open(os.path.join(d_, n + ".png"), "wb").write(b"x"); open(os.path.join(d_, n + ".json"), "w", encoding="utf-8").write(json.dumps({"허가": js}))
        os.makedirs(os.path.join(t, "규격서", "인물"))
        lp = os.path.join(t, "규격서", "큐원제작_허용목록.json")
        d = 갱신(t, lp)
        must(허용(os.path.join(q, "a.png"), d, t) and 허용("결과/s01L본편_화그림_평가용/완성/k01.png", d, t), "큐원 판·화그림 결과는 허용")
        must(not 허용(os.path.join(p, "b.png"), d, t), "자체 모델 단독(설정_*) 그림은 허용 안 됨")
        must(not 허용(os.path.join(v, "c.png"), d, t), "03-5 결과는 넣지 않음")
        must(not 허용(os.path.join(h, "k01_시도0.png"), d, t), "도우미 그림(_시도) 은 뺌")
        dst = 기준올리기("sae", os.path.join(q, "a.png"), t, lp); d = 읽기(lp)
        must(os.path.exists(dst) and 허용(dst, d, t), "큐원 그림을 기준으로 올리면 기준도 허용")
        try: 기준올리기("sin", os.path.join(p, "b.png"), t, lp); must(False, "자체 모델 그림은 기준으로 못 올림")
        except SystemExit: must(True, "자체 모델 그림은 기준으로 못 올림")
        d2 = dict(d, 뺌=["결과/판17_큐원_평가용/완성/a.png"])
        must(not 허용(os.path.join(q, "a.png"), d2, t), "결함 목록(뺌)에 있으면 큐원 그림이어도 허용 안 됨")
        must(밑작업인가("입체/큐원인물표/x.png", t) and not 밑작업인가("결과/x.png", t), "입체\\ 아래는 밑작업")
        must("그리기" in 읽기(lp)["단독그리기_작업"] and 읽기(lp)["곁줄_단독그리기"] is False, "단독 그리기 작업 이름·곁줄 막음 기본값")
    finally: shutil.rmtree(t, ignore_errors=True)
    print("자체검사:", "통과" if ok else "실패"); return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(자체검사())
    if a[0] == "갱신":
        d = 갱신(); print(f"허용목록 갱신 — 폴더 {len(d['폴더'])} · 그림 {len(d['그림'])} · 기준 {len(d.get('기준') or {})} → {목록파일}")
    elif a[0] == "기준" and len(a) == 3: print("기준 올림:", 기준올리기(a[1], a[2]))
    elif a[0] == "확인":
        d = 읽기()
        for p in a[1:]: print(("허용 " if 허용(p, d) or 밑작업인가(p) else "없음 ") + p)
    else: print(__doc__); sys.exit(2)
