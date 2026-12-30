// 캐드 내보내기의 창 종류 시험 (2026-12-30): 집 안 방 사이는 「미닫이」, 바깥·발코니 쪽은 「이중창」   node tools/test_cad_slide.js
global.window = global; require('../assets/watermark.js'); require('../assets/cad_io.js');
const room = (name, kind, x, y, w, h) => ({ t: 'room', name, kind, pts: [[x, y], [x + w, y], [x + w, y + h], [x, y + h]] });
// 10mm = 1화소. 안방 | 거실 나란히, 거실 아래 발코니
const st = { W: 1000, H: 1000, shapes: [{ t: 'scale', x1: 0, y1: 0, x2: 100, y2: 0, mm: 1000 }, room('안방', '방', 100, 100, 300, 300), room('거실', '거실', 412, 100, 400, 300), room('발코니', '발코니', 412, 412, 400, 150)],
  base: { 그림: { 샷시: [['v', 400, 200, 412, 320], ['h', 500, 400, 700, 412], ['h', 500, 562, 700, 574], ['h', 150, 88, 300, 100]] } } };
const M = global.JJCadIO.model(st, {}), T = M.ents.filter(e => e.name === 'JJ-WIN-DOUBLE').map(e => e.attrs.TYPE).join(), ok = T === '미닫이,이중창,이중창,이중창' && M.count.창 === 3 && M.count.미닫이 === 1;
console.log(ok ? '통과' : '틀림 ' + T); process.exit(ok ? 0 : 1);
