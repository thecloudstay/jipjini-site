r"""집 큐원(Qwen4-35B-A3B) 다리 — 그림 도구가 부르는 자리. 본체는 F:\llm\qwen4\큐원.py (12-13).
F: 가 없거나 큐원이 쉬면 옛 올라마(같은 모델 이름)로 그대로 돈다 — 그림 줄은 이 파일 때문에 멈추지 않는다.
  import 큐원4 as Q
  Q.올라마대신("qwen2.5:14b-instruct", 글, 최대=300, 출처="로그요약")     # 큐원 먼저 → 올라마
  Q.빠른때()                                                              # 큐원이 카드 위(그림 줄 안에서는 이때만 큐원)
"""
import base64, json, sys, urllib.request

try:
    sys.path.insert(0, r"F:\llm\qwen4")
    import 큐원 as _본    # noqa: E402
except Exception:
    _본 = None


def 빠른때():
    try:
        return bool(_본 and _본.빠른때())
    except Exception:
        return False


def 올라마만(모델, 글, 그림=None, json_=False, 최대=600, 온도=0.2, 시간=300, 옵션=None):
    body = {"model": 모델, "prompt": 글, "stream": False, "options": dict({"temperature": 온도, "num_predict": 최대}, **(옵션 or {}))}
    if 그림:
        body["images"] = [base64.b64encode(open(x, "rb").read()).decode() if not str(x).startswith("data:") else x.split(",", 1)[1] for x in 그림]
    if json_:
        body["format"] = "json"
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=시간) as r:
        return json.loads(r.read().decode("utf-8")).get("response", "")


def 올라마대신(모델, 글, 그림=None, json=False, 최대=600, 온도=0.2, 출처="", 일종류="기타", 시간=300, 옵션=None, 빠를때만=False):
    """큐원 먼저(빠를때만=True 면 카드 위일 때만), 안 되면 올라마."""
    if _본 and (not 빠를때만 or 빠른때()):
        try:
            return _본.묻기(글, 그림=그림, json=json, 최대=최대, 온도=온도, 출처=출처, 일종류=일종류, 기다림=10 if 빠를때만 else 20, 시간=시간)
        except Exception:
            pass
    return 올라마만(모델, 글, 그림=그림, json_=json, 최대=최대, 온도=온도, 시간=시간, 옵션=옵션)


def 묻기(글, **kw):
    """큐원만(없으면 예외). 클로드 앞에서 먼저 물을 때."""
    if not _본:
        raise RuntimeError("큐원 본체(F:\\llm\\qwen4) 없음")
    return _본.묻기(글, **kw)


def 단계(일종류):
    try:
        return _본.단계(일종류) if _본 else ("끔", {})
    except Exception:
        return "끔", {}


def 맞춤적기(*a, **kw):
    if _본:
        _본.맞춤적기(*a, **kw)


def 표본뽑기(t):
    return bool(_본 and _본.표본뽑기(t))
