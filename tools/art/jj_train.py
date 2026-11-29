# -*- coding: utf-8 -*-
r"""학습 도구(sd-scripts sdxl_train_network) 를 그대로 부르되, 한 가지만 더한다 — 2026-11-30.

글 이해 부분(텍스트 인코더 두 개, 일반 메모리 약 3GB)은 설명 글을 미리 계산한 뒤로는 학습에 쓰이지 않는다(우리는 그림 부분만 학습).
그런데 학습 도구는 견본 그림용으로 끝까지 일반 메모리에 붙잡아 둔다. 미리 계산이 끝나는 즉시 내려놓아 램을 비운다.
끄려면 환경 변수 JJ_FREE_TE=0. train_style.py 가 이 파일로 학습을 부르고, 실패하면 끄고 다시 부른다.
"""
import gc, os, sys

SD = os.environ.get("JJ_SD", r"D:\art_train\sd-scripts")
sys.path.insert(0, SD)
os.chdir(SD)
import sdxl_train_network as M  # noqa: E402

_orig = M.SdxlNetworkTrainer.cache_text_encoder_outputs_if_needed

def _free_after_cache(self, args, accelerator, unet, vae, text_encoders, dataset, weight_dtype):
    _orig(self, args, accelerator, unet, vae, text_encoders, dataset, weight_dtype)
    if os.environ.get("JJ_FREE_TE", "1") == "1" and args.cache_text_encoder_outputs and args.network_train_unet_only:
        for t in text_encoders:
            t.to("meta")          # 모양만 남기고 값은 버림(그림 부분만 학습하므로 다시 쓰지 않음)
        gc.collect()
        print("[집지니] 글 이해 부분을 일반 메모리에서 내림(약 3GB)", flush=True)

M.SdxlNetworkTrainer.cache_text_encoder_outputs_if_needed = _free_after_cache

if __name__ == "__main__":
    sys.argv[0] = os.path.join(SD, "sdxl_train_network.py")
    parser = M.setup_parser()
    args = parser.parse_args()
    M.args_util.verify_command_line_training_args(args)
    args = M.args_util.read_config_from_file(args, parser)
    M.SdxlNetworkTrainer().train(args)
