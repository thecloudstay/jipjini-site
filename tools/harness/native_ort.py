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
    def __init__(self, threads=1):
        self.S = []; self.th = threads; self.by = {}

    def handle(self, route):
        q = route.request; b = q.post_data_buffer or b''
        try:
            if q.url.endswith('create'):
                h = hash(b)
                if h not in self.by:
                    o = ort.SessionOptions(); o.intra_op_num_threads = self.th; o.inter_op_num_threads = 1; o.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                    self.S.append(ort.InferenceSession(b, o, providers=['CPUExecutionProvider'])); self.by[h] = len(self.S) - 1
                i = self.by[h]; s = self.S[i]
                return route.fulfill(status=200, body=json.dumps({'id': i, 'i': [x.name for x in s.get_inputs()], 'o': [x.name for x in s.get_outputs()]}))
            n, i = struct.unpack('<II', b[:8]); H = json.loads(b[8:8 + n]); p = 8 + n; F = {}
            for k, ty, d, ln in H: F[k] = np.frombuffer(b, TY[ty], ln // np.dtype(TY[ty]).itemsize, p).reshape(d); p += ln
            s = self.S[i]; O = s.run(None, F); R = []; P = []
            for x, a in zip(s.get_outputs(), O): a = np.ascontiguousarray(a); R.append([x.name, a.dtype.name, list(a.shape), a.nbytes]); P.append(a.tobytes())
            j = json.dumps(R).encode(); route.fulfill(status=200, content_type='application/octet-stream', body=struct.pack('<I', len(j)) + j + b''.join(P))
        except Exception as e:
            route.fulfill(status=500, body=str(e)[:200])

    def attach(self, page, vendor_js):
        s = open(vendor_js, encoding='utf-8').read(); a = 'static async create(t,e,r,i){'
        assert s.count(a) == 2, s.count(a)
        s = s.replace(a, a + 'if(globalThis.__NORT)return globalThis.__NORT.create(t,e);')
        page.route('**/__nort/*', self.handle)
        page.route('**/vendor/jjvendor.js*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=s))
        page.add_init_script(JS)
