# -*- coding: utf-8 -*-
r"""자산 창고 확인 시험 — 소품 6종을 받아 3각도(또는 그림 3장) → 「가판」 덧칠 18장 (2026-12-01 대표 「아카이브 받아서 우리가 덧칠만, 90 레트로풍」)

  {"작업": "실행", "파일": "자산시험", "인자": ["전체"]}     ← 받기 → 깊이·윤곽 → 주문 → 그리기 → 모음표
  {"작업": "실행", "파일": "자산시험", "인자": ["준비만"]}   ← 그리기 없이 받기·깊이·윤곽·주문까지(그래픽 카드가 바쁠 때)
  {"작업": "실행", "파일": "자산시험", "인자": ["그리기"]}   ← 준비해 둔 주문으로 그리기·모음표만

소품 6종: 의자·화분·주전자·나무 = 폴리헤이븐 입체(CC0) 정면·비스듬·옆 / 강아지·자전거 = 폴리헤이븐에 입체가 없어 오픈버스 그림(CC0·공공영역) 3장.
창 없이 돈다(미술팀 요청 처리기 「실행」). 기록은 요청 처리기가 D:\art_train\요청\기록\<요청이름>.txt 에 남기고,
이 시험의 단계별 시간은 D:\art_train\결과\자산시험\시간기록.jsonl. 잠금: D:\art_train\자산창고\.자산시험.lock
"""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import asset_fetch as AF
import asset3d as A3

ART = AF.ART
RN = "자산시험"
COND = os.path.join(ART, "입체", RN)
OUT = os.path.join(ART, "결과", RN)
TIMES = os.path.join(OUT, "시간기록.jsonl")
# (키, 이름, 창고, 찾는 말, 갈래, 그림 지시어, 동물)
ITEMS = [
    ("chair", "의자", "polyhaven", "wooden chair", "생활", "a wooden chair", False),
    ("plant", "화분", "polyhaven", "potted plant", "자연", "a potted plant in a clay pot", False),
    ("kettle", "주전자", "polyhaven", "kettle", "생활", "an old electric kettle", False),
    ("tree", "나무", "polyhaven", "tree", "자연", "a single small tree", False),
    ("dog", "강아지", "openverse", "dog", "동물", "dog, puppy, small mixed-breed dog, cream fur with light brown patches, floppy ears", True),
    ("bicycle", "자전거", "openverse", "bicycle", "탈것", "an old city bicycle with a front basket", False),
]

def tlog(**k):
    os.makedirs(OUT, exist_ok=True)
    with open(TIMES, "a", encoding="utf-8") as f: f.write(json.dumps(dict(k, 때=time.strftime("%H:%M:%S")), ensure_ascii=False) + "\n")

def prepare():
    orders = []; seed = 41000
    for key, ko, store, q, g, what, animal in ITEMS:
        t = time.time()
        try:
            n = 1 if store == "polyhaven" else 3
            recs = AF.fetch(store, q, n, group=g, works=("공통", "확인시험"), max_faces=400000 if store == "polyhaven" else None)
        except Exception as e:
            print("  받기 실패", ko, repr(e)[:200], flush=True); recs = []
        tlog(단계="받기", 소품=ko, 건수=len(recs), 초=round(time.time() - t, 1))
        if not recs: print(f"  {ko}: 받은 자산 없음 — 건너뜀", flush=True); continue
        if store == "polyhaven":
            r = recs[0]; mf = AF.main_file(r); t = time.time()
            try: v = A3.views(mf, os.path.join(COND, key), 1024)
            except Exception as e: print("  입체 굽기 실패", ko, repr(e)[:200], flush=True); continue
            tlog(단계="깊이윤곽", 소품=ko, 자산=r["id"], 면수=v["면수"], 초=v["걸린초"])
            print(f"  {ko}: {r['id']} 면 {v['면수']} · 크기 {v['크기m']}m · 3각도 {v['걸린초']}초", flush=True)
            for a in v["각도"]:
                seed += 1
                orders.append(dict(A3.order_3d(f"자산-{key}-{a['각도']}", what, a["지시어각도"], a["깊이"], a["윤곽"], seed, animal),
                                   자산=[r["창고"], r["id"]], 자산조건=r["이용조건"]))
            AF.mark_used(r["창고"], r["id"], RN, "깊이·윤곽(형태만)")
        else:
            for i, r in enumerate(recs[:3]):
                t = time.time()
                try: b, e = A3.outline2d(AF.main_file(r), os.path.join(COND, f"{key}{i + 1}"), 1024)
                except Exception as ex: print("  그림 윤곽 실패", ko, repr(ex)[:200], flush=True); continue
                tlog(단계="윤곽2d", 소품=ko, 자산=r["id"], 초=round(time.time() - t, 2))
                seed += 1
                orders.append(dict(A3.order_2d(f"자산-{key}-{i + 1}", what, b, e, seed, 0.7, animal), 자산=[r["창고"], r["id"]], 자산조건=r["이용조건"]))
                AF.mark_used(r["창고"], r["id"], RN, "밑그림 덧칠 0.7 + 윤곽")
    os.makedirs(os.path.join(ART, "주문"), exist_ok=True)
    json.dump({"회차": RN, "설명": "자산 창고 확인 시험 — 받은 자산의 깊이·윤곽(입체) 또는 밑그림·윤곽(그림)에 가판 덧칠", "주문": orders},
              open(os.path.join(ART, "주문", RN + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"주문 {len(orders)}건 → 주문\\{RN}.json", flush=True)
    return orders

def draw():
    import painter
    t = time.time(); n = painter.paint(RN, "완성"); tlog(단계="그리기", 장=n, 초=round(time.time() - t, 1))
    sheet()

def sheet(cell=256):
    """줄마다 소품 한 각도: 조건(음영 또는 밑그림) · 윤곽 · 결과."""
    from PIL import Image
    try: orders = json.load(open(os.path.join(ART, "주문", RN + ".json"), encoding="utf-8"))["주문"]
    except Exception: return
    rows = []
    for o in orders:
        res = os.path.join(OUT, "완성", o["id"] + ".png")
        left = o.get("_인형색") or (o.get("깊이") or {}).get("그림", "").replace("_깊이.png", "_음영.png")
        rows.append((left, (o.get("윤곽") or {}).get("그림"), res))
    im = Image.new("RGB", (cell * 3, cell * len(rows)), "white")
    for i, row in enumerate(rows):
        for j, p in enumerate(row):
            if p and os.path.exists(p): im.paste(Image.open(p).convert("RGB").resize((cell, cell)), (j * cell, i * cell))
    os.makedirs(OUT, exist_ok=True); im.save(os.path.join(OUT, "자산시험_모음.jpg"), quality=90)
    print("모음표", os.path.join(OUT, "자산시험_모음.jpg"), flush=True)

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "전체"
    lk = os.path.join(ART, "자산창고", ".자산시험.lock"); os.makedirs(os.path.dirname(lk), exist_ok=True)
    if os.path.exists(lk) and time.time() - os.path.getmtime(lk) > 7200: os.remove(lk)
    try: fd = os.open(lk, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except FileExistsError: print("이미 도는 중(잠금)", lk); sys.exit(0)
    try:
        print("=== 자산시험", mode, time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)
        if mode in ("전체", "준비만"):
            if not (AF.self_test() and A3.self_test()): print("자체 검사 실패 — 멈춤", flush=True); sys.exit(1)
            prepare()
        if mode in ("전체", "그리기"): draw()
        print("=== 끝", time.strftime("%Y-%m-%d %H:%M:%S"), flush=True)
    finally:
        try: os.remove(lk)
        except Exception: pass
