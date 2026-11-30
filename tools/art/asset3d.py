# -*- coding: utf-8 -*-
r"""받아 온 자산 → 우리 덧칠 조건 그림(깊이·윤곽) — 입체 자산은 3각도 또는 컷 장면에 끼워 넣기, 그림 자산은 윤곽 틀(2026-12-01).

순서: asset_fetch.py 로 받은 자산(자산창고 대장) → 여기서 깊이·윤곽 → painter.py 「가판」(90년대 레트로 0.7 + 셀 채색 0.35)이 깊이·윤곽 조건으로 덧칠.
 - 입체(glTF·glb·obj): 넘파이로 직접 투영해 굽는다(블렌더 없이, 대표 컴퓨터 그림 프로그램 파이썬에 있는 넘파이·필로우만).
   fbx·blend·드라코 압축 glTF 는 블렌더(D:\art_train\blender\blender.exe, art_setup 「동작도구」가 깖)가 있으면 glb 로 바꿔 읽음(창 없이).
   좌표: glTF 는 y 가 위·앞이 +z → 우리(scene3d)는 z 가 위·앞이 남쪽(나침반 180). 단위는 미터.
   소품 단독: 정면·비스듬(위에서 조금)·옆 3각도, 화면의 약 62% 를 채우게 거리를 맞춤.
       내놓는 것: <앞이름>_<각도>_깊이.png(1/거리, 가까울수록 밝음, 바탕 0) · _윤곽.png(검은 바탕 흰 선: 바깥선·접힌 모서리·앞뒤 끊김)
                 · _마스크.png · _음영.png(검수용 회색 그림) · <앞이름>_모음.png
   장면 끼워 넣기: scene3d.py 배치 파일의 한 장을 같은 카메라로 다시 풀고(scene3d_bg.bg_render_z — 두 파일은 고치지 않고 빌려 씀),
       「가구」 상자 하나를 자산으로 바꾸거나 새 자리에 놓아 배경 깊이와 앞뒤를 가려 합친다.
       내놓는 것: <장id>_자산깊이.png · _자산윤곽.png · _자산마스크.png · _자산.json(자리·배율·앞쪽·보이는 비율)
 - 그림(2D): 원본을 흰 바탕 정사각형에 맞춰 「밑그림」, 선·경계만 뽑아 「윤곽」 — 대표가 정한 「윤곽은 붙잡고 선은 다시 긋기」(덧칠 세기 0.7 안팎).
 - 이용 조건: 쓸 때마다 자산 대장 「쓰임」에 회차·방식을 더하고(asset_fetch.mark_used), 표기 의무 자산이면 출처표기_목록.txt 가 저절로 갱신.
   원본 모양이 결과에 남는 정도: 입체 → 깊이·윤곽(표면 질감·색 없이 형태만) = 낮음 · 그림 → 밑그림 덧칠 0.7 = 높음(CC0·공공영역만 기본 허용).

  python asset3d.py 3각도 <자산파일> <출력 앞이름> [크기]
  python asset3d.py 끼워넣기 <배치.json> <장id> <넣기.json> <출력 폴더>
  python asset3d.py 윤곽2d <그림> <출력 앞이름> [크기]
  python asset3d.py 자체검사
"""
import json, math, os, struct, subprocess, sys, time
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ART = os.environ.get("JJ_ART") or r"D:\art_train"
NEAR = 0.01
NOWIN = 0x08000000 if os.name == "nt" else 0
ANGLES = {   # 이름: (카메라가 선 나침반 방위, 내려보는 각) — 자산 앞은 남쪽(180)
    "정면": (180.0, 12.0), "비스듬": (140.0, 28.0), "옆": (90.0, 10.0)}
VIEW_TAG = {"정면": "front view", "비스듬": "three-quarter view, seen from slightly above", "옆": "side view"}

# ── 읽기 ─────────────────────────────────────────────────────────────────────────
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

def _quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])

def _node_mat(n):
    if "matrix" in n: return np.array(n["matrix"], float).reshape(4, 4).T   # glTF 는 열 우선
    M = np.eye(4)
    S = np.diag(list(n.get("scale", [1, 1, 1])) + [1.0])
    R = np.eye(4); R[:3, :3] = _quat_mat(n.get("rotation", [0, 0, 0, 1]))
    T = np.eye(4); T[:3, 3] = n.get("translation", [0, 0, 0])
    return T @ R @ S @ M

