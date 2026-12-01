# -*- coding: utf-8 -*-
r"""얼굴 검출 — 둘째 줄 「얼굴」(GTX 1050, 모자라면 처리 장치).

  python 얼굴찾기.py <그림 폴더>
모델: face_yolov8m.pt(Bingsu/adetailer, 아파치 2.0 — 허가대장 4번). 이미 그림 프로그램 확장(Impact-Subpack)과 함께 깔린 ultralytics(AGPL, 우리 컴퓨터 도구로만)로 돌림.
      C:\comfy\ComfyUI_windows_portable\ComfyUI\models\ultralytics\bbox\face_yolov8m.pt
내놓는 것: <폴더>\얼굴찾기.json — 장마다 얼굴 수·상자·얼굴 높이 비율(화면 세로 대비)·믿음. 「얼굴 없음」「얼굴 여럿」 목록.
쓰임: 설정표·표정판의 얼굴 크기 고르기, 인물 수 어림(자세 인식 대신 — 그림 프로그램 없이), 확대 전 얼굴 자리.
"""
import glob, json, os, sys, time
ART = os.environ.get("JJ_ART", r"D:\art_train")
PT = os.environ.get("JJ_FACE_PT", r"C:\comfy\ComfyUI_windows_portable\ComfyUI\models\ultralytics\bbox\face_yolov8m.pt")


def main(d):
    if not os.path.exists(PT): print("얼굴 모델 없음:", PT); sys.exit(2)
    import torch
    from ultralytics import YOLO
    torch.set_num_threads(int(os.environ.get("JJ_THREADS", "2")))
    dev = "cpu"
    if os.environ.get("JJ_DEVICE") == "cuda" and torch.cuda.is_available():
        try: (torch.ones(4, device="cuda") + 1).sum().item(); dev = 0
        except Exception as e: print("그래픽 카드 계산 안 됨 → 처리 장치", str(e)[:120])
    m = YOLO(PT); out = {}
    ps = [p for p in sorted(glob.glob(os.path.join(d, "*.png"))) if not any(s in os.path.basename(p) for s in ("_원본", "_인물자리", "_깊이", "_윤곽", "_마스크", "_확대"))]
    for p in ps:
        r = m.predict(p, device=dev, conf=0.35, verbose=False)[0]
        H = r.orig_shape[0]
        boxes = [{"상자": [round(float(v)) for v in b.xyxy[0].tolist()], "믿음": round(float(b.conf[0]), 3)} for b in r.boxes]
        for b in boxes: b["높이비"] = round((b["상자"][3] - b["상자"][1]) / H, 4)
        out[os.path.basename(p)] = {"얼굴수": len(boxes), "얼굴": boxes}
    rep = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "장치": str(dev), "장수": len(out),
           "얼굴없음": [k for k, v in out.items() if not v["얼굴수"]], "얼굴여럿": [k for k, v in out.items() if v["얼굴수"] > 1], "장": out}
    json.dump(rep, open(os.path.join(d, "얼굴찾기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"얼굴 찾기 {len(out)}장 · 없음 {len(rep['얼굴없음'])} · 여럿 {len(rep['얼굴여럿'])} · 장치 {dev}")


if __name__ == "__main__":
    main(sys.argv[1])
