# -*- coding: utf-8 -*-
"""집지니 참고 토큰(우리식 「같은 인물 유지」 장치) — 그림 프로그램 덧붙임 노드.

큐원 그림 고치기 공개 코드(아파치 2.0)를 읽고 원리를 우리 그림 모델(SDXL 계열)에 옮긴 것. 큐원의 코드·가중치는 쓰지 않음.
큐원이 인물을 지키는 원리(comfy_extras/nodes_qwen.py, comfy/ldm/qwen_image/model.py 에서 확인):
  ① 기준 그림을 글 읽는 모델에 작게(뜻) 넣고, ② 같은 그림을 잠재 공간 토큰으로 바꿔 그리는 중인 그림의 토큰 줄 뒤에 그대로 이어 붙인다(reference_latents).
  ③ 이어 붙인 기준 토큰은 「잡음 없는 상태(시간 0)」로 다뤄, 그리는 쪽이 주의(attention)로 기준 그림의 픽셀 수준 생김새를 직접 베껴 온다.
우리식: 기준 그림 잠재를 같은 묶음에 넣되 잡음이 안 섞이게 가려 두고(=시간 0), 자기 주의 층에서 그리는 그림이 기준 그림 토큰까지 함께 보게 한다.
  세기는 「어느 층에서·어느 구간까지」로 조절(자세는 앞 층·앞 구간에서 정해지므로 뒤 층·뒤 구간에만 걸면 자세는 뼈대를 따르고 옷·얼굴만 베낌).
"""
import torch


class JJRefTokens:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"model": ("MODEL",), "reference": ("LATENT",), "latent": ("LATENT",),
                             "where": (["all", "output", "middle_output", "input"], {"default": "output"}),
                             "start": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.01}),
                             "end": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01})},
                "optional": {"cond_only": ("BOOLEAN", {"default": True})}}

    RETURN_TYPES = ("MODEL", "LATENT")
    FUNCTION = "apply"
    CATEGORY = "jipjini"

    def apply(self, model, reference, latent, where="output", start=0.0, end=1.0, cond_only=True):
        m = model.clone()
        gen, ref = latent["samples"], reference["samples"][:1]
        if ref.shape[2:] != gen.shape[2:]:
            ref = torch.nn.functional.interpolate(ref, size=gen.shape[2:], mode="bilinear")
        n = gen.shape[0]; batch = n + 1          # 그리는 그림들 + 맨 뒤 기준 그림 1장(그리는 그림이 0번이라 씨앗이 같으면 잡음도 같음)
        ms = m.get_model_object("model_sampling")
        s_hi, s_lo = float(ms.percent_to_sigma(start)), float(ms.percent_to_sigma(end))
        allow = {"all": ("input", "middle", "output"), "output": ("output",), "middle_output": ("middle", "output"), "input": ("input",)}[where]

        def patch(q, k, v, extra):
            blk = extra.get("block") or ("", 0)
            sig = extra.get("sigmas")
            if blk[0] not in allow: return q, k, v
            if sig is not None and not (s_lo <= float(sig.max()) <= s_hi): return q, k, v
            if q.shape[0] % batch: return q, k, v            # 묶음 모양이 예상과 다르면 건드리지 않음
            cu = extra.get("cond_or_uncond") or []            # 묶음 차례: 0 = 지시어 쪽, 1 = 빼는 말 쪽
            k2 = torch.cat((k, k), dim=1)                     # 기본은 제 토큰을 두 번(=영향 없음)
            for i, o in enumerate(range(0, q.shape[0], batch)):
                # 2026-11-30 판23: 양쪽 모두 기준 그림을 보게 하니 그림이 하얗게 바램(지시어 쪽과 빼는 말 쪽이 같아져 안내가 힘을 잃음) → 지시어 쪽만
                if cond_only and i < len(cu) and cu[i] == 1: continue
                k2[o:o + n, q.shape[1]:] = q[o + n].unsqueeze(0)   # 그리는 그림은 기준 그림 토큰을 덧붙여 봄
            return q, k2, k2

        m.set_model_attn1_patch(patch)
        gm = latent.get("noise_mask")
        h, w = gen.shape[2], gen.shape[3]
        if gm is None: gm = torch.ones((n, 1, h, w), dtype=torch.float32)
        else:
            gm = gm.reshape((-1, 1, gm.shape[-2], gm.shape[-1])).float()
            gm = torch.nn.functional.interpolate(gm, size=(h, w), mode="bilinear")
            if gm.shape[0] < n: gm = gm.repeat((n + gm.shape[0] - 1) // gm.shape[0], 1, 1, 1)[:n]
        mask = torch.cat((gm, torch.zeros((1, 1, h, w), dtype=torch.float32)))   # 기준 그림 칸은 0 = 잡음 없이 그대로 둠
        return (m, {"samples": torch.cat((gen, ref.to(gen))), "noise_mask": mask})


NODE_CLASS_MAPPINGS = {"JJRefTokens": JJRefTokens}
NODE_DISPLAY_NAME_MAPPINGS = {"JJRefTokens": "집지니 참고 토큰"}
