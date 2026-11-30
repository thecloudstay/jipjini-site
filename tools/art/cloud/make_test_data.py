# -*- coding: utf-8 -*-
"""연결 시험용 가짜 자료 5장(단순 도형 + 설명 글). 사용: python3 make_test_data.py <폴더>"""
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

out = Path(sys.argv[1]) / "1_test"
out.mkdir(parents=True, exist_ok=True)
random.seed(1)
for i, (shape, color) in enumerate([("circle", "red"), ("square", "blue"), ("circle", "green"),
                                    ("square", "orange"), ("circle", "purple")]):
    im = Image.new("RGB", (896, 896), (250, 244, 232))
    d = ImageDraw.Draw(im)
    box = [200 + i * 10, 200, 700 - i * 10, 700]
    (d.ellipse if shape == "circle" else d.rectangle)(box, fill=color, outline="black", width=8)
    im.save(out / f"t{i}.png")
    (out / f"t{i}.txt").write_text(f"jjprop, a {color} {shape}, simple background", encoding="utf-8")
print("가짜 자료 5장:", out)
