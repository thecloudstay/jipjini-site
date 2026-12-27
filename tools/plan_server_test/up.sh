#!/bin/bash
# 가짜 서버를 (다시) 켠다. 앞서 포스트그레스에 supabase/plans.sql 과 limits_test.sql 을 넣어 둔다
cd "$(dirname "$0")/../.."; [ -f /tmp/fake.pid ] && kill "$(cat /tmp/fake.pid)" 2>/dev/null; sleep 0.5
setsid nohup node --no-warnings tools/plan_server_test/fake.mjs > /tmp/fake.log 2>&1 & echo $! > /tmp/fake.pid; sleep 2; cat /tmp/fake.log
