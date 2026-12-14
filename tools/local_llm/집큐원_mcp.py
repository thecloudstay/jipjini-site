r"""집 큐원 MCP — 클로드 코드에 「집 큐원에게 묻기」 도구를 붙인다(stdio, 표준 라이브러리 + Pillow).

도구
  ask_home_qwen      글(+그림 파일 경로)을 넘기면 큐원4 답을 돌려준다. 그림은 긴 변 1024 로 줄여 보낸다.
  home_qwen_check    클로드가 같은 일감을 직접 풀어 본 답을 적으면 맞음/틀림을 대장에 쌓고 일종류별 맞는 비율을 돌려준다.
  home_qwen_status   서버지기 상태(모드·카드·속도)와 일종류별 맞는 비율.
구현 참고: houtini-lm(Apache-2.0) 의 「한 번에 하나씩·짧게 끊기·끝에 속도 꼬리말」 방식만 빌림, 코드는 새로 씀.
기록: F:\llm\logs\묻기.jsonl(묻고 답한 것) · 맞춤대장.jsonl(클로드 대조)
등록: claude mcp add -s user home-qwen -- <python.exe> -I F:\llm\qwen4\집큐원_mcp.py
"""
import base64, io, json, os, sys, threading, time, urllib.request, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)          # -I 로 띄워도 큐원.py 를 찾게
LOGD = r"F:\llm\logs"
ASKLOG = os.path.join(LOGD, "묻기.jsonl")
CHECKLOG = os.path.join(LOGD, "맞춤대장.jsonl")
STATE = os.path.join(LOGD, "서버지기_상태.json")
VERSION = "1.0.0"
OUT_LOCK = threading.Lock()
일종류들 = ["눈검사", "채점", "컷지시문", "견적대조", "요약", "기타"]


def jread(p, d=None):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return d


def port():
    return int((jread(os.path.join(HERE, "설정.json"), {}) or {}).get("입구", 8391))


def append(p, j):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(j, ensure_ascii=False) + "\n")