def load_gltf(path):
    """glTF·glb → (꼭짓점 N×3, 삼각형 M×3). 형상만(질감·재질 무시). 드라코 압축이면 RuntimeError."""
    raw = open(path, "rb").read(); bins = {}
    if raw[:4] == b"glTF":
        off = 12; js = None
        while off + 8 <= len(raw):
            ln, typ = struct.unpack_from("<II", raw, off); chunk = raw[off + 8: off + 8 + ln]; off += 8 + ln
            if typ == 0x4E4F534A: js = json.loads(chunk.decode("utf-8"))
            elif typ == 0x004E4942: bins[0] = chunk
        G = js
    else:
        G = json.loads(raw.decode("utf-8"))
    if "KHR_draco_mesh_compression" in (G.get("extensionsUsed") or []): raise RuntimeError("드라코 압축 — 블렌더로 바꿔 읽어야 함")
    base = os.path.dirname(os.path.abspath(path))
    def buf(i):
        if i in bins: return bins[i]
        b = G["buffers"][i]; uri = b.get("uri", "")
        if uri.startswith("data:"):
            import base64; bins[i] = base64.b64decode(uri.split(",", 1)[1])
        else:
            p = os.path.normpath(os.path.join(base, uri.replace("%20", " ")))
            if not p.startswith(base): raise RuntimeError("버퍼 경로가 자산 폴더 밖")
            bins[i] = open(p, "rb").read()
        return bins[i]
    def acc(i):
        a = G["accessors"][i]; bv = G["bufferViews"][a["bufferView"]]; dt = np.dtype(CT[a["componentType"]]); nc = NC[a["type"]]
        b = buf(bv["buffer"]); o = bv.get("byteOffset", 0) + a.get("byteOffset", 0); cnt = a["count"]
        st = bv.get("byteStride") or dt.itemsize * nc
        if st == dt.itemsize * nc: arr = np.frombuffer(b, dt, cnt * nc, o).reshape(cnt, nc)
        else: arr = np.stack([np.frombuffer(b, dt, nc, o + k * st) for k in range(cnt)])
        return arr.astype(np.float64) if dt == np.float32 else arr.astype(np.int64)
    Vs, Fs, n0 = [], [], 0
    def walk(ni, M):
        nonlocal n0
        n = G["nodes"][ni]; M = M @ _node_mat(n)
        if "mesh" in n:
            for pr in G["meshes"][n["mesh"]]["primitives"]:
                if pr.get("mode", 4) != 4 or "POSITION" not in pr.get("attributes", {}): continue
                v = acc(pr["attributes"]["POSITION"]); v = (np.c_[v, np.ones(len(v))] @ M.T)[:, :3]
                f = acc(pr["indices"]).reshape(-1, 3) if "indices" in pr else np.arange(len(v)).reshape(-1, 3)
                Vs.append(v); Fs.append(f + n0); n0 += len(v)
        for c in n.get("children", []): walk(c, M)
    sc = G.get("scenes", [{"nodes": list(range(len(G.get("nodes", []))))}])[G.get("scene", 0)]
    for ni in sc.get("nodes", []): walk(ni, np.eye(4))
    if not Vs: raise RuntimeError("삼각형 형상 없음")
    return np.concatenate(Vs), np.concatenate(Fs).astype(np.int64)

def load_obj(path):
    V, F = [], []
    for line in open(path, encoding="utf-8", errors="ignore"):
        t = line.split()
        if not t: continue
        if t[0] == "v": V.append([float(x) for x in t[1:4]])
        elif t[0] == "f":
            ix = [int(x.split("/")[0]) for x in t[1:]]
            ix = [i - 1 if i > 0 else len(V) + i for i in ix]
            for k in range(1, len(ix) - 1): F.append([ix[0], ix[k], ix[k + 1]])
    return np.array(V, float), np.array(F, np.int64)

def blender_exe():
    p = os.path.join(ART, "blender", "blender.exe")
    return p if os.path.exists(p) else None

def to_glb_with_blender(src, dst):
    """블렌더로 fbx·blend·드라코 glTF → glb(창 없이). 블렌더가 없으면 RuntimeError."""
    bl = blender_exe()
    if not bl: raise RuntimeError("블렌더 없음 — art_setup.py 동작도구 를 먼저(이 형식은 넘파이만으로 못 읽음)")
    ext = os.path.splitext(src)[1].lower()
    imp = {".fbx": "bpy.ops.import_scene.fbx(filepath=s)", ".blend": "bpy.ops.wm.open_mainfile(filepath=s)",
           ".gltf": "bpy.ops.import_scene.gltf(filepath=s)", ".glb": "bpy.ops.import_scene.gltf(filepath=s)", ".obj": "bpy.ops.wm.obj_import(filepath=s)"}[ext]
    code = ("import bpy,sys;s=sys.argv[sys.argv.index('--')+1];d=sys.argv[sys.argv.index('--')+2];"
            + ("" if ext == ".blend" else "bpy.ops.wm.read_factory_settings(use_empty=True);") + imp
            + ";bpy.ops.export_scene.gltf(filepath=d,export_format='GLB',export_materials='NONE',export_animations=False)")
    subprocess.run([bl, "-b", "--python-expr", code, "--", src, dst], capture_output=True, timeout=600, creationflags=NOWIN)
    if not os.path.exists(dst): raise RuntimeError("블렌더 변환 실패")
    return dst

def load_mesh(path):
    """자산 파일 → 우리 좌표(z 위, 앞 = 남쪽 -y, 미터)의 (V, F)."""
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext in (".gltf", ".glb"): V, F = load_gltf(path)
        elif ext == ".obj": V, F = load_obj(path)
        else: raise RuntimeError("넘파이로 못 읽는 형식")
    except RuntimeError:
        V, F = load_gltf(to_glb_with_blender(path, os.path.splitext(path)[0] + "_변환.glb"))
    V = np.c_[V[:, 0], -V[:, 2], V[:, 1]]   # glTF·obj(y 위, 앞 +z) → 우리(z 위, 앞 -y)
    keep = (F >= 0).all(1) & (F < len(V)).all(1)
    return V, F[keep]

