/* 프리오타 값 묶음 — 대표가 정하는 값은 여기 한곳에서만 바꾼다.
   화면의 같은 이름(data-p) 자리에 넣는다.
   고친 뒤 python3 tools/freeota/check.py --sync 를 돌리면 쪽 글과 검색용 질문 자료까지 같은 값으로 맞춘다. */
/* 공개 스위치: 무료 진단 양식. false 면 양식 자리에 문자·전화 안내가 보인다.
   켜기 전에 docs/자가개선_프리오타_RUNBOOK.md 의 「양식을 켜기 전」을 확인한다. */
window.FREEOTA_OPEN = { form: false };
window.FREEOTA = {
  "keep":   "1년",
  "sites":  "0곳",
  "locks":  "1종",
  "lock":   "하이원플러스 H-5130",
  "feeder": "K750-B"
};
document.addEventListener("DOMContentLoaded", function () {
  Array.prototype.forEach.call(document.querySelectorAll("[data-p]"), function (el) {
    var v = window.FREEOTA[el.getAttribute("data-p")];
    if (v && el.textContent !== v) el.textContent = v;
  });
});
