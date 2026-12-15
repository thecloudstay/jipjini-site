(function () {
  var P = JJPro, $ = P.$, N = 4, imgs = [], caps = [], cv = $('cv'), c = cv.getContext('2d'), W = 1240, H = 1754;
  var DEF = { 2: ['시공 전', '시공 후'], 4: ['', '', '', ''], 6: ['', '', '', '', '', ''] };
  $('date').value = P.today(); var last = P.get('daily_last', null); if (last && last.site) $('site').value = last.site;
  function cuts() {
    var h = ''; for (var i = 0; i < N; i++) h += '<div class="cut"><label class="pick' + (imgs[i] ? ' has' : '') + '" id="p' + i + '"' + (imgs[i] ? ' style="background-image:url(' + imgs[i].src + ')"' : '') + '>사진 ' + (i + 1) + ' 고르기<input type="file" accept="image/*" data-i="' + i + '" aria-label="사진 ' + (i + 1) + '"></label><input type="text" data-c="' + i + '" value="' + (caps[i] || DEF[N][i] || '').replace(/"/g, '&quot;') + '" placeholder="설명 (예: 욕실 바닥 방수 2회)" aria-label="사진 ' + (i + 1) + ' 설명"></div>';
    $('cuts').innerHTML = h;
  }
  $('lay').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; N = Number(b.getAttribute('data-n')); [].forEach.call($('lay').children, function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cuts(); draw(); });
  $('cuts').addEventListener('change', function (e) {
    var i = e.target.getAttribute('data-i'); if (i == null || !e.target.files[0]) return;
    var im = new Image(); im.onload = function () { imgs[i] = im; cuts(); draw(); P.ev('pro_photo_add', { tool: 'photo' }); }; im.src = URL.createObjectURL(e.target.files[0]);
  });
  $('cuts').addEventListener('input', function (e) { var i = e.target.getAttribute('data-c'); if (i == null) return; caps[i] = e.target.value; draw(); });
  document.getElementById('f').addEventListener('input', function (e) { if (e.target.id) draw(); });
  function cap(i) { var el = $('cuts').querySelector('[data-c="' + i + '"]'); return el ? el.value.trim() : ''; }
  function draw() {
    var n = 0; for (var k = 0; k < N; k++) if (imgs[k]) n++;
    $('big').textContent = n + ' / ' + N + '컷';
    var top = P.head(c, W, '사진대지', [$('date').value.trim(), N + '컷']);
    c.fillStyle = P.C.PEN; P.font(c, 400, 26); c.fillText('현장', 70, top + 56); c.fillText('내용', 70, top + 106);
    c.fillStyle = P.C.INK; P.font(c, 500, 28); c.fillText($('site').value.trim() || '-', 170, top + 56); c.fillText($('what').value.trim() || '-', 170, top + 106);
    c.fillStyle = P.C.RULE; c.fillRect(70, top + 132, W - 140, 1);
    var cols = N === 2 ? 1 : 2, rows = N / cols, gx = 28, gy = 24, x0 = 70, y0 = top + 160, aw = W - 140, ah = H - y0 - 120, cw = (aw - gx * (cols - 1)) / cols, ch = (ah - gy * (rows - 1)) / rows, th = 64;
    for (var i = 0; i < N; i++) {
      var x = x0 + (i % cols) * (cw + gx), y = y0 + Math.floor(i / cols) * (ch + gy), ph = ch - th, im = imgs[i];
      c.fillStyle = '#F6F7F4'; c.fillRect(x, y, cw, ph);
      if (im) { var s = Math.max(cw / im.naturalWidth, ph / im.naturalHeight), sw = cw / s, sh = ph / s; c.drawImage(im, (im.naturalWidth - sw) / 2, (im.naturalHeight - sh) / 2, sw, sh, x, y, cw, ph); }
      else { c.fillStyle = '#8E9389'; P.font(c, 400, 26); c.textAlign = 'center'; c.fillText('사진 ' + (i + 1), x + cw / 2, y + ph / 2 + 8); c.textAlign = 'left'; }
      c.strokeStyle = P.C.RULE; c.lineWidth = 1; c.strokeRect(x + .5, y + .5, cw - 1, ch - 1);
      c.fillStyle = P.C.G; P.font(c, 600, 24); c.fillText(String(i + 1), x + 14, y + ph + 41);
      c.fillStyle = P.C.INK; P.font(c, 400, 25); P.wrap(c, cap(i) || '', x + 44, y + ph + 41, cw - 58, 30, 1);
    }
    P.foot(c, W, H);
  }
  $('png').onclick = function () { var n = imgs.filter(Boolean).length; if (!n) { P.say('said', '사진을 한 장 이상 골라 주세요.'); return; } P.fonts().then(function () { draw(); P.save(cv, 'sajin-daeji-' + $('date').value.trim() + '.png', 'said', 'photo'); }); };
  $('clear').onclick = function () { imgs = []; caps = []; cuts(); draw(); };
  cuts(); P.fonts().then(draw); draw();
})();
