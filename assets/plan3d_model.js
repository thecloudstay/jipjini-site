/* 집지니 입체 보기 — 스케치업과 같은 모양 (2026-12-28 대표 「입체=스케치업 넣도록 할 것」)
   tools/render/plan_glb.py 가 스케치업 변환과 같은 자료·같은 규칙으로 뽑은 .glb 를 그린다. 보기만 되고 치수 재기·고치기는 없다.
   plan3d.js 와 단추가 같다: var v = JJPlan3DModel.mount(요소, { url: 주소, id: 도면번호 }); v.setMode('orbit'|'walk'); v.top(); v.rotate(0.5); v.destroy();
   three.js 는 저장소의 r128(assets/vendor). plan3d.js 가 쓰는 다른 판과 섞이지 않게 window.THREE 를 잠깐 빌리고 되돌린다.
   도면 표식은 그림 안에 굽는다. 공통 표식(assets/watermark.js)이 있으면 그것을, 없으면 아래 plain() 을 쓴다(공통 표식이 자리 잡으면 plain() 은 지운다). */
(function (W) {
  'use strict';
  var BASE = (document.currentScript && document.currentScript.src || '').replace(/plan3d_model\.js.*$/, '') || '../assets/', KIT = null, INK = 0x4E534B;
  function js(u) { return new Promise(function (ok, no) { var s = document.createElement('script'); s.src = BASE + u; s.onload = ok; s.onerror = function () { no(new Error(u)); }; document.head.appendChild(s); }); }
  function kit() {
    if (KIT) return KIT; var old = W.THREE;
    var back = function () { if (old) W.THREE = old; else delete W.THREE; };
    var add = function (T, u) { return fetch(BASE + u).then(function (r) { if (!r.ok) throw new Error(u); return r.text(); }).then(function (c) { new Function('THREE', c)(T); }); };   // 두 도구는 쓸 때마다 THREE 라는 이름을 찾으므로, 이 판을 그 이름으로 묶어 준다
    KIT = js('vendor/three-r128.min.js').then(function () { var T = W.THREE; back(); return add(T, 'vendor/three-r128-orbit.js').then(function () { return add(T, 'vendor/three-r128-gltf.js'); }).then(function () { return T; }); });
    KIT.catch(function () { KIT = null; }); return KIT;
  }
  function mark() { return W.JJMark ? Promise.resolve(W.JJMark) : js('watermark.js?v=20261228a').then(function () { return W.JJMark || plain; }, function () { return plain; }); }
  var plain = { text: function (o) { var id = String(o && o.id || ''); return '집지니 jipjini.com' + (/^[A-Za-z][A-Za-z0-9_-]{2,31}$/.test(id) && /\d/.test(id) ? ' · ' + id : '') + ' · ' + new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10); },
    gl: function (T, r, o) {
      var c = document.createElement('canvas'), sc = new T.Scene(), cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), mt = new T.MeshBasicMaterial({ transparent: true, depthTest: false, depthWrite: false }); sc.add(new T.Mesh(new T.PlaneGeometry(2, 2), mt));
      return { size: function (w, h) { c.width = w * 2; c.height = h * 2; var g = c.getContext('2d'), t = plain.text(o), f = Math.max(20, Math.max(w, h) / 27); g.translate(w, h); g.rotate(-Math.PI / 6); g.font = '600 ' + f + "px 'IBM Plex Sans KR',sans-serif"; g.textAlign = 'center'; g.globalAlpha = .12; g.fillStyle = '#1C1F1B'; var L = g.measureText(t).width + f * 3, R = w + h; for (var j = -Math.ceil(R / f / 5); j * f * 5 < R; j++) for (var i = -Math.ceil(R / L) - 1; i * L < R; i++) g.fillText(t, (i + (j % 2 ? .5 : 0)) * L, j * f * 5); if (mt.map) mt.map.dispose(); mt.map = new T.CanvasTexture(c); mt.map.generateMipmaps = false; mt.map.minFilter = T.LinearFilter; mt.map.encoding = T.sRGBEncoding; mt.needsUpdate = true; }, draw: function () { r.render(sc, cam); } };
    } };
  // 파일 그대로거나, 고객 열쇠 통로가 주는 { ok, 자료: 글자로 바꾼 파일 }
  function open(b) {
    var u = new Uint8Array(b); if (u[0] === 0x67 && u[1] === 0x6C && u[2] === 0x54 && u[3] === 0x46) return b;
    var j = JSON.parse(new TextDecoder().decode(u)); if (!j || !j.ok || !j.자료) throw new Error((j && j.err) || '입체 자료 없음'); var s = atob(j.자료), o = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) o[i] = s.charCodeAt(i); return o.buffer;
  }
  function mount(el, opt) {
    var api = { mode: 'orbit', ready: false, setMode: function (m) { want = m; }, rotate: function () {}, top: function () { want = 'top'; }, destroy: function () { dead = true; el.innerHTML = ''; } }, dead = false, want = '';
    var say = function (t) { el.innerHTML = ''; var p = document.createElement('p'); p.style.cssText = 'margin:0;padding:24px;color:#6B7067;font-size:14px'; p.setAttribute('role', 'status'); p.textContent = t; el.appendChild(p); };
    say('입체를 불러오는 중입니다');
    Promise.all([kit(), mark(), fetch(opt.url, { referrerPolicy: 'no-referrer', credentials: 'omit' }).then(function (r) { if (!r.ok) throw new Error('자료 ' + r.status); return r.arrayBuffer(); }).then(open)]).then(function (v) {
      return new Promise(function (ok, no) { new v[0].GLTFLoader().parse(v[2], '', function (g) { ok([v[0], g.scene, v[1]]); }, no); });
    }).then(function (v) { if (!dead) build(v[0], v[1], v[2]); }).catch(function (e) { if (!dead) { say('입체를 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.'); api.fail = String(e && e.message || e); if (opt.onFail) opt.onFail(e); } });
    function build(T, home, JM) {
      el.innerHTML = ''; var r = new T.WebGLRenderer({ antialias: true }), dom = r.domElement, sc = new T.Scene(), cam = new T.PerspectiveCamera(40, 1, .05, 400); r.outputEncoding = T.sRGBEncoding; r.autoClear = false; r.setPixelRatio(Math.min(2, W.devicePixelRatio || 1));
      dom.style.cssText = 'display:block;width:100%;touch-action:none;cursor:grab'; dom.setAttribute('role', 'img'); dom.setAttribute('aria-label', '우리 집 입체'); el.appendChild(dom);
      sc.background = new T.Color(0xF6F7F4); sc.add(new T.HemisphereLight(0xffffff, 0xd9d6cf, .82)); var sun = new T.DirectionalLight(0xffffff, .42); sun.position.set(-6, 14, 9); sc.add(sun); sc.add(home);
      var floors = [], roofs = [], inside = [], line = new T.LineBasicMaterial({ color: INK, transparent: true, opacity: .5 }), E = {};
      home.children.forEach(function (n) {
        var k = n.name.replace(/_\d+$/, ''); if (k === '천장') { n.visible = false; roofs.push(n); }
        n.traverse(function (o) {
          if (!o.isMesh) return; o.material.side = T.DoubleSide; if (k === '바닥' || k === '칸') { o.material = o.material.clone(); o.userData = n.userData; floors.push(o); }
          if (/^(벽체|문|창|가구|기구|마감)$/.test(k)) { var id = o.geometry.uuid; E[id] = E[id] || new T.EdgesGeometry(o.geometry, 35); o.material.polygonOffset = true; o.material.polygonOffsetFactor = 1; o.material.polygonOffsetUnits = 1; o.userData.edge = 1; }
        });
        { var add = []; n.traverse(function (o) { if (o.isMesh && o.userData.edge) add.push(o); }); add.forEach(function (o) { var l = new T.LineSegments(E[o.geometry.uuid], line); if (k === '마감') { l.visible = false; inside.push(l); } o.add(l); }); }
      });
      var bx = new T.Box3().setFromObject(home), sz = bx.getSize(new T.Vector3()), orb = new T.OrbitControls(cam, dom), MK = JM.gl(T, r, { id: opt.id }), w = 1, h = 1;
      orb.enableDamping = false; orb.minDistance = 2; orb.maxDistance = 160; orb.maxPolarAngle = Math.PI * .49; orb.screenSpacePanning = false; orb.addEventListener('change', draw);
      // 방 이름표: 화면 화소 크기 그대로. 겹치면 좁은 방 것을 뺀다
      var over = new T.Scene(), ocam = new T.OrthographicCamera(0, 1, 0, 1, -1, 1), tags = floors.filter(function (o) { return o.userData.방; }).sort(function (a, b) { return b.userData.넓이 - a.userData.넓이; }).map(function (o) {
        var u = o.userData, t = u.방, a = u.넓이.toFixed(1) + '㎡', c = document.createElement('canvas'), g = c.getContext('2d'), q = 3, F = "px 'IBM Plex Sans KR',sans-serif"; g.font = '600 ' + 13 * q + F; var tw = Math.max(g.measureText(t).width, 40 * q) / q + 10;
        c.width = Math.ceil(tw * q); c.height = 34 * q; g.textAlign = 'center'; g.lineJoin = 'round'; g.lineWidth = 4 * q; g.strokeStyle = 'rgba(255,255,255,.92)'; g.fillStyle = '#1C1F1B';
        [['600 ' + 13 * q, t, 14], ['400 ' + 12 * q, a, 29]].forEach(function (s) { g.font = s[0] + F; g.strokeText(s[1], c.width / 2, s[2] * q); g.fillText(s[1], c.width / 2, s[2] * q); });
        var x = new T.CanvasTexture(c); x.minFilter = T.LinearFilter; x.generateMipmaps = false; x.encoding = T.sRGBEncoding; var m = new T.Mesh(new T.PlaneGeometry(tw, 34), new T.MeshBasicMaterial({ map: x, transparent: true, depthTest: false, side: T.DoubleSide })); m.scale.y = -1; over.add(m); return { m: m, w: tw, at: new T.Vector3().fromArray(u.자리), o: o };
      });
      var st = { mode: 'orbit', yaw: 0, pitch: -.05, x: 0, z: 0, drag: null, pick: null };
      function place() { if (st.mode !== 'walk') return; cam.position.set(st.x, 1.55, st.z); cam.lookAt(st.x + Math.sin(st.yaw) * Math.cos(st.pitch), 1.55 + Math.sin(st.pitch), st.z + Math.cos(st.yaw) * Math.cos(st.pitch)); }
      function draw() {
        if (dead) return; r.clear(); r.render(sc, cam);
        if (st.mode !== 'walk') { var used = []; tags.forEach(function (t) { var p = t.at.clone().project(cam), x = (p.x + 1) / 2 * w, y = (1 - p.y) / 2 * h, b = [x - t.w / 2, y - 17, x + t.w / 2, y + 17]; t.m.visible = p.z < 1 && b[0] > 0 && b[2] < w && b[1] > 0 && b[3] < h && !used.some(function (u) { return b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1]; }); if (t.m.visible) { used.push(b); t.m.position.set(Math.round(x), Math.round(y), 0); } }); r.render(over, ocam); }
        MK.draw();
      }
      // 집이 화면에 꽉 차게: 여덟 모서리가 다 들어올 때까지 물러난다
      function look(dir) {
        var c = new T.Vector3((bx.min.x + bx.max.x) / 2, .4, (bx.min.z + bx.max.z) / 2), d = new T.Vector3().fromArray(dir).normalize(); orb.target.copy(c); for (var D = 4; D < 150; D += .4) { cam.position.copy(c).addScaledVector(d, D); if (whole(c)) break; } orb.update(); draw();
      }
      function whole(c) {
        var P = []; [bx.min.x, bx.max.x].forEach(function (x) { [bx.min.z, bx.max.z].forEach(function (z) { [0, 2.4].forEach(function (y) { P.push(new T.Vector3(x, y, z)); }); }); });
        cam.lookAt(c); cam.updateMatrixWorld(); return P.every(function (p) { var q = p.clone().project(cam); return q.z < 1 && Math.abs(q.x) < .95 && Math.abs(q.y) < .95; });
      }
      function mode(m, fov) { st.mode = m; api.mode = m; orb.enabled = m !== 'walk'; roofs.concat(inside).forEach(function (o) { o.visible = m === 'walk'; }); cam.fov = fov || (m === 'walk' ? 62 : 40); cam.near = m === 'walk' ? .05 : 1; cam.updateProjectionMatrix(); pad.style.display = m === 'walk' ? 'flex' : 'none'; }
      var ray = new T.Raycaster(), down = new T.Vector3(0, -1, 0), on = function (x, z) { ray.set(new T.Vector3(x, .5, z), down); return ray.intersectObjects(floors, false).length > 0; };
      function step(f, s) { for (var i = 0; i < 8; i++) { var x = st.x + (Math.sin(st.yaw) * f - Math.cos(st.yaw) * s) * .05, z = st.z + (Math.cos(st.yaw) * f + Math.sin(st.yaw) * s) * .05; if (!on(x, z)) break; st.x = x; st.z = z; } place(); draw(); }   // 바닥이 있는 곳만 디딘다(벽을 뚫지 않게)
      function pick(e) {
        var b = dom.getBoundingClientRect(); ray.setFromCamera(new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), cam); var hit = ray.intersectObjects(floors, false).filter(function (x) { return x.object.userData.방; })[0];
        if (st.pick) st.pick.material.emissive.setHex(0); st.pick = hit ? hit.object : null; if (st.pick) st.pick.material.emissive.setHex(0x0B2E14); var u = st.pick && st.pick.userData; cap.textContent = u ? u.방 + ' ' + u.넓이.toFixed(1) + '㎡ (약 ' + (u.넓이 / 3.3058).toFixed(1) + '평)' + (u.천장 ? ', 천장 높이 ' + (u.천장 / 1000).toFixed(2) + 'm' : '') : HINT; draw();
      }
      dom.addEventListener('pointerdown', function (e) { st.drag = { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, id: e.pointerId }; if (st.mode === 'walk') { try { dom.setPointerCapture(e.pointerId); } catch (_c) {} } });
      dom.addEventListener('pointermove', function (e) { var d = st.drag; if (!d || st.mode !== 'walk' || e.pointerId !== d.id) return; st.yaw += (e.clientX - d.x) * .006; st.pitch = Math.max(-1.2, Math.min(1.2, st.pitch + (e.clientY - d.y) * .004)); d.x = e.clientX; d.y = e.clientY; place(); draw(); });
      dom.addEventListener('pointerup', function (e) { var d = st.drag; st.drag = null; if (d && e.pointerId === d.id && st.mode !== 'walk' && Math.hypot(e.clientX - d.x0, e.clientY - d.y0) < 6) pick(e); }); dom.addEventListener('pointercancel', function () { st.drag = null; });
      var key = function (e) { if (st.mode !== 'walk') return; var m = { ArrowUp: [1, 0], KeyW: [1, 0], ArrowDown: [-1, 0], KeyS: [-1, 0], ArrowLeft: [0, -1], KeyA: [0, -1], ArrowRight: [0, 1], KeyD: [0, 1] }[e.code]; if (m && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '')) { e.preventDefault(); step(m[0], m[1]); } }; W.addEventListener('keydown', key);
      var HINT = '방을 누르면 이름과 넓이가 나옵니다', cap = document.createElement('p'); cap.className = 'pl3dcap'; cap.setAttribute('role', 'status'); cap.style.cssText = 'margin:0;padding:10px 12px;font-size:14px;line-height:1.6;color:#1C1F1B;border-top:1px solid #DCDFD8'; cap.textContent = HINT;
      var pad = document.createElement('div'); pad.style.cssText = 'display:none;gap:6px;padding:8px'; [['앞으로', 1, 0], ['뒤로', -1, 0], ['왼쪽', 0, -1], ['오른쪽', 0, 1]].forEach(function (s) { var b = document.createElement('button'); b.type = 'button'; b.textContent = s[0]; b.style.cssText = 'flex:1;min-height:44px;border:1px solid #1C1F1B;border-radius:4px;background:#fff;color:#1C1F1B;font:inherit;font-size:14px;font-weight:600'; b.addEventListener('click', function () { step(s[1], s[2]); }); pad.appendChild(b); }); el.appendChild(pad); el.appendChild(cap);
      function size() { var n = el.clientWidth; if (!n) return false; var v = Math.round(n < 560 ? n * .92 : Math.min(n * .66, 620)); if (n === w && v === h) return false; w = n; h = v; r.setSize(w, h, false); dom.style.height = h + 'px'; cam.aspect = w / h; cam.updateProjectionMatrix(); ocam.right = w; ocam.bottom = h; ocam.updateProjectionMatrix(); MK.size(w, h); return true; }
      var start = floors.filter(function (o) { return /거실/.test(o.userData.방 || ''); })[0] || floors.filter(function (o) { return o.userData.방; })[0]; if (start) { st.x = start.userData.자리[0]; st.z = start.userData.자리[2]; }
      // 걷기는 가장 멀리 트인 쪽을 보고 시작한다
      for (var a = 0, best = 0; a < 24; a++) { var y = a * Math.PI / 12, L = 0; while (L < 12 && on(st.x + Math.sin(y) * L, st.z + Math.cos(y) * L)) L += .2; if (L > best) { best = L; st.yaw = y; } }
      api.setMode = function (m) { cap.style.display = m === 'walk' ? 'none' : ''; if (m === 'walk') { mode('walk'); place(); draw(); } else { mode('orbit'); look([-.45, 1.45, 1.25]); } };
      api.top = function () { cap.style.display = ''; mode('orbit', 12); look([0, 1, .0015]); };
      api.rotate = function (d) { if (st.mode === 'walk') { st.yaw -= d; place(); draw(); return; } var was = whole(orb.target), o = cam.position.clone().sub(orb.target).applyAxisAngle(new T.Vector3(0, 1, 0), d); cam.position.copy(orb.target).add(o); for (var i = 0; was && i < 40 && !whole(orb.target); i++) cam.position.copy(orb.target).add(o.multiplyScalar(1.03)); orb.update(); draw(); };   // 다 보이던 집은 돌려도 다 보이게
      var ro = null; if (W.ResizeObserver) { ro = new ResizeObserver(function () { if (size()) { place(); draw(); } }); ro.observe(el); }
      api.destroy = function () { dead = true; W.removeEventListener('keydown', key); if (ro) ro.disconnect(); orb.dispose(); sc.traverse(function (o) { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); tags.forEach(function (t) { t.m.material.map.dispose(); t.m.material.dispose(); t.m.geometry.dispose(); }); r.dispose(); if (r.forceContextLoss) r.forceContextLoss(); el.innerHTML = ''; };
      size(); api.ready = true; api.info = { 방: tags.length, 크기: [sz.x, sz.y, sz.z], 표식: JM.text({ id: opt.id }) }; if (want === 'top') api.top(); else api.setMode(want || 'orbit');
    }
    return api;
  }
  W.JJPlan3DModel = { mount: mount };
})(window);
