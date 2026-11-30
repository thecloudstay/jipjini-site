#!/usr/bin/env bash
# 사용 장부를 main 에 올림(다른 작업과 겹치면 받아 합치고 다시 시도)
# 사용: push_ledger.sh <커밋 글> [장부 파일 — 없으면 모달 장부]
set -u
git config user.name "jipjini-bot"
git config user.email "bot@jipjini.com"
git add "${2:-tools/art/cloud/모달_사용기록.json}"
git diff --cached --quiet && exit 0
git commit -q -m "${1:-모달 사용 장부}"
for i in 1 2 3 4 5 6; do
  git pull -q --rebase origin main && git push -q && exit 0
  sleep $((i * 10))
done
echo "장부 올리기 실패"; exit 1