# ── 카메라(scene3d.Cam 과 같은 규약: proj = W/2 + fp·(d·r)/z, H/2 - fp·(d·u)/z) ─────────
class Cam:
    def __init__(self, C, L, vfov, W, H):
        self.C = np.asarray(C, float); self.L = np.asarray(L, float); self.vfov = vfov; self.W, self.H = W, H; self.update()
    def update(self):
        f = self.L - self.C; f /= np.linalg.norm(f); up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.985 else np.array([0, 1.0, 0])
        r = np.cross(f, up); r /= np.linalg.norm(r); self.f, self.r, self.u = f, r, np.cross(r, f)
        self.fp = (self.H / 2) / math.tan(math.radians(self.vfov) / 2)

def compass(deg):
    a = math.radians(deg); return np.array([math.sin(a), math.cos(a), 0.0])

def raster(V, F, cam, W, H):
    """삼각형 → (Z 미터(맞은 것 없음 inf), 면 번호(-1), 면 법선 M×3). 원근 맞춘 1/z 보간. 아주 작은 삼각형은 한 점으로."""
    P = V - cam.C; x = P @ cam.r; y = P @ cam.u; z = P @ cam.f
    with np.errstate(divide="ignore", invalid="ignore"):
        sx = W / 2 + cam.fp * x / z; sy = H / 2 - cam.fp * y / z; iz = 1.0 / z
    T = V[F]; N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); N /= (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
    IZ = np.zeros((H, W)); FID = np.full((H, W), -1, np.int64)
    ok = (z[F] > NEAR).all(1)
    X = sx[F]; Y = sy[F]; Q = iz[F]
    x0 = np.clip(np.floor(X.min(1) - 0.5), 0, W - 1).astype(int); x1 = np.clip(np.ceil(X.max(1) - 0.5), 0, W - 1).astype(int)
    y0 = np.clip(np.floor(Y.min(1) - 0.5), 0, H - 1).astype(int); y1 = np.clip(np.ceil(Y.max(1) - 0.5), 0, H - 1).astype(int)
    vis = ok & (X.max(1) >= 0) & (X.min(1) <= W) & (Y.max(1) >= 0) & (Y.min(1) <= H)
    for i in np.nonzero(vis)[0]:
        ax, bx, cx = X[i]; ay, by, cy = Y[i]
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-9: continue
        xs = np.arange(x0[i], x1[i] + 1) + 0.5; ys = np.arange(y0[i], y1[i] + 1) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((bx - gx) * (cy - gy) - (cx - gx) * (by - gy)) / area
        w1 = ((cx - gx) * (ay - gy) - (ax - gx) * (cy - gy)) / area
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            if x1[i] - x0[i] <= 1 and y1[i] - y0[i] <= 1:   # 화소 가운데를 못 덮는 작은 삼각형 → 무게중심 한 점(구멍 방지)
                px = int(np.clip((ax + bx + cx) / 3, 0, W - 1)); py = int(np.clip((ay + by + cy) / 3, 0, H - 1)); q = Q[i].mean()
                if q > IZ[py, px]: IZ[py, px] = q; FID[py, px] = i
            continue
        q = w0 * Q[i, 0] + w1 * Q[i, 1] + w2 * Q[i, 2]
        sub = IZ[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]; fs = FID[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]
        win = m & (q > sub); sub[win] = q[win]; fs[win] = i
    Z = np.where(IZ > 0, 1.0 / np.maximum(IZ, 1e-12), np.inf)
    return Z, FID, N

def edges(Z, FID, N, crease_deg=38.0, jump=0.035, thick=2):
    """검은 바탕 흰 선: 바깥선 + 접힌 모서리(면 법선 차) + 앞뒤 끊김(깊이 차)."""
    H, W = Z.shape; m = FID >= 0; e = np.zeros((H, W), bool); cs = math.cos(math.radians(crease_deg))
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, H - dy), slice(0, W - dx)); b = (slice(dy, H), slice(dx, W))
        ma, mb = m[a], m[b]
        sil = ma != mb
        both = ma & mb
        fa, fb = FID[a], FID[b]
        dot = np.abs(np.einsum("ijk,ijk->ij", N[np.maximum(fa, 0)], N[np.maximum(fb, 0)]))
        cre = both & (fa != fb) & (dot < cs)
        za, zb = np.where(both, Z[a], 1), np.where(both, Z[b], 1)
        jmp = both & (np.abs(za - zb) / np.minimum(za, zb) > jump)
        hit = sil | cre | jmp
        e[a] |= hit; e[b] |= hit & ~mb if False else hit
    for _ in range(max(0, thick - 1)):
        e2 = e.copy(); e2[:, 1:] |= e[:, :-1]; e2[1:, :] |= e[:-1, :]; e = e2
    return np.where(e, 255, 0).astype(np.uint8)

