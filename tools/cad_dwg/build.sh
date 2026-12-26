#!/bin/sh
# 오토캐드 고유 형식 묶음 만들기: npm i && sh build.sh  → ../../assets/cad_dwg.js
cd "$(dirname "$0")" && npx esbuild entry.mjs --bundle --minify --format=iife --target=es2018 --legal-comments=eof --banner:js='/*! 집지니 캐드 고유 형식 묶음 — 바탕 프로그램 acad-ts (MIT 사용 허락, Copyright (c) 2026 Jochen Kühner, (c) 2021 Albert Domenech). 사용 허락 전문은 assets/cad_dwg.LICENSE.txt */' --outfile=../../assets/cad_dwg.js
# 내보낸 파일 속성에 바탕 프로그램 이름 대신 만든이를 남긴다(2026-12-26). 바탕 프로그램 사용 허락 글은 assets/cad_dwg.LICENSE.txt 그대로
sed -i -e 's/n(this,"lastSavedBy","ACadSharp")/n(this,"lastSavedBy","JIPJINI")/' -e 's/"This is a comment from ACadSharp"/"JIPJINI"/' -e 's/<ProductInformation name ="ACadSharp"/<ProductInformation name ="JIPJINI"/' -e 's/install_id_string="ACadSharp"/install_id_string="JIPJINI"/' "$(dirname "$0")/../../assets/cad_dwg.js"
