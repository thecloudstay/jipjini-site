r"""새 3060 을 꽂은 뒤 한 번 돌리는 전환 도구. 기본은 미리 보기(아무것도 안 바꿈), --적용 이면 바꾼다.

하는 일
 1. nvidia-smi 로 카드를 보고, 카드배치 「그림」(지금 3060, UUID 는 카드에 붙어 있어 슬롯을 바꿔도 같다)이 아닌 8GB 넘는 카드 = 새 3060.
 2. D:\art_train\설정\카드배치.json 「큐원」 = 새 카드 UUID. 1050 을 뺐으면 「작은일」 을 비운다(둘째 줄 일은 처리 장치로 돎).
 3. 설정.json 「모드」 = 전용, 「쓸모델」 = 본판(4비트, 내려받기 확인 끝났을 때만).
 4. 서버지기가 5초 안에 설정을 다시 읽어 새 카드에서 서버를 다시 띄운다. 그림 서버(comfy.py)는 카드배치 「그림」 카드만 본다.
바꾸기 전 원본은 <파일>.전_카드꽂기_<날짜시각> 로 남긴다.
"""
import json, os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import 서버지기 as S  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    적용 = "--적용" in sys.argv
    cs = S.cards(); 배치 = S.jread(S.카드배치파일, {}) or {}; c = S.jread(S.CFG, {})
    print("보이는 카드:"); [print(f"  {x['번호']} {x['이름']} {x['전체MB']}MB {x['uuid']}") for x in cs]
    그림 = 배치.get("그림")
    if not any(x["uuid"] == 그림 for x in cs):
        print(f"!! 카드배치 「그림」 카드({그림})가 안 보임 — 그림 카드가 바뀌었으면 카드배치.json 「그림」 을 먼저 고칠 것"); return 1
    새 = [x for x in cs if x["uuid"] != 그림 and x["전체MB"] >= 8000]
    if not 새:
        print("새 3060 이 안 보임 — 꽂혔는지, 전원선이 연결됐는지, 드라이버가 잡았는지(nvidia-smi -L) 확인"); return 1
    새 = 새[0]; 작은 = next((x for x in cs if "1050" in x["이름"]), None)
    본판 = c["모델"]["본판"]; 본판됨 = os.path.exists(본판 + ".확인됨")
    바뀔배치 = dict(배치, 큐원=새["uuid"], 작은일=(작은["uuid"] if 작은 else ""))
    바뀔배치.setdefault("_역사", []).append(time.strftime("%m-%d %H:%M ") + f"카드꽂은뒤: 큐원={새['uuid']}" + ("" if 작은 else " · 1050 없음 → 작은일 비움"))
    바뀔설정 = dict(c, 모드="전용", 쓸모델=("본판" if 본판됨 else c.get("쓸모델", "시험")))
    print(f"\n그림 카드(옛 3060): {그림}\n큐원 카드(새 3060): {새['uuid']}\n작은일: {바뀔배치['작은일'] or '(없음 — 처리 장치로)'}")
    print(f"설정: 모드 {c.get('모드')} → 전용, 쓸모델 {c.get('쓸모델')} → {바뀔설정['쓸모델']}" + ("" if 본판됨 else "  (본판 확인 전이라 그대로)"))
    if not 적용:
        print("\n미리 보기만 함. 바꾸려면: python -I 카드꽂은뒤.py --적용"); return 0
    tag = time.strftime("%m%d_%H%M")
    for p, j in ((S.카드배치파일, 바뀔배치), (S.CFG, 바뀔설정)):
        shutil.copy2(p, f"{p}.전_카드꽂기_{tag}"); S.jwrite(p, j)
    print("바꿈. 서버지기가 곧 새 카드에서 다시 띄운다 — 1분 뒤 F:\\llm\\logs\\서버지기_상태.json 의 모드가 「전용」 인지 볼 것.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
