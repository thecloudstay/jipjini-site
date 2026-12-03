# -*- coding: utf-8 -*-
# 깊이 제어 시험 드라이버(SDK작업 깊이제어시험 2026-12-03, 새 파일 — qwen_edit.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "깊이제어시험", "인자": ["<주문 이름>"], "새치기": true}
#        미리보기(그리지 않음): python 깊이제어시험.py <주문 이름> 보기
#  주문서 각 항목에 더하는 칸:
#    「깊이」     — 깊이 지도(가까울수록 밝음, art_train 기준 경로). 그리기 단계(wf_draw21)의 본 모델에 제어를 붙임.
#    「깊이세기」 — 제어 세기(strength). 0 이면 제어 없음.
#    「깊이시작」·「깊이끝」 — start_percent·end_percent(기본 0·1).
#    「참고그림」 — 있으면 인물지시시험.py 와 같은 뜻(<image2>·<image3> 자리 바꿈).
#  노드: ModelPatchLoader(Qwen-Image-2.1-Fun-Controlnet-Union) → ZImageFunControlnet(ComfyUI 0.46 nodes_model_patch,
#        Qwen 2.1 Fun 이면 QwenImage21FunControlPatch 로 감) — 글 읽기(JJ 노드, 한 번만)는 그대로, 그리기 모델에만 붙임.
#  덧칠 0 · 크기 맞춤 없음 · 변형 끔. 장마다 그리기 초·3060 메모리 최대(nvidia-smi 0.5초 표본)를 <주문>_깊이기록.jsonl 에 남김.
import io, json, os, re, subprocess, sys, threading, time
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
import qwen_edit as Q

PATCH = "Qwen-Image-2.1-Fun-Controlnet-Union.safetensors"
# 12-03 22:36 감독 확정: 제어 모델은 확정값.json 「제어모델」을 따른다(4비트 w4a8 — 화질 같고 4걸음 17→11~13초, 묶음 첫 장 군살 약 40초 없어짐). 경량판시험은 이 값을 덮어쓸 수 있음.
try:
    PATCH = (json.load(io.open(os.path.join(Q.ART, "설정", "확정값.json"), encoding="utf-8")).get("제어모델") or PATCH)
except Exception:
    pass
REC_DIR = os.path.join(Q.ART, "기록", "SDK작업", "깊이제어시험")


class CSeed(int):
    """씨앗 숫자 + 깊이 제어 설정. 같은 씨앗·다른 세기를 「같은 작업」으로 묶지 않게 해시·같음에 설정을 넣음."""
    def __new__(cls, v, ctl):
        o = int.__new__(cls, v); o.ctl = ctl; return o
    def __hash__(self): return hash((int(self), json.dumps(self.ctl, sort_keys=True, ensure_ascii=False)))
    def __eq__(self, o): return int(self) == int(o) and getattr(o, "ctl", None) == self.ctl
    def __ne__(self, o): return not self.__eq__(o)
    def __repr__(self): return int.__repr__(self)
    __str__ = __repr__


def smi_peak(stop, box):
    while not stop.is_set():
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=10, creationflags=0x08000000).stdout
            for ln in out.splitlines():
                i, m = [x.strip() for x in ln.split(",")]
                if i == "0": box[0] = max(box[0], int(m))
        except Exception: pass
        stop.wait(0.5)


