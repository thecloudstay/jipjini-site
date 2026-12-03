# -*- coding: utf-8 -*-
r"""등신 선별 상시 감시(2026-12-03 곁자원채우기 — 감독 눈검사 부담 줄이기).

결과\ 아래에 새 배우 층 그림이 생기면 등신선별.py(머리 찾기 onnx, 처리 장치 1줄)로 재고, 옆의 <이름>_인물자리.png(인형 자리 가면)가
있으면 크기·자리도 견준다. 그림은 옮기지 않고 판정 파일만 쓴다.

  pythonw 등신선별감시.py [--처음부터시간 24]     ← 20초마다 돎. 시작할 때 최근 N시간 그림도 한 번 잼(기본 24)
  python  등신선별감시.py --한번                   ← 한 바퀴만
대상: 결과\**\*_배우*.png 중 <이름>_흰바탕.png(있으면 그것만), 흰바탕 짝이 없으면 테두리가 흰 원본. _인물자리·_자·_눈금 은 뺌.
낸 것(D:\art_train\기록\SDK작업\곁자원채우기\): 선별판정.jsonl(그림마다 한 줄) · 선별_탈락목록.json(탈락 확실·크기 탈락만, 덮어씀)
       · 등신선별감시_살아있음.txt(바퀴마다 시각)
멈춤: 같은 폴더에 「선별감시멈춤」 파일. 처리 장치 유휴 우선순위로 띄울 것.
크기 판정(인형 자리와): 사람 덩어리 전체 높이 ÷ 인형 자리 높이 가 0.80~1.25 밖이면 「크기 탈락」, 가운데가 그림 폭의 15% 넘게 어긋나면 「자리 탈락」.
"""
import glob, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
import 등신선별 as D

ART = r"D:\art_train"; RES = os.path.join(ART, "결과"); OUT = os.path.join(ART, "기록", "SDK작업", "곁자원채우기")
JL = os.path.join(OUT, "선별판정.jsonl"); FAIL = os.path.join(OUT, "선별_탈락목록.json")
ALIVE = os.path.join(OUT, "등신선별감시_살아있음.txt"); STOP = os.path.join(OUT, "선별감시멈춤")
SKIP = ("_인물자리.png", "_자.png", "_눈금.png", "_인형_자.png", "_가면.png", "_마스크.png")
크기범위 = (0.80, 1.25); 자리어긋남 = 0.15


def session1():
    import onnxruntime as ort
    o = ort.SessionOptions(); o.log_severity_level = 3; o.intra_op_num_threads = 1; o.inter_op_num_threads = 1
    D._세션 = ort.InferenceSession(os.path.join(D.모델폴더, "model.onnx"), o, providers=["CPUExecutionProvider"])


def targets(since):
    r = []
    for p in glob.iglob(os.path.join(RES, "**", "*_배우*.png"), recursive=True):
        b = os.path.basename(p)
        if b.endswith(SKIP): continue
        try: m = os.path.getmtime(p)
        except OSError: continue
        if m < since or time.time() - m < 8: continue   # 쓰는 중일 수 있음 → 다음 바퀴
        if not b.endswith("_흰바탕.png") and os.path.exists(p[:-4] + "_흰바탕.png"): continue
        r.append((m, p))
    return [p for _, p in sorted(r)]


def white_border(p):
    a = np.asarray(Image.open(p).convert("L")); e = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    return float((e > 235).mean()) > 0.8


