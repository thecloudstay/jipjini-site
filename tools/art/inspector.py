# -*- coding: utf-8 -*-
r"""그림 검수 자동화 — 대표 컴퓨터가 직접 클로드에게 「기준 그림과 같은 인물인가, 손·얼굴은 정상인가」를 물어 통과·탈락을 가린다.

2026-11-30 대표: 울트라 요금제에 딸린 월 200달러 개발용 크레딧을 우리 작업에 쓰기로 함(대화창에서 한 장씩 보던 검수를 넘김).
열쇠는 D:\art_train\클로드_열쇠.txt 에서만 읽는다. 화면·기록·결과 파일 어디에도 찍지 않는다.
하루 상한(요청 수)을 코드에도 걸어 둔다(콘솔 지출 한도와 이중).

  python inspector.py <결과 폴더 이름> [모델]     예: python inspector.py 판28_큐원21몰아_평가용
"""
import base64, io, json, os, sys, time, urllib.request, urllib.error

ART = r"D:\art_train"
KEYFILE = os.path.join(ART, "클로드_열쇠.txt")
MODEL = "claude-haiku-5-5"
DAY_CAP = 400            # 하루 요청 상한
URL = "https://api.anthropic.com/v1/messages"

ASK = ("첫째 그림은 인물 기준 그림이고 둘째 그림은 검수할 그림입니다. 둘째 그림을 기준 그림과 대조해 아래 JSON 한 개만 답하세요(설명·코드 울타리 없이).\n"
       '{"같은인물": true/false, "얼굴": "같음/다름", "머리": "같음/다름", "옷": "같음/다름", "등신": "같음/다름", "그림체": "같음/다름", '
       '"손": "정상/이상/안보임", "판정": "통과/탈락", "이유": "한 문장"}\n'
       "판정 기준: 얼굴 생김새·머리 모양과 색·옷(니트 무늬와 색, 바지 색, 실내화)·머리와 몸의 비율·선 굵기와 색칠 방식이 기준 그림과 같아야 통과. "
       "자세·표정·소품·각도가 다른 것은 괜찮음. 손가락 수가 틀리거나 손이 뭉개졌으면 탈락. 하나라도 「다름」이나 「이상」이면 탈락.")

def _key():
    k = open(KEYFILE, encoding="utf-8-sig").read().strip()
    if not k: raise RuntimeError("열쇠 파일이 비어 있음")
    return k

def _img(path, side=768):
    from PIL import Image
    im = Image.open(path).convert("RGB"); im.thumbnail((side, side))
    b = io.BytesIO(); im.save(b, "JPEG", quality=85)
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}}

def _cap_ok():
    p = os.path.join(ART, "학습", "검수_하루사용.json"); day = time.strftime("%Y-%m-%d")
    try: d = json.load(open(p, encoding="utf-8"))
    except Exception: d = {}
    if d.get("날") != day: d = {"날": day, "요청": 0, "넣은토큰": 0, "나온토큰": 0}
    return p, d

def _qwen(ref, path):
    """12-13 위임 「인물대조」: 집 큐원이 카드 위일 때만 먼저 본다. → (단계, 큐원 판정 사전 또는 None, 위임표 줄, 기록 id)"""
    try:
        import sys as _s; _s.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "도구")); import 큐원4 as Q
        st, t = Q.단계("인물대조")
        if st == "끔" or not Q.빠른때(): return st, None, t, ""
        r = Q.묻기(ASK, 그림=[ref, path], json=True, 최대=600, 온도=0, 출처="inspector", 일종류="인물대조", 기다림=5, 시간=300, 그림변=768, 자세히=True)
        txt = r["답"]; a, b = txt.find("{"), txt.rfind("}")
        v = json.loads(txt[a:b + 1])
        return st, (v if v.get("판정") else None), t, r.get("id", "")
    except Exception:
        return "끔", None, {}, ""

def ask(ref, path, model=MODEL):
    st, qv, qt, qid = _qwen(ref, path)
    if st == "켬" and qv:
        import 큐원4 as Q
        if not Q.표본뽑기(qt): return dict(qv, 넣은토큰=0, 나온토큰=0, 판정자="큐원")
    v = _ask_claude(ref, path, model)
    if qv and v.get("판정") not in (None, "읽기실패"):
        import 큐원4 as Q
        Q.맞춤적기("인물대조", str(qv.get("판정")) == str(v.get("판정")), json.dumps(qv, ensure_ascii=False), json.dumps({k: v[k] for k in v if "토큰" not in k}, ensure_ascii=False), "inspector", qid)
    return v

def _ask_claude(ref, path, model=MODEL):
    p, d = _cap_ok()
    if d["요청"] >= DAY_CAP: raise RuntimeError("하루 상한에 닿음")
    # 2026-11-30: 최신 모델은 「생각」이 기본으로 켜져 있고 그 분량도 max_tokens 에 들어간다. 300 으로 잡았더니 답이 나오기 전에 끊겨 전부 읽기 실패였음.
    body = {"model": model, "max_tokens": 3000, "messages": [{"role": "user", "content": [_img(ref), _img(path), {"type": "text", "text": ASK}]}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"content-type": "application/json", "anthropic-version": "2023-06-01", "x-api-key": _key()})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=120).read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"요청 실패 {e.code}: " + e.read().decode("utf-8", "replace")[:300])   # 응답 글에는 열쇠가 없음
    u = r.get("usage") or {}
    d["요청"] += 1; d["넣은토큰"] += u.get("input_tokens", 0); d["나온토큰"] += u.get("output_tokens", 0)
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    txt = "".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text").strip()
    a, b = txt.find("{"), txt.rfind("}")
    try: v = json.loads(txt[a:b + 1])
    except Exception: v = {"판정": "읽기실패", "이유": txt[:200]}
    v["넣은토큰"], v["나온토큰"] = u.get("input_tokens", 0), u.get("output_tokens", 0)
    if r.get("stop_reason") == "max_tokens": v["끊김"] = True
    return v

def main(folder, model=MODEL):
    d = os.path.join(ART, "결과", folder, "완성")
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    if not os.path.exists(KEYFILE): print("열쇠 파일이 없음:", KEYFILE); return
    out = {}; t0 = time.time(); ti = to = 0
    for fn in sorted(os.listdir(d)):
        if not fn.lower().endswith(".png"): continue
        try: v = ask(ref, os.path.join(d, fn), model)
        except Exception as e: print("  검수 실패", fn, str(e)[:300], flush=True); break
        out[fn] = v; ti += v["넣은토큰"]; to += v["나온토큰"]
        print(f"  {v.get('판정')}  {fn}  — {v.get('이유', '')[:80]}", flush=True)
    rep = {"모델": model, "장수": len(out), "넣은토큰": ti, "나온토큰": to, "걸린초": round(time.time() - t0, 1), "결과": out}
    json.dump(rep, open(os.path.join(ART, "결과", folder, f"검수_{model}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  ── 검수 끝: {len(out)}장, 넣은 토큰 {ti}, 나온 토큰 {to}, {time.time() - t0:.0f}초", flush=True)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else MODEL)
