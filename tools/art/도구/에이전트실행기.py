# -*- coding: utf-8 -*-
r"""Claude Agent SDK 로 에이전트 한 번 돌리기 (2026-12-03 대표 「프로모션 크레딧부터 사용」).

claude 명령줄(-p)은 「Claude Code」 요금(구매 크레딧)으로 빠지고, 프로모션 크레딧(API credit Ultra)은
Agent SDK·배치 API 에만 적용된다. 그래서 자동 에이전트는 이 실행기를 거쳐 SDK 로 부른다.

이 파일은 claude_agent_sdk 가 깔린 파이썬(Python313)에서만 돈다. 부르는 쪽은 에이전트호출.run() 을 쓴다.
입력: 표준입력 JSON {prompt, model, cwd, add_dirs, allowed, disallowed, permission_mode, max_turns}
출력: 표준출력 마지막 줄 JSON {text, cost, rc, turns}
열쇠: 환경변수 ANTHROPIC_API_KEY(부르는 쪽이 넣음). 화면·기록에 찍지 않는다.
"""
import sys, json, asyncio


async def _go(a):
    from claude_agent_sdk import query, ClaudeAgentOptions, ResultMessage
    opt = ClaudeAgentOptions(
        model=a.get("model") or "opus",
        cwd=a.get("cwd"),
        add_dirs=a.get("add_dirs") or [],
        allowed_tools=a.get("allowed") or [],
        disallowed_tools=a.get("disallowed") or [],
        permission_mode=a.get("permission_mode") or "acceptEdits",
        max_turns=a.get("max_turns"),
        setting_sources=[],          # 사용자·프로젝트 설정(훅·허용 목록)을 읽지 않음 — 명령줄 때와 같은 조건만
        max_buffer_size=64 * 1024 * 1024,   # 그림을 열면 메시지가 1MB 를 넘어 SDK 가 끊김(12-03 칠세기시험 실패) — 64MB 로
    )
    res = {"text": "", "cost": 0.0, "rc": 1, "turns": 0}
    async for m in query(prompt=a["prompt"], options=opt):
        if isinstance(m, ResultMessage):
            res = {"text": str(m.result or ""), "cost": float(m.total_cost_usd or 0), "rc": 1 if m.is_error else 0,
                   "turns": int(getattr(m, "num_turns", 0) or 0)}
    return res


def main():
    a = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    try:
        res = asyncio.run(_go(a))
    except Exception as e:
        res = {"text": f"SDK 오류 {type(e).__name__}: {e}", "cost": 0.0, "rc": 1, "turns": 0}
    sys.stdout.buffer.write(("\n" + json.dumps(res, ensure_ascii=False) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
