// 첫 화면 시연용 견본 한 단지(송도파크자이) → assets/home/demo_plan.json. 첫 화면을 열 때마다 서버를 부르지 않게 따로 둔다. node tools/demo_plan.js
//   첫 평형은 시연(물량·흐름 그림)이 쓰는 척도·창·문까지, 나머지는 화면용 값만.
const fs = require('fs'), R = require('path').join(__dirname, '..'); global.window = global; require(R + '/assets/plan_shape.js');
const C = 'A10025531', j = JSON.parse(fs.readFileSync(R + '/data/plans/' + C + '.json', 'utf8')), S = global.JJPlanShape;
const out = { 단지: j.단지, 평형: j.평형.map((t, i) => { const h = S.head(t), p = S.view(t.plan); if (!i) Object.assign(p, { mmpp: t.plan.mmpp, 창: t.plan.창, 문: t.plan.문, 외곽: t.plan.외곽 }); h.plan = p; return h; }) };
fs.writeFileSync(R + '/assets/home/demo_plan.json', JSON.stringify(out)); console.log(C, out.평형.length, '평형', fs.statSync(R + '/assets/home/demo_plan.json').size, '바이트');
