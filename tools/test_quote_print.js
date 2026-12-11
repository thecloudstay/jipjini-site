// 견적서 화면(quote.html) 인쇄 전용 모양 시험 — node tools/test_quote_print.js
//   2026-12-11 슈퍼베이스 이전 2차 4단계: 크롬으로 찍는 견적서 파일을 옛 드라이브 파일 수준(6~7쪽)으로. 화면 모양은 그대로여야 한다.
const fs = require('fs'), path = require('path');
let fail = 0; const t = (n, c) => { if (!c) { fail++; console.log('실패: ' + n); } else console.log('통과: ' + n); };
const s = fs.readFileSync(path.join(__dirname, '../quote.html'), 'utf8');
const i = s.indexOf('@media print{'), pr = i >= 0 ? s.slice(i, s.indexOf('\n}', i) + 2) : '';
const screen = s.slice(0, i) + s.slice(i + pr.length);
t('인쇄 모양은 한 곳(@media print)', i > 0 && s.indexOf('@media print{', i + 1) < 0);
t('인쇄 전용 머리는 화면에서 숨김', /\.pr-head\{display:none\}/.test(screen) && /\.pr-head\{display:flex/.test(pr));
t('인쇄 머리: 로고 + 견적서 번호', /<div class="pr-head"><b>집지니<\/b><span>견적서 '\+esc\(d\.quoteId/.test(s));
t('인쇄에서 숨김: 탭·단추·안내 상자·카톡 안내', /\.tabs,\.tools,\.cta,\.scr,\.tip\{display:none !important\}/.test(pr));
t('단추 있는 안내 상자 3개는 화면 전용(scr)', (s.match(/class="card scr"/g) || []).length === 3);
t('상자 통째 넘김 없앰(큰 빈칸 원인)', /\.card\{[^}]*break-inside:auto/.test(pr) && /details\{[^}]*break-inside:auto/.test(pr) && !/\.card\{break-inside:avoid\}/.test(pr));
t('표: 머리줄 쪽마다 반복, 줄은 쪽에서 안 잘림', /\.tbl thead\{display:table-header-group\}/.test(pr) && /\.tbl tr\{break-inside:avoid\}/.test(pr) && (s.match(/<thead>/g) || []).length === 2);
t('합계 상자: 흰 종이 + 가는 선, 초록은 합계 숫자만', /\.total\{background:#fff !important/.test(pr) && /\.total \.big\{[^}]*color:#1F5E2E/.test(pr));
const colors = (pr.match(/#[0-9A-Fa-f]{3,6}\b/g) || []).map(x => x.toUpperCase());
t('색은 먹색·연필색·가는 선·초록·흰색만', colors.every(c => ['#1C1F1B', '#6B7067', '#DCDFD8', '#1F5E2E', '#FFF', '#FFFFFF'].includes(c)));
const green = pr.split('}').filter(r => /#1F5E2E/i.test(r)).map(r => r.split('{')[0].trim());
t('초록은 로고·합계에만', green.length > 0 && green.every(x => /pr-head b|\.big/.test(x)));
t('줄 간격 넉넉히(본문 1.6 이상)', /body\{[^}]*line-height:1\.6/.test(pr));
t('모서리 둥근 상자 없음', !/border-radius:(?!0)/.test(pr));
t('이모지 없음(인쇄 모양)', !/[\u{1F300}-\u{1FAFF}☀-➿]/u.test(pr));
t('펼침 화면 인쇄 때 펼침', /details:not\(\[open\]\)>\*:not\(summary\)\{display:block\}/.test(pr) && /summary::after\{content:'' !important\}/.test(pr));
console.log(fail ? '실패 ' + fail + '개' : '모두 통과'); process.exit(fail ? 1 : 0);
