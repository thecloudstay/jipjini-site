r"""큐원4 공용 연결부 — 애니·집지니 도구가 모두 이것 하나로 집 큐원(127.0.0.1:8391)을 부른다.

    import sys; sys.path.insert(0, r"F:\llm\qwen4"); import 큐원
    답 = 큐원.묻기("…", 그림=[경로], json=True, 일종류="눈검사", 출처="비전검사")
    답 = 큐원.올라마대신("qwen2.5:14b-instruct", 글, 그림=None, json=False)   # 큐원 → 안 되면 올라마 그대로
    답 = 큐원.파일읽어묻기([r"D:\…\*.json"], "실패 원인 줄만 뽑아라")          # 파일은 큐원만 읽는다

큐원이 쉬는 중(그림 줄이 메모리를 씀)·안 뜸·시간 넘김이면 큐원없음 을 던진다. 올라마대신() 은 그때 옛 올라마로 돌아간다.
기록: F:\llm\logs\묻기.jsonl (출처 칸으로 어느 도구가 물었는지 남음)
"""
import base64, glob, io, json, os, time, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
LOGD = r"F:\llm\logs"
ASKLOG = os.path.join(LOGD, "묻기.jsonl")
STATE = os.path.join(LOGD, "서버지기_상태.json")
OLLAMA = "http://127.0.0.1:11434/api/generate"
조각글자 = 12000          # 파일 읽기 한 조각(글자) — 16k 글 길이 안에 물음·답 자리를 남김


class 큐원없음(RuntimeError):
    pass


def _j(p, d=None):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return d


def 입구():
    return int((_j(os.path.join(HERE, "설정.json"), {}) or {}).get("입구", 8391))


def 상태():
    return _j(STATE, {}) or {}


def _건강():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{입구()}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def 살아있나(기다림=0):
    t = time.time()
    while True:
        if 상태().get("모드") == "쉼":
            return False
        if _건강():
            return True
        if time.time() - t >= 기다림:
            return False
        time.sleep(3)


def 빠른때():
    """큐원이 카드 위에 있나(카드·전용). 그림 줄 안에서 부르는 도구는 이때만 큐원을 쓴다 — 처리 장치 모드면 컷마다 몇 분 늘어 3060 을 기다리게 함."""
    return 상태().get("모드") in ("카드", "전용") and _건강()


# ───────── 위임 단계(일나누기_규칙.md 4절) ─────────
위임표 = os.path.join(HERE, "위임표.json")
CHECKLOG = os.path.join(LOGD, "맞춤대장.jsonl")


def 단계(일종류):
    """「끔」 / 「그림자」(둘 다 풀고 클로드 답을 씀, 맞춤 기록) / 「켬」(큐원 답을 씀, 표본만 클로드).
    그림자에서 최근 「최소」 건의 맞는 비율이 문턱 이상이면 켬, 켬에서 최근 표본 비율이 문턱 밑이면 그림자로 저절로 바뀐다."""
    t = (_j(위임표, {}) or {}).get(일종류) or {"단계": "그림자", "문턱": 0.9, "최소": 20, "표본": 0.1}
    s = t.get("단계", "그림자")
    if s == "끔":
        return "끔", t
    rs = []
    try:
        with open(CHECKLOG, encoding="utf-8") as f:
            for ln in f:
                j = _loads(ln.encode() if isinstance(ln, str) else ln)
                if j.get("일종류") == 일종류:
                    rs.append(bool(j.get("맞음")))
    except FileNotFoundError:
        pass
    최근 = rs[-int(t.get("최소", 20)):]
    비율 = sum(최근) / len(최근) if 최근 else 0
    if s == "그림자" and len(최근) >= int(t.get("최소", 20)) and 비율 >= float(t.get("문턱", 0.9)):
        s = "켬"
    if s == "켬" and len(최근) >= 5 and 비율 < float(t.get("문턱", 0.9)):
        s = "그림자"
    return s, dict(t, 최근건수=len(최근), 최근비율=round(비율, 3))


def 맞춤적기(일종류, 맞음, 큐원답="", 클로드답="", 출처="", id=""):
    try:
        with open(CHECKLOG, "a", encoding="utf-8") as f:
            f.write(_dumps({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "id": id, "일종류": 일종류, "맞음": bool(맞음),
                            "큐원답": str(큐원답)[:1500], "클로드답": str(클로드답)[:1500], "출처": 출처}).decode() + "\n")
    except Exception:
        pass


def 표본뽑기(t):
    import random
    return random.random() < float(t.get("표본", 0.1))


def 그림주소(p, 변=1024):
    from PIL import Image
    im = Image.open(p); im = im.convert("RGB") if im.mode != "RGB" else im
    s = 변 / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


def _기록(j):
    try:
        os.makedirs(LOGD, exist_ok=True)
        with open(ASKLOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(j, ensure_ascii=False) + "\n")
    except Exception:
        pass


