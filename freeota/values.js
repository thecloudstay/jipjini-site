/* 프리오타 값 묶음 — 대표가 정하는 값은 여기 한곳에서만 바꾼다.
   화면의 같은 이름(data-p) 자리에 넣는다.
   고친 뒤 python3 tools/freeota/check.py --sync 를 돌리면 쪽 글과 검색용 질문 자료까지 같은 값으로 맞춘다. */
/* 공개 스위치: 무료 진단 양식. false 면 양식 자리에 문자·전화 안내가 보인다.
   켜기 전에 docs/자가개선_프리오타_RUNBOOK.md 의 「양식을 켜기 전」을 확인한다. */
window.FREEOTA_OPEN = { form: true };
window.FREEOTA = {
  /* 약속 (대표 확정 전. 확정되면 이용 조건 쪽을 함께 올린다) */
  "hours":   "평일 오전 9시부터 오후 6시",
  "late":    "그 밖의 시간에 온 연락은 다음 영업일 오전에 답합니다",
  "fix":     "프리오타를 운영하는 동안 프로그램 잘못으로 멈추면 무료로 고칩니다",
  "bill":    "세팅비는 세팅을 마친 뒤, 연동비는 방마다 카드로 문이 열리는 것을 함께 확인한 뒤 청구합니다",
  "nodoor":  "연동비를 받지 않습니다",
  "refund":  "세팅 도중 취소하시면 세팅비를 청구하지 않습니다. 세팅을 마쳤는데 카드로 문이 열리지 않아 쓰지 못하게 되면 세팅비도 받지 않습니다",
  "cap":     "그 숙소에서 받은 설치비 합계까지",
  "closing": "3개월",
  "from":    "정하는 중",
  "keep":   "1년",
  "sites":  "0곳",
  "locks":  "1종",
  "feeder": "K750-B"
};
document.addEventListener("DOMContentLoaded", function () {
  Array.prototype.forEach.call(document.querySelectorAll("[data-p]"), function (el) {
    var v = window.FREEOTA[el.getAttribute("data-p")];
    if (v && el.textContent !== v) el.textContent = v;
  });
});
