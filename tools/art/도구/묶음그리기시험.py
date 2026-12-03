# -*- coding: utf-8 -*-
# 묶음그리기시험 구동기(SDK작업 묶음그리기시험 2026-12-03, 새 파일 — qwen_edit.py·깊이제어시험.py·경량판시험.py 는 고치지 않고 불러다 씀).
#  쓰기: 요청 {"작업": "실행", "파일": "묶음그리기시험", "인자": ["시트"|"묶음", "<주문 이름>", "<판>"]}   판 = int8 | q4 | q5 (경량판시험 채택 판)
#        미리보기(그리지 않음): python 묶음그리기시험.py 묶음 <주문> <판> 보기
#  시트: 한 장에 여러 칸(시트)을 깊이 제어로 그림 — 경량판시험과 똑같은 길(장마다 초·3060 최대는 <주문>_깊이기록.jsonl).
#  묶음: 주문의 그리기 여러 장을 「서버 실행 하나」에 함께 넣음. 조사(기록\SDK작업\묶음그리기시험\조사.json) 결과 큐원 2.1 Fun 제어 패치는
#        제어 그림 첫 장만 쓰므로(comfy_extras\nodes_model_patch.py QwenImage21FunControlPatch.prepare self.image[:1]) 컷마다 깊이가 다른 장을
#        진짜 batch_size 로 못 묶음 → 그리기 갈래(읽은 조건·잠재·깊이·표본기·풀기·저장)만 장마다 두고, 그림 모델·VAE·학습 파일·제어 패치 불러오기
#        노드는 하나로 나눠 쓰는 한 실행으로 그림. 읽기(글 해석)는 평소대로 장마다 먼저.
#        첫 장 그리기 요청은 붙잡아 두고(_ep_batch 에는 「붙잡음」으로 보임) 둘째 장 때 둘을 합쳐 한 번에 돌린 뒤, 첫 장 그림은 여기서 제자리에 옮김.
#        기록: <주문>_묶음기록.jsonl(실행 초·장당 초·3060 최대 MB·노드 수).
import io, json, os, shutil, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import 경량판시험 as L
import 깊이제어시험 as D
Q = D.Q
REC = os.path.join(Q.ART, "기록", "SDK작업", "묶음그리기시험")
SHARED = ("1", "3", "10", "11", "12", "50")   # 그림 모델·VAE·화풍 학습·4걸음 학습·일정표·제어 패치 — 장마다 같으면 하나로


class Held(Exception):
    pass


def merge(wfs):
    """그리기 흐름 여러 개를 한 흐름으로. 첫 흐름 노드 번호는 그대로, n 번째는 앞에 「b」「c」… 를 붙이고, 같은 공용 노드는 첫 흐름 것을 가리키게."""
    out = json.loads(json.dumps(wfs[0])); saves = ["9"]
    for n, wf in enumerate(wfs[1:], 1):
        pre = "bcdefgh"[n - 1]
        same = {k for k in SHARED if k in wf and k in out and json.dumps(wf[k], sort_keys=True) == json.dumps(out[k], sort_keys=True)}
        ren = lambda k: k if k in same else pre + k
        for k, v in wf.items():
            if k in same: continue
            v = json.loads(json.dumps(v))
            for ik, iv in v["inputs"].items():
                if isinstance(iv, list) and len(iv) == 2 and isinstance(iv[0], str): v["inputs"][ik] = [ren(iv[0]), iv[1]]
            out[ren(k)] = v
        saves.append(ren("9"))
    return out, saves


def main(mode, rn, pan, look=False):
    assert mode in ("시트", "묶음"), "갈래 = 시트 | 묶음"
    os.makedirs(REC, exist_ok=True)
    L.REC = REC
    if mode == "시트" or look:
        return L.main(rn, pan, look=look)
    raw_run = Q.comfy.run          # 서버에 바로 보내는 원래 run(경량판·깊이 기록 감싸기 밖에서 우리가 따로 잼)
    me0 = Q.main_episode
    log = os.path.join(REC, rn + "_묶음기록.jsonl")

    def me(rn_):
        plan_in = Q.ep_plan; jobs = []

        def plan(*a, **k):
            p = plan_in(*a, **k); jobs[:] = p["본"]; return p
        Q.ep_plan = plan
        run_in = Q.comfy.run; held = []

        def run(wf, *a, **k):
            is_draw = isinstance(wf, dict) and wf.get("7", {}).get("class_type") == "KSampler" and "21" in wf
            key = is_draw and wf["21"]["inputs"]["name"]
            mine = [j for j in jobs if j.get("key") and j["key"] == key and not os.path.exists(j["dst"])]
            if not mine: return run_in(wf, *a, **k)   # 읽기·데우기·다른 것은 그대로
            todo = [j for j in jobs if j.get("key") and not os.path.exists(j["dst"]) and not j.get("실패") and not j.get("같은작업")]
            held.append((mine[0], wf, time.time()))
            if len(held) < len(todo):
                print(f"  [묶음] {mine[0]['이름']} 붙잡음 — {len(todo) - len(held)}장 더 모아 한 실행에", flush=True)
                raise Held("묶음: 붙잡음(다음 장과 함께 그림)")
            big, saves = merge([w for _, w, _ in held])
            stop, box = threading.Event(), [0]
            th = threading.Thread(target=D.smi_peak, args=(stop, box), daemon=True); th.start()
            t = time.time(); err = None; res = {}
            try:
                res = raw_run(big, *a, **k); return {"9": res.get(saves[-1]) or {}}
            except Exception as e:
                err = str(e)[:300]; raise
            finally:
                stop.set(); th.join(15); sec = round(time.time() - t, 1)
                for (j, w, _), s in zip(held[:-1], saves[:-1]):   # 마지막 장은 _ep_batch 가 옮김, 앞 장들은 여기서
                    imgs = (res.get(s) or {}).get("images") or []
                    if imgs and os.path.exists(Q.comfy.out_path(imgs[0])):
                        os.makedirs(os.path.dirname(j["dst"]), exist_ok=True); shutil.move(Q.comfy.out_path(imgs[0]), j["dst"])
                        rec_ = dict(j.get("기록") or {}, 허가=Q.EP_LIC, 지시문=j["prompt"], 기준=j["ref"], 씨앗=int(j["seed"]), 걸음=w["7"]["inputs"]["steps"],
                                    읽기초=j.get("읽기초"), 묶음그리기초=sec, 묶음장수=len(held), 캔버스=list(Q._img_size(j["dst"]) or []))
                        with open(j["dst"][:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec_, f, ensure_ascii=False, indent=1, default=str)
                rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "판": pan, "장": [j["이름"] for j, _, _ in held], "장수": len(held),
                       "실행초": sec, "서버실행초": (Q.comfy.LAST or {}).get("실행초"), "장당초": round(sec / len(held), 1), "메모리최대MB": box[0],
                       "노드수": len(big), "공용노드": [k_ for k_ in SHARED if k_ in big], "걸음": big["7"]["inputs"].get("steps"), "오류": err,
                       "서버": L.server_lines(time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)))}
                with io.open(log, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                print(f"  [묶음] {rec['장']} 한 실행 {sec}초(장당 {rec['장당초']}초) 3060 최대 {box[0]}MB", flush=True)
                held.clear()
        Q.comfy.run = run
        Q._ep_revive = lambda: None   # 붙잡음은 실패가 아님 — 서버를 껐다 켜지 않게
        return me0(rn_)
    Q.main_episode = me
    return L.main(rn, pan)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], look=len(sys.argv) > 4 and sys.argv[4] == "보기")
