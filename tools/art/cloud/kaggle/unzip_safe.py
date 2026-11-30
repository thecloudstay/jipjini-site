# -*- coding: utf-8 -*-
"""압축 풀기(윈도 Compress-Archive 의 뒤빗금 경로도 바르게). 바깥으로 빠지는 경로는 거절.
사용: python3 -I unzip_safe.py <압축> <풀 폴더>"""
import sys
import zipfile
from pathlib import Path, PurePosixPath

src, dst = sys.argv[1], Path(sys.argv[2])
with zipfile.ZipFile(src) as z:
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        pp = PurePosixPath(name)
        if pp.is_absolute() or ".." in pp.parts:
            sys.exit(f"이상한 경로: {name}")
        if name.endswith("/"):
            continue
        out = dst.joinpath(*pp.parts)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(z.read(info))
print("풀었음:", sum(1 for p in dst.rglob("*") if p.is_file()), "개")