def depth_img(Z, valid=None, gamma=1.0):
    """1/거리 → 0~255(대상만으로 정규화, 바탕 0) — scene3d_bg._depth 와 같은 꼴."""
    valid = np.isfinite(Z) if valid is None else valid
    if not valid.any(): return np.zeros(Z.shape, np.uint8)
    inv = np.where(valid, 1.0 / np.where(valid, Z, 1.0), 0); v = inv[valid]
    lo, hi = np.percentile(v, 1), v.max()
    d = 20 + 235 * np.clip((inv - lo) / (hi - lo + 1e-9), 0, 1) ** gamma
    return np.where(valid, d, 0).astype(np.uint8)

def shade_img(FID, N, cam):
    L = -cam.f * 0.6 + cam.u * 0.6 - cam.r * 0.5; L /= np.linalg.norm(L)
    s = np.abs(N @ L); g = np.where(FID >= 0, 70 + 170 * s[np.maximum(FID, 0)], 255)
    return g.astype(np.uint8)

# ── 소품 3각도 ────────────────────────────────────────────────────────────────────
def frame_cam(V, az, elev, W, H, fill=0.62, vfov=30.0):
    """대상이 화면 짧은 변의 fill 만큼을 채우고 가운데 오게 카메라를 맞춤(두 번 고쳐 맞춤)."""
    c = (V.min(0) + V.max(0)) / 2; R = np.linalg.norm(V.max(0) - V.min(0)) / 2 + 1e-6
    d = R / (fill * math.tan(math.radians(vfov) / 2))
    dirv = compass(az) * math.cos(math.radians(elev)) + np.array([0, 0, math.sin(math.radians(elev))])
    cam = Cam(c + dirv * d, c, vfov, W, H)
    for _ in range(3):
        P = V - cam.C; z = P @ cam.f; sx = W / 2 + cam.fp * (P @ cam.r) / z; sy = H / 2 - cam.fp * (P @ cam.u) / z
        ext = max((sx.max() - sx.min()) / W, (sy.max() - sy.min()) / H)
        mx, my = (sx.max() + sx.min()) / 2 - W / 2, (sy.max() + sy.min()) / 2 - H / 2
        zc = float(np.median(z))
        cam.L = cam.L + cam.r * mx / cam.fp * zc - cam.u * my / cam.fp * zc; cam.C = cam.C + cam.r * mx / cam.fp * zc - cam.u * my / cam.fp * zc
        cam.update()
        k = ext / fill
        cam.C = cam.L + (cam.C - cam.L) * k; cam.update()
    return cam

def views(mesh_path, out_prefix, size=1024, angles=("정면", "비스듬", "옆"), yaw=0.0):
    """소품 단독 3각도 → [{각도, 깊이, 윤곽, 마스크, 음영, 화면비율, 걸린초}]."""
    t0 = time.time(); V, F = load_mesh(mesh_path)
    if yaw: V = rotate_yaw(V, yaw)
    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)) or ".", exist_ok=True)
    out = []
    for nm in angles:
        az, el = ANGLES[nm]; t = time.time()
        cam = frame_cam(V, az, el, size, size)
        Z, FID, N = raster(V, F, cam, size, size)
        p = f"{out_prefix}_{nm}"
        Image.fromarray(np.stack([depth_img(Z)] * 3, -1)).save(p + "_깊이.png")
        Image.fromarray(edges(Z, FID, N, thick=3 if size >= 1024 else 2)).save(p + "_윤곽.png")
        Image.fromarray(np.where(FID >= 0, 255, 0).astype(np.uint8)).save(p + "_마스크.png")
        Image.fromarray(shade_img(FID, N, cam)).save(p + "_음영.png")
        out.append({"각도": nm, "지시어각도": VIEW_TAG[nm], "깊이": p + "_깊이.png", "윤곽": p + "_윤곽.png", "마스크": p + "_마스크.png",
                    "음영": p + "_음영.png", "화면비율": round(float((FID >= 0).mean()), 4), "걸린초": round(time.time() - t, 2)})
    sheet(out, out_prefix + "_모음.png")
    return {"면수": int(len(F)), "꼭짓점": int(len(V)), "크기m": [round(float(x), 3) for x in (V.max(0) - V.min(0))], "각도": out,
            "걸린초": round(time.time() - t0, 2)}

def sheet(rows, path, cell=256):
    ks = ("음영", "깊이", "윤곽"); im = Image.new("RGB", (cell * len(ks), cell * len(rows)), "white")
    for i, r in enumerate(rows):
        for j, k in enumerate(ks):
            im.paste(Image.open(r[k]).convert("RGB").resize((cell, cell)), (j * cell, i * cell))
    im.save(path)

def rotate_yaw(V, deg):
    """나침반 방향으로 시계 방향 deg 돌림((sin a, cos a) → (sin(a+deg), cos(a+deg)))."""
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return np.c_[V[:, 0] * c + V[:, 1] * s, -V[:, 0] * s + V[:, 1] * c, V[:, 2]]

