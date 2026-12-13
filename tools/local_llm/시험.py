r"""시험 — ① 속도(초당 토막 수: 읽기·쓰기) ② MCP 왕복(클로드 코드와 같은 방식으로 stdio 로 띄워 initialize → tools/list → 글·그림 묻기).
실행: python -I 시험.py [이름표]     결과: F:\llm\logs\시험_<이름표>.json
"""
import json, os, subprocess, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TAG = sys.argv[1] if len(sys.argv) > 1 else time.strftime("%m%d_%H%M")
PY = sys.executable
IMG = r"D:\art_train\결과\총합본\키_인형선"


def chat(prompt, mx):
    port = json.load(open(os.path.join(HERE, "설정.json"), encoding="utf-8"))["입구"]
    body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": mx, "temperature": 0.3}
    t = time.time()
    d = json.load(urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions",
                  data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=1200))
    tm = d.get("timings", {})
    return {"총초": round(time.time() - t, 1), "입력토막": tm.get("prompt_n"), "입력초당": round(tm.get("prompt_per_second", 0), 1),
            "출력토막": tm.get("predicted_n"), "출력초당": round(tm.get("predicted_per_second", 0), 1),
            "답앞": d["choices"][0]["message"]["content"][:160]}


def mcp():
    p = subprocess.Popen([PY, "-I", os.path.join(HERE, "집큐원_mcp.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         creationflags=0x08000000)
    def rpc(i, m, pa):
        t = time.time()
        p.stdin.write((json.dumps({"jsonrpc": "2.0", "id": i, "method": m, "params": pa}, ensure_ascii=False) + "\n").encode()); p.stdin.flush()
        while True:
            j = json.loads(p.stdout.readline())
            if j.get("id") == i:
                return j, round(time.time() - t, 1)
    out = {}
    r, _ = rpc(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "시험", "version": "0"}})
    out["initialize"] = r["result"]["serverInfo"]
    p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); p.stdin.flush()
    r, _ = rpc(2, "tools/list", {}); out["도구"] = [t["name"] for t in r["result"]["tools"]]
    r, s = rpc(3, "tools/call", {"name": "ask_home_qwen", "arguments": {"prompt": "3060 그래픽 카드의 메모리는 몇 기가인가? 숫자만.", "max_tokens": 20, "task_type": "기타"}})
    out["글왕복"] = {"초": s, "답": r["result"]["content"][0]["text"], "오류": r["result"]["isError"]}
    import glob
    img = sorted(glob.glob(os.path.join(IMG, "*.png")), key=os.path.getmtime)[-1]
    r, s = rpc(4, "tools/call", {"name": "ask_home_qwen", "arguments": {
        "prompt": "이 애니메이션 그림에 사람이 몇 명 있고, 각자 시선이 어디를 보는가? JSON 으로: {\"인원\":숫자,\"시선\":[\"앞|아래|카메라|옆\"]}",
        "images": [img], "json": True, "max_tokens": 120, "task_type": "눈검사"}})
    out["그림왕복"] = {"초": s, "그림": img, "답": r["result"]["content"][0]["text"], "오류": r["result"]["isError"]}
    r, s = rpc(5, "tools/call", {"name": "home_qwen_status", "arguments": {}}); out["상태"] = json.loads(r["result"]["content"][0]["text"])["서버지기"]
    p.stdin.close(); p.wait(10)
    return out


def main():
    res = {"이름표": TAG, "때": time.strftime("%Y-%m-%d %H:%M:%S")}
    res["짧은글"] = chat("집지니 애니메이션 1화 줄거리를 한국어 세 문장으로 지어 줘.", 200)
    res["긴입력"] = chat("다음 표를 보고 합계가 맞는 줄만 번호로 답하라.\n" +
                       "\n".join(f"{i}. 도배 {i*3}롤 × 12000원 = {i*3*12000 + (0 if i % 4 else 1000)}원" for i in range(1, 80)), 120)
    res["MCP"] = mcp()
    json.dump(res, open(rf"F:\llm\logs\시험_{TAG}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace"); print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