def 묻기(글, 그림=None, 체계=None, json=False, 최대=600, 온도=0.3, 기다림=90, 시간=900, 일종류="기타", 출처="", 생각=False,
       그림변=1024, 자세히=False):
    """큐원 답 글(자세히=True 면 기록 사전). 못 하면 큐원없음."""
    if not 살아있나(기다림):
        raise 큐원없음(f"집 큐원 없음({상태().get('모드')} {상태().get('까닭', '')})")
    그림 = [x for x in (그림 or []) if x]
    if 그림:
        content = [{"type": "text", "text": 글}] + [{"type": "image_url", "image_url": {"url": x if str(x).startswith("data:") else 그림주소(x, 그림변)}} for x in 그림]
    else:
        content = 글
    msgs = ([{"role": "system", "content": 체계}] if 체계 else []) + [{"role": "user", "content": content}]
    body = {"messages": msgs, "max_tokens": int(최대), "temperature": float(온도), "top_p": 0.8, "top_k": 20, "min_p": 0.0,
            "stream": False, "chat_template_kwargs": {"enable_thinking": bool(생각)}}
    if json:
        body["response_format"] = {"type": "json_object"}
    t0 = time.time()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{입구()}/v1/chat/completions", data=_dumps(body),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=시간) as r:
            d = _loads(r.read())
    except Exception as e:
        raise 큐원없음(f"집 큐원 부르기 실패: {type(e).__name__}: {e}")
    ch = d["choices"][0]; tm = d.get("timings") or {}; us = d.get("usage") or {}; st = 상태()
    rec = {"id": uuid.uuid4().hex[:10], "때": time.strftime("%Y-%m-%d %H:%M:%S"), "일종류": 일종류, "출처": 출처,
           "모드": st.get("모드"), "모델": st.get("모델"), "그림": [x for x in 그림 if not str(x).startswith("data:")],
           "물음": 글[:2000], "답": ch["message"].get("content") or "", "입력토막": us.get("prompt_tokens"),
           "출력토막": us.get("completion_tokens"), "입력초당": round(tm.get("prompt_per_second") or 0, 1),
           "출력초당": round(tm.get("predicted_per_second") or 0, 1), "총초": round(time.time() - t0, 1),
           "끝사유": ch.get("finish_reason")}
    _기록(rec)
    return rec if 자세히 else rec["답"]


def _dumps(o):
    import json as J
    return J.dumps(o, ensure_ascii=False).encode("utf-8")


def _loads(b):
    import json as J
    return J.loads(b)


def 올라마대신(모델, 글, 그림=None, json=False, 최대=600, 온도=0.2, 출처="", 일종류="기타", 시간=300, 옵션=None):
    """옛 올라마 /api/generate 자리를 바꾸는 한 줄. 큐원 먼저, 안 되면 올라마(같은 모델 이름)로."""
    try:
        return 묻기(글, 그림=그림, json=json, 최대=최대, 온도=온도, 출처=출처, 일종류=일종류, 기다림=20, 시간=시간)
    except 큐원없음:
        pass
    imgs = []
    for x in 그림 or []:
        imgs.append(x.split(",", 1)[1] if str(x).startswith("data:") else base64.b64encode(open(x, "rb").read()).decode())
    body = {"model": 모델, "prompt": 글, "stream": False, "options": dict({"temperature": 온도, "num_predict": 최대}, **(옵션 or {}))}
    if imgs:
        body["images"] = imgs
    if json:
        body["format"] = "json"
    req = urllib.request.Request(OLLAMA, data=_dumps(body), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=시간) as r:
        return _loads(r.read()).get("response", "")


def _파일들(경로들):
    out = []
    for p in 경로들:
        out += sorted(glob.glob(p, recursive=True)) if any(c in p for c in "*?[") else [p]
    return [p for p in dict.fromkeys(out) if os.path.isfile(p)]


def _읽기(p):
    for enc in ("utf-8-sig", "cp949"):
        try:
            with open(p, encoding=enc) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except OSError as e:
            return f"(못 읽음: {e})"
    return "(글 파일 아님)"


def 파일읽어묻기(경로들, 물음, 최대=800, 출처="", 일종류="요약", 끝줄만=0, 알림=None):
    """파일을 큐원이 직접 읽고 답한다(파일 내용은 부른 쪽 클로드에게 안 감). 크면 조각마다 발췌 → 마지막에 합침."""
    fs = _파일들(경로들)
    if not fs:
        raise 큐원없음(f"파일이 없음: {경로들}")
    덩이, 지금 = [], ""
    for p in fs:
        s = _읽기(p)
        if 끝줄만:
            s = "\n".join(s.splitlines()[-끝줄만:])
        s = f"\n=== 파일 {p} ===\n{s}"
        while s:
            자리 = 조각글자 - len(지금)
            지금 += s[:자리]; s = s[자리:]
            if len(지금) >= 조각글자:
                덩이.append(지금); 지금 = ""
    if 지금:
        덩이.append(지금)
    if len(덩이) > 40:
        raise 큐원없음(f"너무 큼: {len(덩이)}조각({len(fs)}파일). 끝줄만=… 이나 더 좁은 경로로")
    if len(덩이) == 1:
        return 묻기(f"아래 파일 내용을 읽고 물음에 답하라.\n물음: {물음}\n{덩이[0]}", 최대=최대, 출처=출처, 일종류=일종류)
    발췌 = []
    for i, d in enumerate(덩이, 1):
        if 알림:
            알림(f"조각 {i}/{len(덩이)}")
        a = 묻기(f"아래는 여러 조각 가운데 {i}번째다. 물음에 쓸모 있는 사실만 파일 이름과 함께 짧게 뽑아라. 없으면 「없음」.\n물음: {물음}\n{d}",
               최대=400, 출처=출처, 일종류=일종류)
        if a.strip() and a.strip() != "없음":
            발췌.append(f"[조각 {i}] {a.strip()}")
    return 묻기(f"여러 조각에서 뽑은 발췌다. 이것만으로 물음에 답하라.\n물음: {물음}\n\n" + "\n".join(발췌)[:조각글자],
              최대=최대, 출처=출처, 일종류=일종류)