def send(msg):
    b = (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")
    with OUT_LOCK:
        sys.stdout.buffer.write(b); sys.stdout.buffer.flush()


def healthy(p):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{p}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def 그림주소(path, side=1024):
    from PIL import Image
    im = Image.open(path)
    im = im.convert("RGB") if im.mode != "RGB" else im
    s = side / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def 묻기(a, progress=None):
    p = port(); t0 = time.time()
    st = jread(STATE, {}) or {}
    if st.get("모드") == "쉼":
        raise RuntimeError(f"집 큐원은 지금 쉬는 중({st.get('까닭')}). 그림 줄이 메모리를 쓰고 있어 비켜 줌 — 이 일은 클로드가 직접 하라.")
    while not healthy(p):                      # 서버지기가 자리를 바꾸는 중일 수 있다
        if time.time() - t0 > 240:
            raise RuntimeError("집 큐원 서버가 4분 안에 안 떴다(F:\\llm\\logs\\서버지기.log 확인). 이 일은 클로드가 직접 하라.")
        if progress: progress("서버 기다리는 중")
        time.sleep(3)
    content = [{"type": "text", "text": a["prompt"]}]
    imgs = [x for x in (a.get("images") or []) if x]
    for x in imgs:
        if not os.path.isfile(x):
            raise RuntimeError(f"그림 파일이 없음: {x}")
        content.append({"type": "image_url", "image_url": {"url": 그림주소(x, int(a.get("image_side") or 1024))}})
    msgs = ([{"role": "system", "content": a["system"]}] if a.get("system") else []) + \
           [{"role": "user", "content": content if imgs else a["prompt"]}]
    body = {"messages": msgs, "max_tokens": int(a.get("max_tokens") or 700), "temperature": float(a.get("temperature", 0.3)),
            "top_p": 0.8, "top_k": 20, "min_p": 0.0, "stream": False,
            "chat_template_kwargs": {"enable_thinking": bool(a.get("think", False))}}
    if a.get("json"):
        body["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(f"http://127.0.0.1:{p}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    done = threading.Event()
    if progress:
        def tick():
            while not done.wait(10):
                progress(f"큐원 푸는 중 {int(time.time() - t0)}초")
        threading.Thread(target=tick, daemon=True).start()
    try:
        with urllib.request.urlopen(req, timeout=1200) as r:
            d = json.load(r)
    finally:
        done.set()
    msg = d["choices"][0]["message"]; tm = d.get("timings") or {}; us = d.get("usage") or {}
    st = jread(STATE, {}) or {}
    rec = {"id": uuid.uuid4().hex[:10], "때": time.strftime("%Y-%m-%d %H:%M:%S"), "일종류": a.get("task_type") or "기타",
           "모드": st.get("모드"), "모델": st.get("모델"), "그림": imgs, "물음": a["prompt"][:4000], "답": msg.get("content") or "",
           "입력토막": us.get("prompt_tokens"), "출력토막": us.get("completion_tokens"),
           "입력초당": round(tm.get("prompt_per_second") or 0, 1), "출력초당": round(tm.get("predicted_per_second") or 0, 1),
           "총초": round(time.time() - t0, 1), "끝사유": d["choices"][0].get("finish_reason")}
    append(ASKLOG, rec)
    return rec


def 대조(a):
    rec = None
    try:
        with open(ASKLOG, encoding="utf-8") as f:
            for ln in f:
                if f'"id": "{a["id"]}"' in ln:
                    rec = json.loads(ln)
    except FileNotFoundError:
        pass
    if not rec:
        raise RuntimeError(f"묻기 기록에 id {a['id']} 가 없음")
    append(CHECKLOG, {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "id": a["id"], "일종류": a.get("task_type") or rec["일종류"],
                      "맞음": bool(a["agree"]), "클로드답": a.get("claude_answer", "")[:2000], "큐원답": rec["답"][:2000],
                      "까닭": a.get("note", "")})
    return 비율()


def 비율():
    t = {}
    try:
        with open(CHECKLOG, encoding="utf-8") as f:
            for ln in f:
                j = json.loads(ln); k = j.get("일종류", "기타"); v = t.setdefault(k, [0, 0])
                v[0] += 1 if j.get("맞음") else 0; v[1] += 1
    except FileNotFoundError:
        pass
    return {k: {"맞음": m, "건수": n, "비율": round(m / n, 3) if n else None} for k, (m, n) in t.items()}


TOOLS = [
    {"name": "ask_home_qwen",
     "description": "집 큐원에게 묻기 — 집 컴퓨터의 Qwen4-35B-A3B(로컬, 토큰 비용 0)에게 글과 그림을 넘겨 답을 받는다. "
                    "1차 거르기용: 눈검사(머리 모양·시선·좌우 다리 교대), 채점, 컷 지시문 초안, 견적 숫자 대조, 요약. "
                    "답은 초안·1차 판정이다 — 최종 판단은 클로드가 한다(F:\\llm\\qwen4\\일나누기_규칙.md). "
                    "느리다(처리 장치 모드 초당 약 8~10토막, 카드 모드 더 빠름): 한 번에 한 일, 답은 짧게 시켜라. "
                    "끝에 붙는 [집큐원 id=…] 의 id 로 home_qwen_check 에 대조 결과를 남길 수 있다.",
     "inputSchema": {"type": "object", "properties": {
         "prompt": {"type": "string", "description": "물음(한국어 가능). 답의 형식·길이를 꼭 정해 줄 것"},
         "images": {"type": "array", "items": {"type": "string"}, "description": "그림 파일 절대 경로(선택, 여러 장 가능)"},
         "system": {"type": "string", "description": "역할 지시(선택)"},
         "task_type": {"type": "string", "enum": 일종류들, "description": "일종류 — 맞는 비율을 종류별로 잰다"},
         "max_tokens": {"type": "integer", "default": 700},
         "json": {"type": "boolean", "default": False, "description": "참이면 JSON 객체로만 답하게 함"},
         "think": {"type": "boolean", "default": False, "description": "생각하기 켬(느려짐)"},
         "image_side": {"type": "integer", "default": 1024, "description": "그림 긴 변 픽셀"}},
         "required": ["prompt"]}},
    {"name": "ask_home_qwen_files",
     "description": "집 큐원이 파일을 직접 읽고 답하기 — 파일 내용은 클로드에게 오지 않는다(토큰 절약). "
                    "긴 기록·로그·JSON·코드·문서를 훑어 「원인 줄만」 「○○ 쓰는 곳 찾기」 「요약」 「숫자 뽑기」할 때 먼저 쓴다. "
                    "경로는 절대 경로, * ** 글롭 가능. 크면 조각마다 발췌 후 합친다(카드 모드 조각당 약 30초, 처리 장치 모드 약 4분). "
                    "답이 판단에 쓰일 만큼 중요하면 근거 줄만 클로드가 직접 다시 열어 확인한다.",
     "inputSchema": {"type": "object", "properties": {
         "paths": {"type": "array", "items": {"type": "string"}, "description": "파일 경로·글롭"},
         "question": {"type": "string", "description": "물음과 답 형식"},
         "tail_lines": {"type": "integer", "default": 0, "description": "0 이 아니면 파일마다 끝 N 줄만(긴 로그)"},
         "max_tokens": {"type": "integer", "default": 800},
         "task_type": {"type": "string", "enum": 일종류들}},
         "required": ["paths", "question"]}},
    {"name": "home_qwen_check",
     "description": "자체 검증 — 클로드가 같은 일감을 직접 풀어 본 결과를 적는다. 큐원 답(id)과 맞으면 agree=true. "
                    "일종류별 맞는 비율을 돌려준다. 비율이 문턱 밑이면 그 일종류는 다시 클로드가 직접 한다.",
     "inputSchema": {"type": "object", "properties": {
         "id": {"type": "string"}, "agree": {"type": "boolean"}, "claude_answer": {"type": "string"},
         "task_type": {"type": "string", "enum": 일종류들}, "note": {"type": "string"}}, "required": ["id", "agree"]}},
    {"name": "home_qwen_status",
     "description": "집 큐원 상태 — 서버 모드(카드·처리 장치·쉼), 최근 속도, 일종류별 맞는 비율.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def 상태():
    return jread(STATE, {}) or {}


def 상태글():
    st = jread(STATE, {}) or {}
    last = []
    try:
        with open(ASKLOG, encoding="utf-8") as f:
            last = [json.loads(x) for x in f.readlines()[-5:]]
    except FileNotFoundError:
        pass
    return json.dumps({"서버지기": st, "건강": healthy(port()),
                       "최근": [{k: r.get(k) for k in ("때", "일종류", "모드", "출력초당", "입력초당", "총초")} for r in last],
                       "맞는비율": 비율()}, ensure_ascii=False, indent=1)


def call(name, a, prog):
    if name == "ask_home_qwen":
        r = 묻기(a, prog)
        tail = (f"\n\n[집큐원 id={r['id']} · {r['모드']} · {r['모델']} · 입력 {r['입력토막']}토막 {r['입력초당']}/초 · "
                f"출력 {r['출력토막']}토막 {r['출력초당']}/초 · {r['총초']}초{' · 길이 끊김' if r['끝사유'] == 'length' else ''}]")
        return r["답"] + tail
    if name == "ask_home_qwen_files":
        import 큐원
        t = time.time()
        r = 큐원.파일읽어묻기(a["paths"], a["question"], 최대=int(a.get("max_tokens") or 800), 출처="MCP 파일",
                         일종류=a.get("task_type") or "요약", 끝줄만=int(a.get("tail_lines") or 0), 알림=prog)
        return r + f"\n\n[집큐원 파일읽기 · {상태().get('모드')} · {round(time.time() - t, 1)}초]"
    if name == "home_qwen_check":
        return json.dumps(대조(a), ensure_ascii=False)
    if name == "home_qwen_status":
        return 상태글()
    raise RuntimeError(f"모르는 도구 {name}")


def handle(m):
    mid, meth, pa = m.get("id"), m.get("method"), m.get("params") or {}
    if meth == "initialize":
        return {"protocolVersion": pa.get("protocolVersion") or "2025-06-18",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "home-qwen", "version": VERSION},
                "instructions": "집 컴퓨터의 큐원4 하위 작업자. 1차 거르기·초안만 맡기고 최종 판단은 클로드가 한다. 규칙: F:\\llm\\qwen4\\일나누기_규칙.md"}
    if meth == "ping":
        return {}
    if meth == "tools/list":
        return {"tools": TOOLS}
    if meth == "tools/call":
        tok = (pa.get("_meta") or {}).get("progressToken")
        n = [0]

        def prog(msg):
            if tok is None:
                return
            n[0] += 1
            send({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progressToken": tok, "progress": n[0], "message": msg}})
        try:
            return {"content": [{"type": "text", "text": call(pa.get("name"), pa.get("arguments") or {}, prog)}], "isError": False}
        except Exception as e:
            return {"content": [{"type": "text", "text": f"집 큐원 오류: {type(e).__name__}: {e}"}], "isError": True}
    if mid is not None:
        raise LookupError(meth)
    return None


def worker(m):
    try:
        r = handle(m)
        if m.get("id") is not None:
            send({"jsonrpc": "2.0", "id": m["id"], "result": r})
    except LookupError as e:
        send({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32601, "message": f"method not found: {e}"}})
    except Exception as e:
        send({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32603, "message": str(e)}})


def main():
    for ln in sys.stdin.buffer:
        ln = ln.strip()
        if not ln:
            continue
        try:
            m = json.loads(ln.decode("utf-8"))
        except Exception:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}); continue
        if m.get("method") == "tools/call":
            threading.Thread(target=worker, args=(m,), daemon=True).start()   # 오래 걸려도 ping 은 받는다
        else:
            worker(m)


if __name__ == "__main__":
    main()
