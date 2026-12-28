// 저장소에 고객 자료가 올라오지 않았는지 (2026-12-28) — node tools/test_no_customer_data.js
//   공개 저장소다. 견적 저장본(q/)처럼 이름·현장·금액이 든 자료 파일이 다시 들어오면 막는다. 값은 출력하지 않고 파일 이름만 낸다.
'use strict';
const fs = require('fs'), path = require('path'), cp = require('child_process'), ROOT = path.join(__dirname, '..');
const files = cp.execFileSync('git', ['ls-files', '-z'], { cwd: ROOT, maxBuffer: 1 << 28 }).toString().split('\0').filter(Boolean), bad = [];
const SKIP = /^(apt|acb|region|data\/(plans|acb|apt|cad)|art|assets\/vendor|\.claude)\//, HAS = (o, ...L) => L.some(k => typeof o[k] === 'string' && o[k].trim());
// 견적 하나로 보이는 묶음: 견적 번호와 이름, 그리고 현장이나 금액
const quote = o => o && typeof o === 'object' && !Array.isArray(o) && HAS(o, 'quoteId', '견적ID', '견적번호') && HAS(o, 'name', '고객', '고객명', 'customer') && (HAS(o, 'site', '현장', '주소') || 'total' in o);
const walk = (o, d) => { if (!o || typeof o !== 'object' || d > 6) return false; if (quote(o)) return true; return Object.values(o).some(v => walk(v, d + 1)); };
for (const f of files) {
  if (/^q\//.test(f)) { bad.push(f + ' (견적 저장본 폴더)'); continue; }
  if (SKIP.test(f) || !/\.(json|csv|py|js)$/.test(f) || f === 'tools/test_no_customer_data.js') continue;
  let s; try { s = fs.readFileSync(path.join(ROOT, f), 'utf8'); } catch (_e) { continue; } if (s.length > 2e7) continue;
  if (/\.json$/.test(f)) { try { if (walk(JSON.parse(s), 0)) bad.push(f + ' (견적 번호·이름·현장이 함께 든 자료)'); } catch (_e) { /* 자료가 아니면 넘어감 */ } }
  else if (/\.py$/.test(f) && /quoteId\s*=\s*["']Q-\d/.test(s) && /name\s*=\s*["'][가-힣]/.test(s)) bad.push(f + ' (고객 견적을 코드에 적음)');
}
if (bad.length) { console.log('고객 자료로 보이는 파일 ' + bad.length + '개:\n' + bad.join('\n') + '\n저장소에서 빼 주세요. 견적은 서버(슈퍼베이스)에만 둡니다.'); process.exit(1); }
console.log('통과: 고객 자료로 보이는 파일 없음 (' + files.length + '개 훑음)');
