(function () {
  var P = JJPro, q = P.$('q'), items = [].slice.call(document.querySelectorAll('.terms li')), heads = [].slice.call(document.querySelectorAll('#list h2')), sent = 0;
  P.$('groups').innerHTML = heads.map(function (h) { return '<a href="#' + h.id + '">' + h.childNodes[1].textContent.trim() + '</a>'; }).join('');
  function run() {
    var k = q.value.trim().toLowerCase(), n = 0;
    items.forEach(function (li) { var on = !k || li.getAttribute('data-k').indexOf(k) >= 0 || li.textContent.toLowerCase().indexOf(k) >= 0; li.hidden = !on; if (on) n++; });
    heads.forEach(function (h) { var ul = h.nextElementSibling; var any = ul.querySelector('li:not([hidden])'); h.hidden = ul.hidden = !any; });
    P.$('cnt').textContent = k ? ('「' + q.value.trim() + '」 ' + n + '개') : (items.length + '개');
    P.$('none').hidden = n > 0; P.$('groups').hidden = !!k;
    if (k && !sent) { sent = 1; P.ev('pro_search', { tool: 'terms' }); }
    if (k && !n) P.ev('pro_search_none', { tool: 'terms', term: k.slice(0, 20) });   /* 못 찾은 말 → 자가 개선 고리가 용어를 더한다 */
  }
  var t; q.addEventListener('input', function () { clearTimeout(t); t = setTimeout(run, 250); });
  var m = location.search.match(/[?&]q=([^&]+)/); if (m) { q.value = decodeURIComponent(m[1]); run(); }
})();
