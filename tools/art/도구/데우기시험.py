# -*- coding: utf-8 -*-
# 데우기 시험 구동기(SDK작업 데우기줄이기 2026-12-03, 새 파일 — qwen_edit.py·경량판시험.py·깊이제어시험.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "데우기시험", "인자": ["<원본 주문>", "<그림 id>", "<조건>", "<판>", "<차례>"]}
#        조건 = 그대로 | 줄임      판 = q4 | int8      차례 = 1, 2 … (같은 장을 지시문 끝 빈칸 수로 새로 읽게 함)
#        미리보기(그리지 않음): 인자 끝에 「보기」
#  그대로: comfy.free() = /free {unload_models, free_memory}(지금과 같음).
#  줄임:   ① free 에서 free_memory 뺌(실행 캐시 남김, 그래픽 카드는 내림) — 단 본체 여유가 문턱(FREE_RAM_MB) 아래면 지금처럼 다 버림
#          ② KSampler negative = 데우기용 작은 읽은 결과(jjwarm21) → 부정 몫 KV 칸이 작아짐(cfg 1 이라 계산엔 안 쓰임)
#          ③ QwenImage21Cache(device auto, dtype int8) → KV 를 8비트로
#  잴 것: 시간기록.jsonl(데우기 읽기·그리기 초, 장별 초) + 그동안 3060 최대 MB(nvidia-smi 0.5초) + 본체 사용 최대 MB(0.5초)
#         → 기록\SDK작업\데우기줄이기\측정.jsonl 한 줄. 깊이 제어·덧칠 0 등은 경량판시험/깊이제어시험 그대로.
import ctypes, io, json, os, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import 경량판시험 as LT
D = LT.D; Q = D.Q
REC = os.path.join(Q.ART, "기록", "SDK작업", "데우기줄이기")
FREE_RAM_MB = 6000   # 본체 여유가 이보다 적으면 실행 캐시도 버림(메모리 넘침 막기)


def ram_used_mb():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                    ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return int((m.tot - m.avail) / 2 ** 20), int(m.avail / 2 ** 20)


def sampler(stop, box):
    while not stop.is_set():
        try:
            box["본체최대MB"] = max(box["본체최대MB"], ram_used_mb()[0])
            out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout
            for ln in out.splitlines():
                i, v = [x.strip() for x in ln.split(",")]
                if i == "0": box["3060최대MB"] = max(box["3060최대MB"], int(v))
        except Exception: pass
        stop.wait(0.5)


def soft_free(log):
    """① 그래픽 카드만 비우고 실행 캐시는 남김. 본체 여유가 문턱 아래면 지금처럼 다 버림(안전장치)."""
    try:
        st = Q.comfy._req("/system_stats"); free_mb = int(st["system"]["ram_free"] / 2 ** 20)
    except Exception:
        free_mb = ram_used_mb()[1]
    full = free_mb < FREE_RAM_MB
    try: Q.comfy._req("/free", {"unload_models": True, "free_memory": full}, timeout=60); ok = True
    except Exception: ok = False
    log.append({"때": time.strftime("%H:%M:%S"), "본체여유MB": free_mb, "실행캐시버림": full, "됨": ok})
    print(f"  [데우기시험] free — 본체 여유 {free_mb}MB → {'다 버림(문턱 아래)' if full else '그래픽 카드만 비움(실행 캐시 남김)'}", flush=True)
    return ok


def make_order(src, gid, cond, pan, turn):
    o = json.load(io.open(os.path.join(Q.ART, "주문", src + ".json"), encoding="utf-8"))
    g = [x for x in o["그림"] if x.get("id") == gid]
    assert g, f"{src} 에 {gid} 없음"
    g = dict(g[0]); g["지시문"] = g["지시문"] + " " * int(turn)   # 끝 빈칸 수만 달리해 읽기를 새로 함(그림 뜻은 같음)
    base = gid.split("-씨")[0]
    g["id"] = f"{base}_데우{cond}{pan}{turn}-씨{gid.split('-씨')[1] if '-씨' in gid else 1}"
    o["그림"] = [g]; o["장수"] = 1
    o["설명"] = f"데우기줄이기 시험: {src} 의 {gid} 1장, 조건 {cond}, 판 {pan}, 차례 {turn}. 도구\\데우기시험.py 로 돌림. 그림은 판정 대상 아님(속도만)."
    rn = f"데우기_{cond}{pan}{turn}_화그림"
    with io.open(os.path.join(Q.ART, "주문", rn + ".json"), "w", encoding="utf-8") as f: json.dump(o, f, ensure_ascii=False, indent=1)
    return rn


def main(src, gid, cond, pan, turn, look=False):
    assert cond in ("그대로", "줄임") and pan in ("q4", "int8")
    os.makedirs(REC, exist_ok=True)
    rn = make_order(src, gid, cond, pan, turn)
    flog = []
    if cond == "줄임":
        Q.comfy.free = lambda: soft_free(flog)
        draw0 = Q.wf_draw21

        def draw(key, seed, *a, **k):
            wf = draw0(key, seed, *a, **k)
            ks = wf["7"]["inputs"]
            if key != Q.EP_WARM and os.path.exists(os.path.join(Q._cond_dir(), Q.EP_WARM + ".pt")):
                wf["24"] = {"class_type": "JJLoadCond", "inputs": {"name": Q.EP_WARM}}; ks["negative"] = ["24", 0]   # ②
            wf["25"] = {"class_type": "QwenImage21Cache", "inputs": {"model": ks["model"], "device": "auto", "dtype": "int8"}}   # ③
            ks["model"] = ["25", 0]
            return wf
        Q.wf_draw21 = draw   # 가장 안쪽 — 경량판(GGUF)·깊이(제어) 가 이 위에 덧씌움
    if look:
        print("── 보기:", rn, cond, pan)
        LT.main(rn, pan, look=True); return
    box = {"본체최대MB": ram_used_mb()[0], "3060최대MB": 0}; stop = threading.Event()
    th = threading.Thread(target=sampler, args=(stop, box), daemon=True); th.start()
    t0 = time.time(); err = None
    try: LT.main(rn, pan)
    except BaseException as e: err = repr(e)[:300]; raise
    finally:
        stop.set(); th.join(15)
        tl = None
        try:
            p = os.path.join(Q.ART, "결과", rn + "_평가용", "완성", "시간기록.jsonl")
            tl = json.loads(io.open(p, encoding="utf-8").read().strip().splitlines()[-1])
        except Exception as e: tl = {"못읽음": str(e)[:200]}
        rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "주문": rn, "조건": cond, "판": pan, "차례": int(turn), "전체초": round(time.time() - t0, 1),
               "읽기데우기초": tl.get("읽기모델올리기초"), "그리기데우기초": tl.get("그리기모델올리기초"),
               "장": [{k: r.get(k) for k in ("id", "읽기초", "그리기초", "그리기실행초")} for r in tl.get("장") or []],
               "3060최대MB": box["3060최대MB"], "본체최대MB": box["본체최대MB"], "free": flog, "오류": err}
        with io.open(os.path.join(REC, "측정.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("  [데우기시험]", json.dumps(rec, ensure_ascii=False)[:600], flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    look = a and a[-1] == "보기"
    if look: a = a[:-1]
    main(*a, look=look)
