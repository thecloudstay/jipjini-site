# -*- coding: utf-8 -*-
"""집지니 「읽은 결과 보관」 노드 — 글 읽는 모델이 만든 조건(지시문+기준 그림을 읽은 결과)을 파일로 두었다가 다시 쓴다.

왜: 큐원 2511 은 글 읽는 모델(약 9GB)과 그리는 본체(약 20GB)를 한 장마다 번갈아 올려야 해서, 메모리가 모자란 컴퓨터에서는
넣고 빼는 데 시간이 다 간다. 읽기를 먼저 몰아서 끝내고 파일로 남기면, 그릴 때는 본체만 올려 두면 된다. 같은 지시문은 다시 안 읽는다.
파일에는 숫자 묶음(텐서)과 글자만 담고, 읽을 때도 그것만 허용한다(weights_only=True).
"""
import os
import torch
import folder_paths


def _dir():
    d = os.path.join(folder_paths.get_output_directory(), "jj_cond"); os.makedirs(d, exist_ok=True); return d


def _plain(v):
    if isinstance(v, torch.Tensor): return v.detach().cpu()
    if isinstance(v, (list, tuple)): return [_plain(x) for x in v]
    if isinstance(v, dict): return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (str, int, float, bool)) or v is None: return v
    return None   # 그 밖의 것은 담지 않음


class JJSaveCond:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"conditioning": ("CONDITIONING",), "name": ("STRING", {"default": "cond"})}}
    RETURN_TYPES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = "jipjini"

    def save(self, conditioning, name):
        p = os.path.join(_dir(), os.path.basename(name) + ".pt")
        torch.save([[_plain(c[0]), {k: v for k, v in _plain(c[1]).items() if v is not None}] for c in conditioning], p + ".tmp")
        os.replace(p + ".tmp", p)
        return {"ui": {"text": [os.path.basename(p)]}}


class JJLoadCond:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"name": ("STRING", {"default": "cond"})}}
    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "load"
    CATEGORY = "jipjini"

    @classmethod
    def IS_CHANGED(cls, name):
        p = os.path.join(_dir(), os.path.basename(name) + ".pt")
        return os.path.getmtime(p) if os.path.exists(p) else 0

    def load(self, name):
        data = torch.load(os.path.join(_dir(), os.path.basename(name) + ".pt"), map_location="cpu", weights_only=True)
        return ([[c[0], dict(c[1])] for c in data],)


class JJSaveLatent:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"latent": ("LATENT",), "name": ("STRING", {"default": "latent"})}}
    RETURN_TYPES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = "jipjini"

    def save(self, latent, name):
        p = os.path.join(_dir(), os.path.basename(name) + ".lat.pt")
        torch.save({k: v for k, v in _plain(latent).items() if v is not None}, p + ".tmp"); os.replace(p + ".tmp", p)
        return {"ui": {"text": [os.path.basename(p)]}}


class JJLoadLatent:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"name": ("STRING", {"default": "latent"})}}
    RETURN_TYPES = ("LATENT",)
    FUNCTION = "load"
    CATEGORY = "jipjini"

    @classmethod
    def IS_CHANGED(cls, name):
        p = os.path.join(_dir(), os.path.basename(name) + ".lat.pt")
        return os.path.getmtime(p) if os.path.exists(p) else 0

    def load(self, name):
        return (dict(torch.load(os.path.join(_dir(), os.path.basename(name) + ".lat.pt"), map_location="cpu", weights_only=True)),)


class _OnceClip:
    """긍정 쪽 읽기 결과를 부정 쪽에도 그대로 돌려준다(읽는 모델은 한 번만 돈다). 부정 쪽 결과는 그리기에서 안 쓴다."""
    def __init__(self, clip): self._c = clip; self._r = None
    def tokenize(self, *a, **k): return self._c.tokenize(*a, **k)
    def encode_from_tokens_scheduled(self, tokens, *a, **k):
        if self._r is None: self._r = self._c.encode_from_tokens_scheduled(tokens, *a, **k)
        return self._r
    def __getattr__(self, n): return getattr(self._c, n)


class JJTextEncodeQwenImage21Once:
    @classmethod
    def INPUT_TYPES(cls):
        opt = {"image_%d" % i: ("IMAGE",) for i in range(1, 17)}
        return {"required": {"clip": ("CLIP",), "prompt": ("STRING", {"multiline": True, "default": ""}),
                             "resolution": ("INT", {"default": 0, "min": 0, "max": 4096, "step": 32})},
                "optional": dict({"vae": ("VAE",)}, **opt)}
    RETURN_TYPES = ("CONDITIONING", "CONDITIONING", "LATENT")
    FUNCTION = "run"
    CATEGORY = "jipjini"

    def run(self, clip, prompt, resolution=0, vae=None, **kw):
        from comfy_extras.nodes_qwen import TextEncodeQwenImage21 as N
        imgs = {k: v for k, v in kw.items() if k.startswith("image_") and v is not None}
        def go(c):
            o = N.execute(c, prompt, "", vae=vae, resolution=resolution, images=imgs)
            r = getattr(o, "args", None) or getattr(o, "result", None) or tuple(o)
            return tuple(r)
        try:
            return go(_OnceClip(clip))
        except Exception as e:
            print("[집지니] 읽기 한 번 노드 실패, 원래 방식으로 읽음:", str(e)[:200], flush=True)
            return go(clip)


NODE_CLASS_MAPPINGS = {"JJSaveCond": JJSaveCond, "JJLoadCond": JJLoadCond, "JJSaveLatent": JJSaveLatent, "JJLoadLatent": JJLoadLatent, "JJTextEncodeQwenImage21Once": JJTextEncodeQwenImage21Once}
NODE_DISPLAY_NAME_MAPPINGS = {"JJSaveCond": "집지니 읽은 결과 보관", "JJLoadCond": "집지니 읽은 결과 불러오기", "JJSaveLatent": "집지니 빈 그림판 보관", "JJLoadLatent": "집지니 빈 그림판 불러오기"}
