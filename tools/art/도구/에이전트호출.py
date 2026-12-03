# -*- coding: utf-8 -*-
r"""자동 에이전트(대리감독·긴급대응·최종검수)를 Agent SDK 로 부르는 입구 (2026-12-03 대표 「프로모션 크레딧부터 사용」).

claude 명령줄은 Claude Code 요금(구매 크레딧)으로 빠진다. 프로모션 크레딧은 Agent SDK·배치 API 에만 적용되므로
여기서 SDK 실행기(에이전트실행기.py, Python313)를 띄워 부른다.
SDK 가 실패해도 명령줄로 몰래 넘어가지 않는다(넘어가면 다시 구매 크레딧이 깎임) — 실패를 그대로 돌려준다.

run(prompt, model, cwd, add_dirs, allowed, disallowed, timeout, permission_mode) → (글, 비용달러, 종료값)
"""
import os, sys, json, glob, subprocess

ART = r"D:\art_train"
KEY = os.path.join(ART, "규격서", "비밀", "api키.txt")
RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "에이전트실행기.py")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def sdk_python():
    """claude_agent_sdk 가 깔린 파이썬. 지금 파이썬에 있으면 그것, 아니면 Python313."""
    try:
        import importlib.util
        if importlib.util.find_spec("claude_agent_sdk"): return sys.executable.replace("pythonw.exe", "python.exe")
    except Exception: pass
    for p in [os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python313\python.exe")] + glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python3*\python.exe")):
        if os.path.exists(p): return p
    return None


def key():
    try:
        k = open(KEY, encoding="utf-8-sig").read().strip()
        return k if k.startswith("sk-ant-") else None
    except OSError: return None


def run(prompt, model="opus", cwd=ART, add_dirs=(ART,), allowed=(), disallowed=(), timeout=1800, permission_mode="acceptEdits", max_turns=None):
    py = sdk_python()
    if not py: return "SDK 파이썬 없음(Python313 에 claude-agent-sdk 를 깔 것)", 0.0, 127
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    k = key()
    # 2026-12-03 15:05 대표 「구독로그인으로 돌려야지」: 키를 넣지 않고 구독 로그인으로 돈다(키 한도 2027-01-01 까지 막힘)
    for n in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"): env.pop(n, None)
    for n in ("CLAUDE_CODE_ENTRYPOINT", "CLAUDECODE"): env.pop(n, None)   # 부르는 쪽이 클로드 코드 안이어도 SDK 로 따로 셈
    arg = {"prompt": prompt, "model": model, "cwd": cwd, "add_dirs": list(add_dirs), "allowed": list(allowed),
           "disallowed": list(disallowed), "permission_mode": permission_mode, "max_turns": max_turns}
    try:
        r = subprocess.run([py, "-X", "utf8", RUNNER], input=json.dumps(arg, ensure_ascii=False).encode("utf-8"), capture_output=True,
                           timeout=timeout, env=env, cwd=cwd, creationflags=NOWIN)
    except subprocess.TimeoutExpired: return f"시간 넘음({timeout}초)", 0.0, 124
    except Exception as e: return f"{type(e).__name__} {e}", 0.0, 1
    out = r.stdout.decode("utf-8", "replace").strip().splitlines()
    try:
        j = json.loads(out[-1]); return j["text"], float(j["cost"]), int(j["rc"])
    except Exception:
        return ("\n".join(out[-40:]) + "\n" + r.stderr.decode("utf-8", "replace")[-2000:]), 0.0, r.returncode or 1


if __name__ == "__main__":   # 시험: python 에이전트호출.py [모델]
    t, c, rc = run("한 단어로만 답: 확인", model=(sys.argv[1] if len(sys.argv) > 1 else "haiku"), allowed=(), max_turns=1, timeout=300)
    print(f"종료 {rc} · 비용 ${c:.4f} · 답 {t[:40]}")
