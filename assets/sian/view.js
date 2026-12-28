/* 평형 시안 쪽의 집 전체 입체 보기 (2026-12-25) — 화면에 들어올 때 불러오고, 손가락·마우스로 돌린다. <div class="sv" data-glb="집.glb" data-v='{"전체":[눈,보는곳,화각]…}'> */
(function () {
  var box = document.querySelector('.sv'); if (!box) return;
  var V = JSON.parse(box.dataset.v), base = '/assets/vendor/three-r128', msg = box.querySelector('.svm'), started = false;
  // 표식(assets/watermark.js)은 화면에 굽는다. 못 불러오면 입체를 열지 않는다
  function js(u) { return new Promise(function (ok, no) { var s = document.createElement('script'); s.src = u; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); }
  function fail() { msg.textContent = '입체를 불러오지 못했습니다. 새로 고침해 주세요.'; }
  function start() {
    if (started) return; started = true; msg.textContent = '입체를 불러오는 중';
    (window.THREE ? Promise.resolve() : js(base + '.min.js')).then(function () { return js(base + '-orbit.js'); }).then(function () { return js(base + '-gltf.js'); }).then(function () { return window.JJMark ? 0 : js('/assets/watermark.js?v=20261228a'); }).then(build).catch(fail);
  }
  function build() {
    var T = window.THREE, r = new T.WebGLRenderer({ antialias: true }); r.setPixelRatio(Math.min(2, window.devicePixelRatio || 1)); r.outputEncoding = T.sRGBEncoding;
    var sc = new T.Scene(); sc.background = new T.Color(0xF6F7F4); sc.add(new T.HemisphereLight(0xffffff, 0xd9d6cf, .82)); var sun = new T.DirectionalLight(0xffffff, .42); sun.position.set(-6, 14, 9); sc.add(sun);
    var cam = new T.PerspectiveCamera(40, 1, .05, 200), c = new T.OrbitControls(cam, r.domElement); c.enablePan = false; c.enableDamping = false; c.maxDistance = 40;
    var MK = window.JJMark.gl(T, r);
    function draw() { r.render(sc, cam); MK.draw(); } c.addEventListener('change', draw);
    function size() { var w = box.clientWidth, h = box.clientHeight; if (!w || !h) return; r.setSize(w, h); MK.size(w, h); cam.aspect = w / h; fit(); draw(); }
    var now; function fit() { cam.fov = now ? now[2] * (now[3] && cam.aspect < 1.33 ? Math.min(1.75, 1.33 / cam.aspect) : 1) : 40; cam.updateProjectionMatrix(); }
    function go(k) { now = V[k]; var inside = !now[3]; c.minDistance = inside ? .2 : 3; c.maxPolarAngle = inside ? Math.PI * .62 : Math.PI * .49; c.enableZoom = !inside; c.rotateSpeed = inside ? -.35 : .8; cam.position.set.apply(cam.position, now[0]); c.target.set.apply(c.target, now[1]);
      if (inside) { var d = c.target.clone().sub(cam.position).setLength(.6); c.target.copy(cam.position).add(d); } fit(); c.update(); draw();
      box.parentNode.querySelectorAll('[data-go]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.go === k); }); }
    new T.GLTFLoader().load(box.dataset.glb, function (g) {
      g.scene.traverse(function (o) { if (!o.isMesh) return; [].concat(o.material).forEach(function (m) { m.metalness = Math.min(m.metalness, .2); m.side = T.DoubleSide; if (m.map) { m.map.anisotropy = 8; m.map.encoding = T.sRGBEncoding; } if (/^바닥/.test(m.name) && m.map) m.color.setRGB(1.5, 1.36, 1.2); }); });
      var line = new T.LineBasicMaterial({ color: 0x4E534B, transparent: true, opacity: .55 }), L = [];      // 흰 집이라 윤곽선을 얹음
      g.scene.traverse(function (o) { if (o.isMesh && /^(벽지|필름|문|상판)/.test([].concat(o.material)[0].name)) L.push(o); });
      L.forEach(function (o) { o.material.polygonOffset = true; o.material.polygonOffsetFactor = 1; o.material.polygonOffsetUnits = 1; o.add(new T.LineSegments(new T.EdgesGeometry(o.geometry, 40), line)); });
      sc.add(g.scene); box.insertBefore(r.domElement, box.firstChild); box.classList.add('on'); size(); go('전체'); box.dataset.ready = '1';
      if (window.ResizeObserver) new ResizeObserver(size).observe(box); else window.addEventListener('resize', size);
      box.parentNode.addEventListener('click', function (e) { var b = e.target.closest('[data-go]'); if (b) go(b.dataset.go); });
    }, function (e) { if (e.total) msg.textContent = '입체를 불러오는 중 ' + Math.round(e.loaded / e.total * 100) + '%'; }, fail);
  }
  if ('IntersectionObserver' in window) { var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); start(); } }, { rootMargin: '300px' }); io.observe(box); } else start();
})();
