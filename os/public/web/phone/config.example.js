// 폰 읽기 화면 설정 — 대표가 공개판 슈퍼베이스 계정을 주면 이 파일을 config.js 로 복사해 채운다.
// 여기에는 "공개값만" 둔다(프로젝트 주소 + 발행키). 비밀 열쇠(서비스 역할)는 절대 넣지 않는다.
// 발행키(publishable/anon)는 공개돼도 되는 값이다 — 모든 통제는 행 수준 보안과 앱 인증기(aal2)가 한다.
window.__STAY__ = {
  // 대시보드 → Project Settings → API 의 값
  SUPABASE_URL: "https://<프로젝트_ref>.supabase.co",
  SUPABASE_PUBLISHABLE_KEY: "<publishable 또는 anon 키>",
};
