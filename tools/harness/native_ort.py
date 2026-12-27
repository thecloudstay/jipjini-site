# -*- coding: utf-8 -*-
"""방 읽기 도구(plan_tools.js)의 글자 인식 추론만 브라우저 웹어셈블리 대신 파이썬 추론 실행기(처리 장치)로 돌린다.
   모형 파일·앞뒤 처리·방 나누기는 그대로라 결과가 같고 훨씬 빠르다."""
import json, os, struct, numpy as np, onnxruntime as ort
TY = {'float32': np.float32, 'int64': np.int64, 'int32': np.int32, 'uint8': np.uint8}
JS = r"""(() => { const enc = s => new TextEncoder().encode(s);
  const call = async (path, body) => { const r = await fetch('/__nort/' + path, { method: 'POST', body: body }); if (!r.ok) throw new Error('nort ' + r.status + ' ' + (await r.text()).slice(0, 200)); return new Uint8Array(await r.arrayBuffer()); };
  globalThis.__NORT = { create: async (m) => { let b = m; if (typeof m === 'string') b = new Uint8Array(await (await fetch(m)).arrayBuffer()); else if (m instanceof ArrayBuffer) b = new Uint8Array(m);
      const o = JSON.parse(new TextDecoder().decode(await call('create', b)));
      return { inputNames: o.i, outputNames: o.o, release: async () => {}, run: async (feeds) => { const H = [], parts = []; for (const k in feeds) { const t = feeds[k]; H.push([k, t.type, Array.from(t.dims), t.data.byteLength]); parts.push(new Uint8Array(t.data.buffer, t.data.byteOffset, t.data.byteLength)); }
          const h = enc(JSON.stringify(H)); const L = new Uint8Array(8); new DataView(L.buffer).setUint32(0, h.length, true); new DataView(L.buffer).setUint32(4, o.id, true);
          const u = await call('run', new Blob([L, h, ...parts])); const n = new DataView(u.buffer).getUint32(0, true), R = JSON.parse(new TextDecoder().decode(u.slice(4, 4 + n))); let p = 4 + n; const out = {};
          for (const [k, ty, d, len] of R) { const b2 = u.slice(p, p + len); p += len; const A = { float32: Float32Array, int64: BigInt64Array, int32: Int32Array, uint8: Uint8Array }[ty]; out[k] = { data: new A(b2.buffer), dims: d, type: ty }; } return out; } }; } }; })()"""


class Native:
    """제 컴퓨터 안 작은 서버 하나: 도구 파일(글자 인식 모형 등)을 내주고 추론 요청을 받는다. dirs: 도구 파일을 찾을 폴더들"""
    def __init__(self, dirs, threads=1):
        import http.server, threading
        self.S = []; self.th = threads; self.by = {}; self.sec = 0.0; self.n = 0; me = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *a): pass

            def out(self, code, b, ct='application/octet-stream'):
                self.send_response(code); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)

            def do_GET(self):
                p = self.path.split('?')[0]
                if p == '/': return self.out(200, b'<!doctype html><meta charset="utf-8"><title>.</title>', 'text/html')
                n = p.split('/assets/')[-1]
                for d in dirs:
                    for f in (os.path.join(d, *n.split('/')), os.path.join(d, n.split('/')[-1])):
                        if '..' not in n and os.path.isfile(f):
                            b = open(f, 'rb').read()
                            if n.endswith('jjvendor.js'):
                                a = b'static async create(t,e,r,i){'; assert b.count(a) == 2
                                b = b.replace(a, a + b'if(globalThis.__NORT)return globalThis.__NORT.create(t,e);')
                            return self.out(200, b, 'application/javascript' if n.endswith('js') else 'application/octet-stream')
                self.out(404, b'')

            def do_POST(self):
                b = self.rfile.read(int(self.headers['Content-Length']))
                try: self.out(200, me.create(b) if self.path.endswith('create') else me.run(b))
                except Exception as e: self.out(500, str(e)[:200].encode())
        self.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = 'http://127.0.0.1:%d/' % self.srv.server_port

    def create(self, b):
        h = hash(b)
        if h not in self.by:
            o = ort.SessionOptions(); o.intra_op_num_threads = self.th; o.inter_op_num_threads = 1; o.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            self.S.append(ort.InferenceSession(b, o, providers=['CPUExecutionProvider'])); self.by[h] = len(self.S) - 1
        i = self.by[h]; s = self.S[i]
        return json.dumps({'id': i, 'i': [x.name for x in s.get_inputs()], 'o': [x.name for x in s.get_outputs()]}).encode()

    def run(self, b):
        import time
        n, i = struct.unpack('<II', b[:8]); H = json.loads(b[8:8 + n]); p = 8 + n; F = {}
        for k, ty, d, ln in H: F[k] = np.frombuffer(b, TY[ty], ln // np.dtype(TY[ty]).itemsize, p).reshape(d); p += ln
        s = self.S[i]; t = time.time(); O = s.run(None, F); self.sec += time.time() - t; self.n += 1; R = []; P = []
        for x, a in zip(s.get_outputs(), O): a = np.ascontiguousarray(a); R.append([x.name, a.dtype.name, list(a.shape), a.nbytes]); P.append(a.tobytes())
        j = json.dumps(R).encode(); return struct.pack('<I', len(j)) + j + b''.join(P)

    def page(self, page, tool_files):
        """빈 쪽을 열고 도구를 올린다"""
        page.add_init_script(JS); page.goto(self.url, wait_until='domcontentloaded'); page.evaluate("u => { window.JJ_ASSET_BASE = u + 'assets/'; }", self.url)
        for f in tool_files: page.add_script_tag(content=open(f, encoding='utf-8').read())
        page.wait_for_function('() => window.JJPlanTools', timeout=60000)