# ── 컷 장면에 끼워 넣기 ──────────────────────────────────────────────────────────
def place(V, it, box=None, cam_pos=None):
    """자산을 장면 자리로: 크기(높이 또는 바꿀 상자에 맞춤) → 앞쪽(나침반 또는 「카메라」) → 바닥 가운데를 자리에."""
    V = V - np.r_[(V.min(0)[:2] + V.max(0)[:2]) / 2, V.min(0)[2]]
    ext = V.max(0) - V.min(0) + 1e-9
    if it.get("높이"): s = float(it["높이"]) / ext[2]
    elif it.get("배율"): s = float(it["배율"])
    elif box is not None:
        bx, by, bz = (list(box.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]
        s = min(bz / ext[2], max(bx, by) / max(ext[0], ext[1]), min(bx, by) / min(ext[0], ext[1]))
    else: s = 1.0
    V = V * s
    xy = it.get("자리") or (box or {}).get("자리") or [0, 0]; z0 = float(it.get("바닥", (box or {}).get("바닥", 0.0)))
    front = it.get("앞쪽", "카메라")
    if front == "카메라" and cam_pos is not None:
        d = np.asarray(cam_pos, float)[:2] - np.asarray(xy[:2], float); front = math.degrees(math.atan2(d[0], d[1])) % 360
    elif not isinstance(front, (int, float)): front = 180.0
    V = rotate_yaw(V, float(front) - 180.0)   # 처음 앞 = 남쪽(180) → 원하는 나침반 쪽
    return V + np.array([float(xy[0]), float(xy[1]), z0]), {"배율": round(float(s), 4), "앞쪽": round(float(front), 1), "자리": list(xy[:2]), "바닥": z0}

def insert(list_path, shot_id, items, out_dir, mesh_loader=load_mesh):
    """items: [{"자산파일" 또는 "대장": [창고, id], "대신할가구": 종류, "자리": [x,y], "바닥", "높이", "앞쪽"}]."""
    import scene3d as S, scene3d_bg as B
    shots = [s for s in S.load_shots(list_path) if str(s.get("id")) == str(shot_id)]
    if not shots: raise ValueError(f"장 {shot_id} 없음")
    shot = shots[0]; prev = (S.W, S.H); S.set_screen(S.screen_of(shot))
    try:
        scene, cam, *_ = S.build(shot)
        od = bool((shot.get("방") or {}).get("야외"))
        rep = {it.get("대신할가구") for it in items if it.get("대신할가구")}
        furn = scene.get("가구") or []
        boxes = {n: fu for fu in furn for n in (fu.get("종류"), fu.get("이름")) if n in rep}
        scene_bg = dict(scene, 가구=[fu for fu in furn if fu.get("종류") not in rep and fu.get("이름") not in rep])
        _dep, _edge, ID, Z = B.bg_render_z(scene_bg, cam, od, ())
        H, W = Z.shape
        AZ = np.full((H, W), np.inf); AID = np.full((H, W), -1, np.int64); AE = np.zeros((H, W), np.uint8); rec = []
        for k, it in enumerate(items):
            V, F = mesh_loader(it["자산파일"])
            V, info = place(V, it, boxes.get(it.get("대신할가구")), cam.C)
            z, fid, N = raster(V, F, cam, W, H)
            e = edges(z, fid, N, thick=2)
            win = z < AZ; AZ[win] = z[win]; AID[win] = k; AE = np.where(win, e, AE)
            rec.append(dict(info, 자산=it.get("이름") or os.path.basename(it["자산파일"]), 대신한가구=it.get("대신할가구"), 면수=int(len(F))))
        vis = AZ < Z
        Zc = np.where(vis, AZ, Z); ID2 = np.where(vis, 100000 + AID, ID)
        valid = (ID2 >= 0) & np.isfinite(Zc)
        dep = depth_img(Zc, valid, B.OUT_GAMMA if od else 1.0)
        edge = np.maximum(B._edges(ID2), np.where(vis, AE, 0)).astype(np.uint8)
        pre = os.path.join(out_dir, str(shot_id)); os.makedirs(out_dir, exist_ok=True)
        Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_자산깊이.png")
        Image.fromarray(edge).save(pre + "_자산윤곽.png")
        Image.fromarray(np.where(vis, 255, 0).astype(np.uint8)).save(pre + "_자산마스크.png")
        for k, r in enumerate(rec):
            tot = int((AID == k).sum()); r["보이는화소"] = int(((AID == k) & vis).sum()); r["가려진비율"] = round(1 - r["보이는화소"] / max(1, tot), 3)
        res = {"장": shot_id, "화면": [W, H], "넣은자산": rec, "깊이": pre + "_자산깊이.png", "윤곽": pre + "_자산윤곽.png", "마스크": pre + "_자산마스크.png"}
        json.dump(res, open(pre + "_자산.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return res
    finally: S.set_screen(prev)

# ── 그림(2D) 자산 → 밑그림·윤곽 ──────────────────────────────────────────────────
def outline2d(src, out_prefix, size=1024, pad=0.12, thr=None):
    """원본을 흰 바탕 정사각형(여백 12%)에 맞춘 밑그림 + 선 윤곽(어두운 선 ∪ 밝기 경계). → (밑그림, 윤곽)."""
    im = Image.open(src); im.load()
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); im = bg
    im = im.convert("RGB"); w, h = im.size; s = size * (1 - 2 * pad) / max(w, h)
    im = im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
    base = Image.new("RGB", (size, size), "white"); base.paste(im, ((size - im.width) // 2, (size - im.height) // 2))
    g = np.asarray(base.convert("L"), float)
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = (g[:, 2:] - g[:, :-2]) / 2; gy[1:-1, :] = (g[2:, :] - g[:-2, :]) / 2
    mag = np.hypot(gx, gy)
    t = thr if thr is not None else max(18.0, float(np.percentile(mag[mag > 2], 85)) if (mag > 2).any() else 18.0)
    line = (mag > t) | (g < 70)
    e = line.copy(); e[:, 1:] |= line[:, :-1]; e[1:, :] |= line[:-1, :]
    os.makedirs(os.path.dirname(os.path.abspath(out_prefix)) or ".", exist_ok=True)
    base.save(out_prefix + "_밑그림.png"); Image.fromarray(np.where(e, 255, 0).astype(np.uint8)).save(out_prefix + "_윤곽.png")
    return out_prefix + "_밑그림.png", out_prefix + "_윤곽.png"

# ── 그림 주문(painter.py 형식) ─────────────────────────────────────────────────────
GAPAN = [["공개:90년대레트로", 0.7], ["공개:셀채색", 0.35]]   # 「가판」
COMMON = ("no humans, still life, solo, centered, white background, simple background, 1990s (style), retro artstyle, anime screencap, "
          "cel animation, anime coloring, colored lineart, thin outlines, muted colors, pastel colors, faded colors")
NEG = ("lowres, text, error, cropped, worst quality, low quality, signature, watermark, username, blurry, multiple views, realistic, 3d, render, photo, "
       "photorealistic, gradient background, colored background, gradient, soft shading, sketch, drop shadow, sticker, clip art, vector art, icon, logo, "
       "glossy, shiny, vibrant, saturated, neon colors, character, 1girl, 1boy, humans, text")

def order_3d(oid, what, view, depth, edge, seed, animal=False):
    return {"id": oid, "공통": COMMON.replace("still life", "animal focus" if animal else "still life"), "지시어_추가": f"{what}, {view}",
            "크기": [1024, 1024], "씨앗": seed, "학습파일": GAPAN, "빼는말_통째": NEG, "얼굴고침": False, "색맞춤": False, "재질문장": False,
            "깊이": {"그림": depth, "세기": 0.6, "끝": 0.7}, "윤곽": {"그림": edge, "세기": 0.55, "끝": 0.6},
            "비고": "입체 자산 → 깊이·윤곽 조건으로 처음부터 그림(원본 표면·색은 안 씀)"}

def order_2d(oid, what, base, edge, seed, strength=0.7, animal=False):
    return {"id": oid, "공통": COMMON.replace("still life", "animal focus" if animal else "still life"), "지시어_추가": what,
            "크기": [1024, 1024], "씨앗": seed, "학습파일": GAPAN, "빼는말_통째": NEG, "얼굴고침": False, "색맞춤": False, "재질문장": False,
            "윤곽": {"그림": edge, "세기": 0.6, "끝": 0.6}, "_인형색": base, "인형세기": strength,
            "비고": f"그림 자산 → 윤곽 붙잡고 밑그림 위에 덧칠 {strength}(painter 의 밑그림 덧그리기 길 「_인형색」·「인형세기」를 빌려 씀)"}

# ── 자체 검사(망·그림 프로그램 없이) ────────────────────────────────────────────────
def _box(c, s):
    c = np.asarray(c, float); s = np.asarray(s, float) / 2
    V = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * s + c
    F = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
    return V, np.array(F)

def _chair_gltf_space():
    """glTF 좌표(y 위, 앞 +z)의 의자: 앉는 판 + 등받이(뒤 = -z) + 다리 4."""
    parts = [_box([0, 0.45, 0], [0.45, 0.05, 0.45]), _box([0, 0.75, -0.2], [0.45, 0.6, 0.05])]
    for x in (-0.2, 0.2):
        for z in (-0.2, 0.2): parts.append(_box([x, 0.21, z], [0.04, 0.42, 0.04]))
    Vs, Fs, n = [], [], 0
    for V, F in parts: Vs.append(V); Fs.append(F + n); n += len(V)
    return np.concatenate(Vs), np.concatenate(Fs)

def write_glb(V, F, path):
    v = V.astype(np.float32).tobytes(); f = F.astype(np.uint32).tobytes()
    G = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "translation": [0, 0, 0]}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
         "buffers": [{"byteLength": len(v) + len(f)}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(v)}, {"buffer": 0, "byteOffset": len(v), "byteLength": len(f)}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(V), "type": "VEC3", "min": V.min(0).tolist(), "max": V.max(0).tolist()},
                       {"bufferView": 1, "componentType": 5125, "count": F.size, "type": "SCALAR"}]}
    js = json.dumps(G).encode(); js += b" " * (-len(js) % 4); bn = v + f; bn += b"\0" * (-len(bn) % 4)
    with open(path, "wb") as o:
        o.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bn)))
        o.write(struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bn), 0x004E4942) + bn)

