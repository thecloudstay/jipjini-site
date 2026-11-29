# -*- coding: utf-8 -*-
r"""작화원 — 주문서를 그림생성 프로그램에 넣어 그린다(초안·완성 두 단계, 같은 씨앗).

  python painter.py <회차> [초안|완성] [id목록파일]

읽는 것 : D:\art_train\주문\<회차>.json  (작업표 형식, 여러 건의 목록)
          D:\art_train\규격서\지시어.json · 규격서\인물\<id>.json
          D:\art_train\학습\채택.txt (있으면 그 학습 파일을 덧붙여 그림. 대표가 채택한 판만 적힘)
내놓는 것: D:\art_train\결과\<회차>\<단계>\<주문id>.png + 같은 이름 .json(지시어·씨앗·설정 기록)
"""
import json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy

ART = r"D:\art_train"

def load(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d

def rules(): return load(os.path.join(ART, "규격서", "지시어.json"), {})

def person(pid): return load(os.path.join(ART, "규격서", "인물", pid + ".json"), {}) or {}

def prompt_of(o, R):
    # 판 8: 그림 모델 권장 순서 — 인물 꼬리표 → 공통 그림체 → 표정·자세 → 품질 꼬리표(공통_뒤)
    parts = [person(pid).get("지시어", "") for pid in o.get("인물") or []] + [o.get("공통") or R.get("공통", "")]   # 사람이 아닌 그림(동물·식물·소품)은 주문서의 「공통」으로 바꿔 씀
    for pid in o.get("인물") or []:
        p = person(pid)
        for fld, dic in (("표정", "표정"), ("자세", "자세"), ("몸짓", "자세")):
            v = o.get(fld)
            if v and isinstance(p.get(dic), dict) and v in p[dic]: parts.append(p[dic][v])
    for k in ("표정_꼬리표", "몸짓_꼬리표", "구도_꼬리표", "배경_꼬리표", "지시어_추가"):
        if o.get(k): parts.append(o[k])
    parts.append((R.get("그림자") or {}).get(o.get("그림자") or R.get("그림자_기본") or "없음", ""))   # 판 9: 기본값은 규격서(그림자_기본)
    parts.append(R.get("공통_뒤", ""))   # 판 8: 그림 모델 권장 순서(인물 → 그림체 → 품질 꼬리표 맨 뒤)
    neg = [R.get("빼는말", "")]
    for pid in o.get("인물") or []:
        neg += person(pid).get("금지꼬리표", [])
    return ", ".join(x.strip(" ,") for x in parts if x), ", ".join(x.strip(" ,") for x in neg if x)

def lora_name(p=""):
    p = p or os.environ.get("JJ_LORA", "")   # 새 판 비교 시험용(주문서의 「학습파일」 또는 환경 변수). 평소에는 대표가 채택한 판만
    if not p:
        try: p = open(os.path.join(ART, "학습", "채택.txt"), encoding="utf-8").read().strip()
        except Exception: return None
    if not p or not os.path.exists(p): return None
    d = os.path.join(comfy.COMFY, "models", "loras"); os.makedirs(d, exist_ok=True)
    name = os.path.basename(p)
    if not os.path.exists(os.path.join(d, name)): shutil.copyfile(p, os.path.join(d, name))
    return name

def workflow(o, stage, R, lora):
    S = (R.get("단계") or {}).get(stage) or {"w": 832, "h": 1216, "steps": 28, "cfg": 5.0}
    pos, neg = prompt_of(o, R)
    if lora: pos = "jjstyle, " + pos        # 학습 파일을 쓸 때는 학습 때 붙인 부름말을 맨 앞에
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": comfy.CKPT}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": S["w"], "height": S["h"], "batch_size": 1}},
        "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
              "seed": int(o.get("씨앗") or 0), "steps": S["steps"], "cfg": S["cfg"], "sampler_name": R.get("표본기", "euler_ancestral"),
              "scheduler": R.get("일정", "normal"), "denoise": 1.0}},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": f"jj/{o['id']}_{stage}"}},
    }
    if lora:   # 우리 그림체 학습 파일
        w = float(o.get("학습파일세기") or R.get("학습파일세기", 0.8))   # 주문서에서 세기를 따로 줄 수 있음(비교 시험)
        wf["8"] = {"class_type": "LoraLoader", "inputs": {"model": ["1", 0], "clip": ["1", 1], "lora_name": lora, "strength_model": w, "strength_clip": w}}
        wf["2"]["inputs"]["clip"] = ["8", 1]; wf["3"]["inputs"]["clip"] = ["8", 1]; wf["5"]["inputs"]["model"] = ["8", 0]
    pose = o.get("자세")
    if pose and pose != "없음":   # 자세 뼈대 그림(자세선)이 있으면 자세 제어
        p = pose if os.path.isabs(pose) else os.path.join(ART, pose)
        if os.path.exists(p) and os.path.exists(os.path.join(comfy.COMFY, "models", "controlnet", comfy.UNION)):
            wf["10"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(p)}}
            wf["11"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
            cn = ["11", 0]
            if comfy.has_node("SetUnionControlNetType"):
                wf["12"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": o.get("제어종류", "openpose")}}
                cn = ["12", 0]
            wf["13"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["2", 0], "negative": ["3", 0], "control_net": cn,
                        "image": ["10", 0], "strength": float(R.get("자세세기", 0.6)), "start_percent": 0.0, "end_percent": float(R.get("자세끝", 0.8)),
                        "vae": ["1", 2]}}
            wf["5"]["inputs"]["positive"] = ["13", 0]; wf["5"]["inputs"]["negative"] = ["13", 1]
    return wf, pos, neg

def paint(round_name, stage="초안", only=None):
    orders = load(os.path.join(ART, "주문", round_name + ".json"), [])
    if isinstance(orders, dict): orders = orders.get("주문", [])
    if only: orders = [o for o in orders if o["id"] in only]
    if not orders: print("주문이 없습니다:", round_name); return 0
    if not comfy.start(): return 0
    R = rules(); lora = lora_name()
    out = os.path.join(ART, "결과", round_name, stage); os.makedirs(out, exist_ok=True)
    done = 0
    for o in orders:
        dst = os.path.join(out, o["id"] + ".png")
        if os.path.exists(dst): continue
        use = lora_name(o["학습파일"]) if o.get("학습파일") else (None if o.get("학습파일") == "" else lora)   # 주문서에서 시험 판 지정·끄기
        wf, pos, neg = workflow(o, stage, R, use)
        t = time.time()
        try:
            res = comfy.run(wf)
        except Exception as e:
            print("  그리기 실패", o["id"], str(e)[:200]); continue
        imgs = [x for n in res.values() for x in (n.get("images") or [])]
        if not imgs: print("  결과 없음", o["id"]); continue
        shutil.move(comfy.out_path(imgs[0]), dst)
        json.dump({"주문": o, "단계": stage, "지시어": pos, "빼는말": neg, "학습파일": use, "걸린초": round(time.time() - t, 1)},
                  open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done += 1
        print(f"  {done}. {o['id']} ({stage}) {time.time() - t:.0f}초")
    return done

if __name__ == "__main__":
    rn = sys.argv[1] if len(sys.argv) > 1 else "고정시험"
    st = sys.argv[2] if len(sys.argv) > 2 else "초안"
    ids = set(open(sys.argv[3], encoding="utf-8").read().split()) if len(sys.argv) > 3 else None
    print("그린 장수:", paint(rn, st, ids))
