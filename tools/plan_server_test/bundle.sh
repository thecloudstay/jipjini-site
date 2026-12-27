#!/bin/bash
# 서버 함수를 한 파일씩으로 묶는다(연결 도구로 올릴 때 파일 하나면 된다).  bundle.sh <나올 폴더> <esbuild 길>
cd "$(dirname "$0")/../.."; for f in jj-plan jj-embed jj-plan-sync; do mkdir -p "$1/$f"; "$2" supabase/functions/$f/index.ts --bundle --format=esm --target=esnext --minify --charset=utf8 --define:module=undefined --external:npm:* --log-level=error --outfile="$1/$f/index.ts" || exit 1; done; wc -c "$1"/*/index.ts