def self_test(out_dir=None):
    import tempfile
    d = out_dir or tempfile.mkdtemp(prefix="asset3d_"); ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    V, F = _chair_gltf_space(); g = os.path.join(d, "의자.glb"); write_glb(V, F, g)
    with open(os.path.join(d, "의자.obj"), "w") as o:
        for v in V: o.write("v %f %f %f\n" % tuple(v))
        for f in F: o.write("f %d %d %d\n" % tuple(f + 1))
    # glTF(바깥 .bin + 부모·자식 마디 이동) — 폴리헤이븐이 주는 꼴
    vb = V.astype(np.float32).tobytes(); fb = F.astype(np.uint16).tobytes(); open(os.path.join(d, "의자2.bin"), "wb").write(vb + fb)
    json.dump({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
               "nodes": [{"children": [1], "translation": [0, 0.5, 0]}, {"mesh": 0, "translation": [0, -0.5, 0]}],
               "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}], "buffers": [{"uri": "의자2.bin", "byteLength": len(vb) + len(fb)}],
               "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(vb)}, {"buffer": 0, "byteOffset": len(vb), "byteLength": len(fb)}],
               "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(V), "type": "VEC3"}, {"bufferView": 1, "componentType": 5123, "count": F.size, "type": "SCALAR"}]},
              open(os.path.join(d, "의자2.gltf"), "w", encoding="utf-8"), ensure_ascii=False)
    Vt, Ft = load_mesh(os.path.join(d, "의자2.gltf"))
    Vg, Fg = load_mesh(g); Vo, Fo = load_mesh(os.path.join(d, "의자.obj"))
    must(np.allclose(Vt, Vg, atol=1e-5) and len(Ft) == len(Fg), "glTF(바깥 .bin·마디 이동·16비트 번호)도 같은 형상")
    must(np.allclose(Vg, Vo, atol=1e-5) and len(Fg) == len(Fo) == len(F), "glb·obj 읽기가 같은 형상")
    must(abs(Vg[:, 2].min()) < 1e-6 and abs(Vg[:, 2].max() - 1.05) < 1e-5, "y 위 → z 위로 바꿈(의자 높이 1.05m)")
    must(Vg[:, 1].max() > 0.2 and Vg[:, 1].max() < 0.25, "등받이(glTF 뒤 = -z)가 우리 좌표 북쪽(+y)으로 감 — 앞은 남쪽")
    r = views(g, os.path.join(d, "의자"), size=512)
    for a in r["각도"]:
        dep = np.asarray(Image.open(a["깊이"]))[..., 0]; e = np.asarray(Image.open(a["윤곽"])); m = np.asarray(Image.open(a["마스크"])) > 0
        must(0.03 < a["화면비율"] < 0.6 and (dep[m] > 0).all() and (dep[~m] == 0).all(), f"{a['각도']}: 대상만 깊이(바탕 0), 화면비율 {a['화면비율']}")
        must(e.max() == 255 and (e > 0).mean() < 0.2, f"{a['각도']}: 윤곽 선 있음(선 비율 {(e > 0).mean():.3f})")
        ys, xs = np.nonzero(m)
        must(abs((xs.min() + xs.max()) / 2 - 256) < 40 and abs((ys.min() + ys.max()) / 2 - 256) < 40, f"{a['각도']}: 가운데 놓임")
    # 정면에서 앉는 판 앞쪽이 등받이보다 가깝게(밝게)
    front = r["각도"][0]; dep = np.asarray(Image.open(front["깊이"]))[..., 0].astype(int)
    cam = frame_cam(Vg, *ANGLES["정면"], 512, 512)
    def at(p):
        q = np.asarray(p) - cam.C; z = q @ cam.f
        return int(256 + cam.fp * (q @ cam.r) / z), int(256 - cam.fp * (q @ cam.u) / z)
    sx, sy = at([0, -0.21, 0.455]); bx, by = at([0, 0.2, 0.95])
    must(dep[sy, sx] > dep[by, bx] > 0, f"정면: 앞 다리 위(앉는 판 앞) {dep[sy, sx]} > 등받이 윗부분 {dep[by, bx]} (가까울수록 밝음)")
    must(r["걸린초"] < 30, f"3각도 굽는 시간 {r['걸린초']}초(512 화소, 면 {r['면수']})")
    # 큰 형상 속도: 구(약 2만 면) 1024 3각도
    n = 100; th, ph = np.meshgrid(np.linspace(0, np.pi, n), np.linspace(0, 2 * np.pi, n), indexing="ij")
    Vs = np.c_[(np.sin(th) * np.cos(ph)).ravel(), np.cos(th).ravel(), (np.sin(th) * np.sin(ph)).ravel()]
    Fs = [[i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n] for i in range(n - 1) for j in range(n)] + \
         [[i * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n] for i in range(n - 1) for j in range(n)]
    sp = os.path.join(d, "구.glb"); write_glb(Vs, np.array(Fs), sp)
    t = time.time(); rs = views(sp, os.path.join(d, "구"), size=1024); dt = time.time() - t
    m = np.asarray(Image.open(rs["각도"][0]["마스크"])) > 0
    must(m.mean() > 0.2 and not (m[400:600, 400:600] == 0).any(), f"구 {len(Fs)}면 1024 화소 3각도 {dt:.1f}초 · 구멍 없음")
    # 장면에 끼워 넣기: scene3d 배치의 식탁 상자를 의자 자산으로 바꿈(두 파일은 빌려 쓰기만)
    try:
        import scene3d as S, scene3d_bg as B
        shot = {"id": "안", "화면": [576, 432], "방": {"가로": 5.0, "세로": 4.0, "높이": 2.4},
                "가구": [{"종류": "식탁", "자리": [2.5, 2.85], "크기": [1.4, 0.8, 0.75]}, {"종류": "의자", "자리": [1.6, 2.6], "크기": [0.45, 0.45, 1.05]}],
                "인물": [{"누구": "sin", "자리": [1.8, 1.55], "몸방향": 61, "자세": "서기"}],
                "카메라": {"크기": "전신", "각도": "눈높이", "보는대상": ["sin"], "방위": 180}}
        lp = os.path.join(d, "배치.json"); json.dump([shot], open(lp, "w", encoding="utf-8"), ensure_ascii=False)
        res = insert(lp, "안", [{"자산파일": g, "대신할가구": "의자", "이름": "시험의자"}], d)
        mk = np.asarray(Image.open(res["마스크"])) > 0; dep = np.asarray(Image.open(res["깊이"]))[..., 0]; e = np.asarray(Image.open(res["윤곽"]))
        must(mk.sum() > 50 and (dep[mk] > 0).all(), f"끼워 넣기: 의자가 보임({int(mk.sum())}화소)·깊이 있음")
        must(abs(res["넣은자산"][0]["배율"] - 1.0) < 0.05, f"끼워 넣기: 같은 크기 상자에 맞춘 배율 {res['넣은자산'][0]['배율']}")
        must((e[mk] > 0).any() and e.max() == 255, "끼워 넣기: 자산 윤곽이 배경 윤곽에 합쳐짐")
        res2 = insert(lp, "안", [{"자산파일": g, "자리": [2.5, 3.6], "높이": 1.0, "이름": "식탁뒤"}], d)
        must(0.2 < res2["넣은자산"][0]["가려진비율"] < 0.95, f"끼워 넣기: 식탁 뒤에 둔 자산은 식탁에 가려짐({res2['넣은자산'][0]['가려진비율']})")
    except ImportError as ex:
        must(False, f"scene3d 를 못 불러 끼워 넣기 검사 못 함 {ex}")
    # 그림(2D) 윤곽
    im = Image.new("RGBA", (300, 200), (0, 0, 0, 0)); a = np.zeros((200, 300, 4), np.uint8); a[50:150, 60:240] = [200, 120, 60, 255]; a[95:105, 60:240] = [20, 20, 20, 255]
    Image.fromarray(a, "RGBA").save(os.path.join(d, "그림.png"))
    b, ed = outline2d(os.path.join(d, "그림.png"), os.path.join(d, "그림"), 512)
    E = np.asarray(Image.open(ed)) > 0; Bm = np.asarray(Image.open(b).convert("L"))
    must(Bm[0, 0] == 255 and Bm[256, 256] < 100 and E.any() and E.mean() < 0.1, "그림 자산: 투명 바탕 → 흰 바탕 밑그림, 선 윤곽")
    o3 = order_3d("자산-의자-정면", "a wooden chair", VIEW_TAG["정면"], "a.png", "b.png", 1)
    o2 = order_2d("자산-개-1", "a dog", "c.png", "d.png", 2)
    must(o3["학습파일"] == GAPAN and o3["깊이"]["그림"] == "a.png" and not o3.get("인물"), "주문: 가판·깊이·윤곽(인물 없음)")
    must(o2["인형세기"] == 0.7 and o2["_인형색"] == "c.png" and "깊이" not in o2, "주문: 그림 자산은 밑그림 덧칠 0.7 + 윤곽")
    try:
        import painter
        R = {"단계": {"완성": {"w": 1024, "h": 1024, "steps": 28, "cfg": 5.0}}}
        o3b = dict(o3, 깊이={"그림": front["깊이"]}, 윤곽={"그림": front["윤곽"]})
        wf, pos, neg = painter.workflow(o3b, "완성", R, [])
        got = painter.add_controls(wf, o3b, R, union_ok=True)
        must(got == ["깊이", "윤곽"], f"painter 가 소품 주문의 깊이·윤곽 조건을 붙임 {got}")
        o2b = dict(o2, _인형색=b)
        wf2, _, _ = painter.workflow(o2b, "완성", R, [])
        must(wf2["5"]["inputs"]["denoise"] == 0.7 and "19" in wf2, "painter 가 그림 자산 밑그림을 0.7 로 덧칠(밑그림 덧그리기 길)")
    except ImportError as ex:
        print("  (painter 를 못 불러 조립 검사는 건너뜀)", ex)
    print("자체 검사 통과" if ok else "자체 검사 실패", flush=True)
    return ok

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사": sys.exit(0 if self_test(a[1] if len(a) > 1 else None) else 1)
    if a[0] == "3각도": print(json.dumps(views(a[1], a[2], int(a[3]) if len(a) > 3 else 1024), ensure_ascii=False, indent=1))
    elif a[0] == "끼워넣기": print(json.dumps(insert(a[1], a[2], json.load(open(a[3], encoding="utf-8")), a[4]), ensure_ascii=False, indent=1))
    elif a[0] == "윤곽2d": print(outline2d(a[1], a[2], int(a[3]) if len(a) > 3 else 1024))
