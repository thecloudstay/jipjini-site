r"""맞춤재기 — 같은 일감을 클로드와 큐원4가 함께 풀어 맞는 비율을 잰다(일나누기_규칙.md 4절).

문제집(json): [{"일종류": "눈검사", "그림": ["경로"], "물음": "…", "클로드답": {"머리모양맞음": "예", …}}, …]
  클로드답이 사전(dict)이면 항목마다 큐원 JSON 답과 견주고(「모름」은 틀림으로 셈), 글이면 앞뒤 공백 빼고 같은지 본다.
실행: python -I 맞춤재기.py <문제집.json> [--앞 5]      (시험 규칙: 한 묶음 5건 이내)
기록: F:\llm\logs\맞춤대장.jsonl(건마다) · 맞춤재기_<문제집이름>.json(묶음 결과)
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 집큐원_mcp as Q  # noqa: E402


def 견줌(클, 큐):
    if isinstance(클, dict):
        try:
            j = 큐 if isinstance(큐, dict) else json.loads(큐[큐.find("{"):큐.rfind("}") + 1])
        except Exception:
            return 0, len(클), {k: "답 못 읽음" for k in 클}
        틀 = {k: f"클로드 {v} / 큐원 {j.get(k)}" for k, v in 클.items() if str(j.get(k, "")).strip() != str(v).strip()}
        return len(클) - len(틀), len(클), 틀
    return int(str(클).strip() == str(큐).strip()), 1, {}


def main():
    f = sys.argv[1]; n = int(sys.argv[sys.argv.index("--앞") + 1]) if "--앞" in sys.argv else 5
    items = json.load(open(f, encoding="utf-8-sig"))[:n]
    out = []
    for i, it in enumerate(items, 1):
        r = Q.묻기({"prompt": it["물음"], "images": it.get("그림") or [], "task_type": it["일종류"],
                   "json": isinstance(it["클로드답"], dict), "max_tokens": it.get("최대토막", 300), "temperature": 0.1})
        맞, 전, 틀 = 견줌(it["클로드답"], r["답"])
        whole = 맞 == 전
        Q.append(Q.CHECKLOG, {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "id": r["id"], "일종류": it["일종류"], "맞음": whole,
                              "항목맞음": 맞, "항목수": 전, "틀린항목": 틀, "출처": "맞춤재기 " + os.path.basename(f)})
        out.append({"번": i, "그림": it.get("그림"), "맞음": whole, "항목": f"{맞}/{전}", "틀린항목": 틀, "큐원답": r["답"],
                    "총초": r["총초"], "출력초당": r["출력초당"], "모드": r["모드"]})
        print(f"{i}. {'맞음' if whole else '틀림'} {맞}/{전} {r['총초']}초 {틀 or ''}", flush=True)
    s = {"문제집": f, "건수": len(out), "통째맞음": sum(o["맞음"] for o in out),
         "항목맞는비율": round(sum(int(o["항목"].split("/")[0]) for o in out) / max(1, sum(int(o["항목"].split("/")[1]) for o in out)), 3),
         "결과": out}
    json.dump(s, open(os.path.join(Q.LOGD, f"맞춤재기_{os.path.splitext(os.path.basename(f))[0]}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"통째 맞음 {s['통째맞음']}/{s['건수']} · 항목 맞는 비율 {s['항목맞는비율']}")


if __name__ == "__main__":
    main()