def size_check(p, r):
    base = p[:-len("_흰바탕.png")] if p.endswith("_흰바탕.png") else p[:-4]
    mp = base + "_인물자리.png"
    if not os.path.exists(mp) or not r.get("사람"): return None
    m = np.asarray(Image.open(mp).convert("L")) > 127
    if m.mean() > 0.5: m = ~m                       # 적은 쪽이 인형 자리
    if m.sum() < 50: return None
    ys, xs = np.where(m); dy0, dy1, dx0, dx1 = ys.min(), ys.max(), xs.min(), xs.max()
    bl = [s.get("덩어리") for s in r["사람"] if s.get("덩어리")]
    if not bl: return None
    fy0 = min(b["위"] for b in bl); fy1 = max(b["아래"] for b in bl); fx0 = min(b["왼"] for b in bl); fx1 = max(b["오른"] for b in bl)
    W = m.shape[1]; hr = (fy1 - fy0 + 1) / max(1, dy1 - dy0 + 1); off = abs((fx0 + fx1) / 2 - (dx0 + dx1) / 2) / W
    why = []
    if not (크기범위[0] <= hr <= 크기범위[1]): why.append(f"크기 탈락: 사람 높이 ÷ 인형 자리 높이 {hr:.2f}")
    if off > 자리어긋남: why.append(f"자리 탈락: 가운데 어긋남 그림 폭의 {off:.0%}")
    return {"높이비": round(hr, 3), "가운데어긋남": round(off, 3), "인형상자": [int(dy0), int(dy1), int(dx0), int(dx1)],
            "사람상자": [int(fy0), int(fy1), int(fx0), int(fx1)], "까닭": why}


def judge(p):
    if not p.endswith("_흰바탕.png") and not white_border(p):
        return {"파일": p, "판정": "건너뜀", "까닭": ["바탕이 흰색 아님(합성본)"]}
    r = D.판정(p)
    try: sc = size_check(p, r)
    except Exception as e: sc = {"까닭": [], "오류": repr(e)[:120]}
    out = {"파일": p, "등신판정": r.get("판정"), "등신까닭": r.get("까닭"), "초": r.get("초"),
           "사람": [{k: s.get(k) for k in ("번호", "등신", "어깨비", "잘림", "앉음의심", "판정")} for s in r.get("사람", [])]}
    if sc: out["크기"] = sc
    bad = (r.get("판정") == "탈락 확실") or bool(sc and sc.get("까닭"))
    out["판정"] = "탈락" if bad else ("통과 후보" if r.get("판정") == "통과 후보" else "모름")
    return out


def seen_set():
    s = set()
    if os.path.exists(JL):
        for ln in open(JL, encoding="utf-8"):
            try: j = json.loads(ln); s.add((j["파일"], j.get("mtime")))
            except Exception: pass
    return s


def write_fail():
    last = {}
    for ln in open(JL, encoding="utf-8"):
        try: j = json.loads(ln); last[j["파일"]] = j
        except Exception: pass
    bad = [{"파일": k, "까닭": (v.get("등신까닭") or []) + ((v.get("크기") or {}).get("까닭") or []), "때": v.get("때")} for k, v in last.items() if v.get("판정") == "탈락"]
    tmp = FAIL + ".tmp"
    json.dump({"갱신": time.strftime("%Y-%m-%d %H:%M:%S"), "잰수": len(last), "탈락수": len(bad), "탈락": bad}, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, FAIL)


def round_(since, seen):
    n = 0
    for p in targets(since):
        mt = round(os.path.getmtime(p), 1)
        if (p, mt) in seen: continue
        try: j = judge(p)
        except Exception as e: j = {"파일": p, "판정": "모름", "까닭": ["오류: " + repr(e)[:150]]}
        j["mtime"] = mt; j["때"] = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(JL, "a", encoding="utf-8") as f: f.write(json.dumps(j, ensure_ascii=False) + "\n")
        seen.add((p, mt)); n += 1
    if n: write_fail()
    return n


def main():
    os.makedirs(OUT, exist_ok=True); session1()
    hrs = 24.0
    if "--처음부터시간" in sys.argv: hrs = float(sys.argv[sys.argv.index("--처음부터시간") + 1])
    since = time.time() - hrs * 3600; seen = seen_set()
    if "--한번" in sys.argv: print(round_(since, seen)); return
    while not os.path.exists(STOP):
        n = round_(since, seen)
        open(ALIVE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M:%S") + f" 새로 잰 것 {n}\n")
        time.sleep(20)


if __name__ == "__main__":
    main()