def main(rn, look=False):
    order = json.load(io.open(os.path.join(Q.ART, "주문", rn + ".json"), encoding="utf-8"))
    byid = {g.get("id"): g for g in order.get("그림") or []}
    ap = lambda q: q if os.path.isabs(q) else os.path.join(Q.ART, q.replace("/", os.sep))
    plan0, draw0, run0 = Q.ep_plan, Q.wf_draw21, Q.comfy.run
    log = os.path.join(REC_DIR, rn + "_깊이기록.jsonl")
    cur = {}

    def plan(order_, rn_, *a, **k):
        p = plan0(order_, rn_, *a, **k)
        for j in p["본"]:
            g = byid.get(j["이름"]) or {}
            if "참고그림" in g:
                refs = [ap(x) for x in g["참고그림"]]
                for x in refs: assert os.path.exists(x), f"{j['이름']}: 참고 그림 없음 {x}"
                j["pose"] = refs[0] if refs else None
                j["layout"] = refs[1] if len(refs) > 1 else None
                j.setdefault("기록", {})["참고그림"] = refs
            ctl = None
            if g.get("깊이") and float(g.get("깊이세기") or 0) > 0:
                d = ap(g["깊이"]); assert os.path.exists(d), f"{j['이름']}: 깊이 지도 없음 {d}"
                # 확정값(설정\\확정값.json)이 주문보다 이긴다 — 주문을 언제 만들었든 그리는 순간 맞춘다(12-03 22:05 감독). 시험은 "시험값고정": true
                if os.path.dirname(os.path.abspath(__file__)) not in sys.path: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import 확정값 as _F
                _s, _a, _e, _why = _F.깊이맞춤(g, d)
                if _why: print(f"  ★ {j['이름']}: {_why}", flush=True)
                ctl = {"이름": j["이름"], "깊이": d, "세기": _s, "시작": _a, "끝": _e}
                if _why: j.setdefault("기록", {})["확정값적용"] = _why
            bp = j.get("배경판") or {}
            if bp.get("방식") == "흰바탕" and bp.get("캔버스") and j.get("ref") == bp["캔버스"]:
                # 같은 컷·같은 인형층이면 캔버스 하나를 같이 씀 → 글 읽기 열쇠가 같아져 세기만 다른 장은 한 번만 읽음
                sh = os.path.join(os.path.dirname(bp["캔버스"]), f"{j['이름'][:4]}_깊이공용_{os.path.basename(bp['인형층'])}")
                bp["캔버스"] = sh; j["ref"] = sh
            j["seed"] = CSeed(j["seed"], ctl or {"이름": j["이름"], "세기": 0})
            j.setdefault("기록", {})["깊이제어"] = ctl
            print(f"  {j['이름']}: 깊이 {os.path.basename(ctl['깊이']) if ctl else '-'} 세기 {ctl and ctl['세기']} 끝 {ctl and ctl['끝']} · 참고 {[os.path.basename(x) for x in (j.get('기록') or {}).get('참고그림') or []]}", flush=True)
        return p

    def draw(key, seed, *a, **k):
        wf = draw0(key, seed, *a, **k)
        ctl = getattr(seed, "ctl", None)
        cur.clear(); cur.update(ctl or {})
        if ctl and ctl.get("깊이"):
            ks = wf["7"]["inputs"]
            wf["50"] = {"class_type": "ModelPatchLoader", "inputs": {"name": PATCH}}
            wf["51"] = {"class_type": "LoadImage", "inputs": {"image": Q.comfy.to_input(ctl["깊이"])}}
            wf["52"] = {"class_type": "ZImageFunControlnet", "inputs": {"model": ks["model"], "model_patch": ["50", 0], "vae": ["3", 0],
                        "image": ["51", 0], "strength": ctl["세기"], "start_percent": ctl["시작"], "end_percent": ctl["끝"]}}
            ks["model"] = ["52", 0]
        return wf

    def run(wf, *a, **k):
        if not (isinstance(wf, dict) and wf.get("7", {}).get("class_type") == "KSampler" and "21" in wf and cur.get("이름")):
            return run0(wf, *a, **k)
        stop, box = threading.Event(), [0]
        th = threading.Thread(target=smi_peak, args=(stop, box), daemon=True); th.start()
        t = time.time(); err = None
        try: return run0(wf, *a, **k)
        except Exception as e: err = str(e)[:300]; raise
        finally:
            stop.set(); th.join(15)
            rec = dict(cur, 초=round(time.time() - t, 1), 실행초=(Q.comfy.LAST or {}).get("실행초"), 메모리최대MB=box[0],
                       걸음=wf["7"]["inputs"].get("steps"), 오류=err, 때=time.strftime("%Y-%m-%d %H:%M:%S"))
            with io.open(log, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  [깊이] {cur.get('이름')} 세기 {cur.get('세기')} {rec['초']}초 3060 최대 {box[0]}MB", flush=True)

    comp0, made = Q.ep_compose, set()

    def compose(plate, layer, canvas, *a, **k):
        if plate is None and canvas in made and os.path.exists(canvas): return canvas   # 이번에 이미 만든 공용 캔버스(수정 시각을 바꾸지 않음)
        r = comp0(plate, layer, canvas, *a, **k); made.add(canvas); return r

    Q.ep_plan = plan; Q.wf_draw21 = draw; Q.comfy.run = run; Q.ep_compose = compose
    Q._ep_retouch = lambda mjobs, rd: (print("  ── 깊이제어시험: 덧칠 0", flush=True), 0)[1]
    if look:
        for j in plan(order, rn)["본"]:
            print("\n==", j["이름"], "| 캔버스", j["ref"], "| 참고", j.get("pose"), j.get("layout"), "| 씨앗", int(j["seed"]), j["seed"].ctl)
            wf = draw("KEY", j["seed"], fast="FAST.safetensors")
            print("  그리기 노드:", {k_: v["class_type"] for k_, v in wf.items()}, "→ 표본기 모델", wf["7"]["inputs"]["model"])
        return
    Q.main_episode(rn)


if __name__ == "__main__":
    main(sys.argv[1], look=len(sys.argv) > 2 and sys.argv[2] == "보기")
