-- =====================================================================
-- 무인 숙박 「공개용 1판」 얇은 클라우드 — 교차 격리 자체 검증
-- 설계 근거: docs/unmanned-os/03-설계-C-공개1판-v2.md 3.7절(13개 시험) + 감사 추가 지적
--
-- 쓰는 법(임시 로컬 포스트그레스에 적용 → 교차 격리 시험):
--   psql -f test/isolation_test.sql
-- 이 파일은 슈퍼베이스에 없는 자리표(auth 스키마·역할)를 먼저 만들고, 마이그레이션 두 개를 적용한 뒤,
-- 격리 시험을 돌리고 결과를 표로 찍는다. 하나라도 실패하면 배포하지 않는다(설계 3.7).
-- =====================================================================

\set ON_ERROR_STOP on
\timing off
set client_min_messages = warning;

-- ───────────────────────── 0. 자리표(슈퍼베이스 전제 흉내) ─────────────────────────
drop schema if exists auth cascade;
create schema auth;
create table auth.users (id uuid primary key, email text);

-- 역할(이미 있으면 둔다)
do $$
begin
  if not exists (select 1 from pg_roles where rolname='anon') then create role anon nologin; end if;
  if not exists (select 1 from pg_roles where rolname='authenticated') then create role authenticated nologin; end if;
  if not exists (select 1 from pg_roles where rolname='service_role') then create role service_role nologin; end if;
end $$;

-- auth.uid() / auth.jwt() : 시험용 GUC 를 읽는다(슈퍼베이스에서는 토큰에서 온다)
create or replace function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('test.uid', true),'')::uuid
$$;
create or replace function auth.jwt() returns jsonb language sql stable as $$
  select coalesce(nullif(current_setting('test.claims', true),'')::jsonb, '{}'::jsonb)
$$;
grant usage on schema auth to anon, authenticated, service_role;
grant execute on function auth.uid(), auth.jwt() to anon, authenticated, service_role, public;

-- ───────────────────────── 1. 마이그레이션 적용 ─────────────────────────
-- \ir 는 이 시험 파일의 위치 기준 상대경로(os/public/test → ../supabase/migrations)
\ir ../supabase/migrations/0001_core.sql
\ir ../supabase/migrations/0002_sync_functions.sql

-- ───────────────────────── 2. 결과 집계 틀 ─────────────────────────
create schema test;
create table test.results (
  id serial primary key, num text, label text, pass boolean, detail text
);
grant usage on schema test to anon, authenticated, service_role;
grant insert, select on test.results to anon, authenticated, service_role;
grant usage, select on sequence test.results_id_seq to anon, authenticated, service_role;

-- ───────────────────────── 3. 씨앗 자료(슈퍼유저, 정책 우회) ─────────────────────────
insert into auth.users(id,email) values
  ('a0000001-0000-0000-0000-00000000000a','ownerA@x'),
  ('a0000002-0000-0000-0000-00000000000a','staffA@x'),
  ('a00000dd-0000-0000-0000-00000000000a','deviceA@x'),
  ('a00000d2-0000-0000-0000-00000000000a','deviceA2@x'),
  ('b0000001-0000-0000-0000-00000000000b','ownerB@x'),
  ('b00000dd-0000-0000-0000-00000000000b','deviceB@x');

insert into public.org(id,name,created_by) values
  ('a0000000-0000-0000-0000-00000000000a','조직갑','a0000001-0000-0000-0000-00000000000a'),
  ('b0000000-0000-0000-0000-00000000000b','조직을','b0000001-0000-0000-0000-00000000000b');

insert into public.site(id,org_id,name,timezone,state,epoch) values
  ('a1000000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a','갑-숙소1','Asia/Seoul','active',0),
  ('a2000000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a','갑-숙소2','Asia/Seoul','active',0),
  ('b1000000-0000-0000-0000-00000000000b','b0000000-0000-0000-0000-00000000000b','을-숙소1','Asia/Seoul','active',0);

insert into public.org_member(org_id,user_id,role,site_id) values
  ('a0000000-0000-0000-0000-00000000000a','a0000001-0000-0000-0000-00000000000a','owner',null),
  ('a0000000-0000-0000-0000-00000000000a','a0000002-0000-0000-0000-00000000000a','staff',null),
  ('a0000000-0000-0000-0000-00000000000a','a00000dd-0000-0000-0000-00000000000a','device','a1000000-0000-0000-0000-00000000000a'),
  ('a0000000-0000-0000-0000-00000000000a','a00000d2-0000-0000-0000-00000000000a','device','a2000000-0000-0000-0000-00000000000a'),
  ('b0000000-0000-0000-0000-00000000000b','b0000001-0000-0000-0000-00000000000b','owner',null),
  ('b0000000-0000-0000-0000-00000000000b','b00000dd-0000-0000-0000-00000000000b','device','b1000000-0000-0000-0000-00000000000b');

insert into public.unit(id,org_id,site_id,name,sort_order,active,epoch,seq,updated_at) values
  ('a1100000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a','a1000000-0000-0000-0000-00000000000a','갑1-101',1,true,0,1,now()),
  ('a2200000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a','a2000000-0000-0000-0000-00000000000a','갑2-201',1,true,0,1,now()),
  ('b1100000-0000-0000-0000-00000000000b','b0000000-0000-0000-0000-00000000000b','b1000000-0000-0000-0000-00000000000b','을1-101',1,true,0,1,now());

insert into public.device_state(site_id,org_id,last_contact_at,unit_count,booking_count) values
  ('a1000000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a',now(),1,0),
  ('a2000000-0000-0000-0000-00000000000a','a0000000-0000-0000-0000-00000000000a',now(),1,0),
  ('b1000000-0000-0000-0000-00000000000b','b0000000-0000-0000-0000-00000000000b',now(),1,0);

-- B 숙소에 예약 1건(남의 행 덮어쓰기·stale 시험용). 기기 을로 올린다.
do $$
declare r jsonb;
begin
  perform set_config('test.uid','b00000dd-0000-0000-0000-00000000000b', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0, '{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',5,'op','upsert','d', jsonb_build_object(
      'id','b0b00000-0000-0000-0000-0000000000b1','block_unit_id','b1100000-0000-0000-0000-00000000000b',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-27T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-27','status','confirmed','source','manual'))));
  insert into test.results(num,label,pass,detail) values
    ('seed','기기 을 예약 올리기', (r->>'ok')='true' and (r->'counts'->>'applied')='1', r::text);
end $$;


-- ───────────────────────── 4. 시험 ─────────────────────────
-- 공통 보조: 역할·uid·aal 를 세팅하는 패턴을 각 블록에 인라인한다.

-- [1] 갑 토큰으로 을의 모든 요약 표 읽기 → 0행
do $$
declare v int; vb int;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  select count(*) into v  from public.site    where org_id='b0000000-0000-0000-0000-00000000000b';
  select count(*) into vb from public.booking where org_id='b0000000-0000-0000-0000-00000000000b';
  insert into test.results(num,label,pass,detail) values
    ('1','갑→을 읽기 = 0행', v=0 and vb=0, format('site=%s booking=%s',v,vb));
end $$;

-- [1b] 갑 토큰으로 을의 예약 직접 넣기 → 정책/권한으로 거절(0행 또는 예외)
do $$
declare ok boolean := false;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  begin
    insert into public.booking(id,org_id,site_id,block_unit_id,stay_type,checkin_at,checkout_at,
      block_from,block_to,status,source,epoch,seq,updated_at)
    values (gen_random_uuid(),'b0000000-0000-0000-0000-00000000000b','b1000000-0000-0000-0000-00000000000b',
      'b1100000-0000-0000-0000-00000000000b','night',now(),now()+interval '1 day',
      current_date,current_date+1,'confirmed','manual',0,99,now());
    ok := false;  -- 들어가면 실패
  exception when insufficient_privilege or others then ok := true; end;
  insert into test.results(num,label,pass,detail) values ('1b','갑→을 예약 직접 넣기 거절', ok, '');
end $$;

-- [2] 로그인 없이(anon) 표 읽기·함수 호출 → 거절
do $$
declare ok_tbl boolean := false; ok_fn boolean := false;
begin
  perform set_config('test.uid','', true);
  perform set_config('test.claims','{}'::text, true);
  set local role anon;
  begin perform 1 from public.booking; ok_tbl := false; exception when insufficient_privilege then ok_tbl := true; when others then ok_tbl := true; end;
  begin perform sync.push(0,'{}'::jsonb,'[]'::jsonb); ok_fn := false; exception when insufficient_privilege then ok_fn := true; when others then ok_fn := true; end;
  insert into test.results(num,label,pass,detail) values ('2','anon 표·함수 거절', ok_tbl and ok_fn, format('tbl=%s fn=%s',ok_tbl,ok_fn));
end $$;

-- [3] 기기 갑 토큰으로 표 직접 읽기·넣기 → 0행/거절 (기기는 사람 표 권한 없음·my_orgs 비어 0행)
do $$
declare v int; ok_ins boolean := false;
begin
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);   -- 기기는 aal 없음
  set local role authenticated;
  select count(*) into v from public.booking;           -- 자기 조직이라도 기기는 my_orgs 밖 → 0
  begin
    insert into public.booking(id,org_id,site_id,block_unit_id,stay_type,checkin_at,checkout_at,
      block_from,block_to,status,source,epoch,seq,updated_at)
    values (gen_random_uuid(),'a0000000-0000-0000-0000-00000000000a','a1000000-0000-0000-0000-00000000000a',
      'a1100000-0000-0000-0000-00000000000a','night',now(),now()+interval '1 day',
      current_date,current_date+1,'confirmed','manual',0,99,now());
    ok_ins := false;
  exception when others then ok_ins := true; end;
  insert into test.results(num,label,pass,detail) values ('3','기기 직접 읽기 0행·넣기 거절', v=0 and ok_ins, format('rows=%s ins_blocked=%s',v,ok_ins));
end $$;

-- [4] 기기 갑이 d 안에 남의 조직 번호(org_id) 를 끼워 올림 → 요청값 무시 + unknown_field 거절
do $$
declare r jsonb; res jsonb;
begin
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',10,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000a4','org_id','b0000000-0000-0000-0000-00000000000b',
      'block_unit_id','a1100000-0000-0000-0000-00000000000a','stay_type','night',
      'checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  res := r->'results'->0;
  insert into test.results(num,label,pass,detail) values
    ('4','기기: 본문 org 무시 + unknown_field', (res->>'why')='unknown_field', r::text);
end $$;

-- [5] 기기 갑이 을의 객실 번호로 예약 → unit_not_in_site
do $$
declare r jsonb;
begin
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',11,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000a5','block_unit_id','b1100000-0000-0000-0000-00000000000b',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  insert into test.results(num,label,pass,detail) values
    ('5','기기: 남 객실 → unit_not_in_site', (r->'results'->0->>'why')='unit_not_in_site', r::text);
end $$;

-- [6] 기기 갑이 을의 예약 행 번호로 덮어쓰기 → foreign_id, 을 행 변화 없음
do $$
declare r jsonb; v_status text;
begin
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',12,'d', jsonb_build_object(
      'id','b0b00000-0000-0000-0000-0000000000b1','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','cancelled','source','manual'))));
  reset role;
  select status into v_status from public.booking where id='b0b00000-0000-0000-0000-0000000000b1';
  insert into test.results(num,label,pass,detail) values
    ('6','기기: 남 예약 덮어쓰기 → foreign_id, 무변화',
     (r->'results'->0->>'why')='foreign_id' and v_status='confirmed', format('why=%s B_status=%s',r->'results'->0->>'why',v_status));
end $$;

-- [7a] 상한: booking_count 를 상한으로 맞춘 뒤 새 예약 → row_cap (반환값)
do $$
declare r jsonb;
begin
  reset role;
  update public.device_state set booking_count = sync._cap_booking() where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',13,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000a7','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  reset role;
  update public.device_state set booking_count = 0 where site_id='a1000000-0000-0000-0000-00000000000a';
  insert into test.results(num,label,pass,detail) values
    ('7a','상한 초과 → row_cap(반환값)', (r->'results'->0->>'why')='row_cap' and (r->>'ok')='true', r::text);
end $$;

-- [7b] 분당 호출 수 제한: 31회째 rate_limited (반환값)
do $$
declare r jsonb; i int; last jsonb;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  for i in 1..31 loop last := sync.push(0,'{}'::jsonb,'[]'::jsonb); end loop;
  insert into test.results(num,label,pass,detail) values
    ('7b','분당 31회째 → rate_limited', (last->>'why')='rate_limited', last::text);
end $$;

-- [8] 기기 갑이 옛/틀린 세대로 올리기 → epoch_mismatch
do $$
declare r jsonb;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(99,'{}'::jsonb,'[]'::jsonb);
  insert into test.results(num,label,pass,detail) values
    ('8','틀린 세대 → epoch_mismatch', (r->>'why')='epoch_mismatch', r::text);
end $$;

-- [9] 직원 계정으로 invite·pairing·ical_export·consent_log 접근 → 0행
do $$
declare a int; b int; c int; d int;
begin
  perform set_config('test.uid','a0000002-0000-0000-0000-00000000000a', true);  -- staff
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  select count(*) into a from public.invite;
  select count(*) into b from public.pairing;
  select count(*) into c from public.ical_export;
  select count(*) into d from public.consent_log;
  insert into test.results(num,label,pass,detail) values
    ('9','직원: 주인 전용 표 = 0행', a=0 and b=0 and c=0 and d=0, format('inv=%s pair=%s ical=%s consent=%s',a,b,c,d));
end $$;

-- [10] 앱 인증기 미통과(aal1) 토큰으로 표 읽기 → 0행
do $$
declare v int;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);  -- owner A
  perform set_config('test.claims','{"aal":"aal1"}'::text, true);                -- 1단계
  set local role authenticated;
  select count(*) into v from public.site;   -- 자기 조직 숙소지만 aal2 아니라 0
  insert into test.results(num,label,pass,detail) values ('10','aal1 토큰 → 0행', v=0, 'rows='||v);
end $$;

-- [11] 주인 갑이 ical_export 에 을의 객실 번호 → 복합 외래 키 거절
do $$
declare ok boolean := false;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  begin
    insert into public.ical_export(id,org_id,site_id,unit_id,token_hash)
    values (gen_random_uuid(),'a0000000-0000-0000-0000-00000000000a','a1000000-0000-0000-0000-00000000000a',
            'b1100000-0000-0000-0000-00000000000b', repeat('0',64));
    ok := false;
  exception when foreign_key_violation then ok := true; when others then ok := true; end;
  insert into test.results(num,label,pass,detail) values ('11','주인: 남 객실 ical_export → FK 거절', ok, '');
end $$;

-- [12] 익명 실행 가능 함수 수 / 목록 밖 보안정의 함수 수 / RLS 꺼진 표 수 = 전부 0
do $$
declare anon_fn int; sd_bad int; rls_off int;
begin
  reset role;
  -- anon 이 실행 가능한 public/sync/app 함수
  select count(*) into anon_fn
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname in ('public','sync','app')
      and has_function_privilege('anon', p.oid, 'execute');
  -- 허용 목록 밖 보안정의 함수(허용: sync.* 와 app.* 전부가 definer 이므로, "익명 실행 가능한 definer" 가 핵심)
  select count(*) into sd_bad
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname in ('public','sync','app') and p.prosecdef
      and has_function_privilege('anon', p.oid, 'execute');
  -- RLS 안 켜진 public 표
  select count(*) into rls_off
    from pg_class c join pg_namespace n on n.oid=c.relnamespace
    where n.nspname='public' and c.relkind='r' and c.relrowsecurity=false;
  insert into test.results(num,label,pass,detail) values
    ('12','익명실행 0·익명definer 0·RLS꺼짐 0', anon_fn=0 and sd_bad=0 and rls_off=0,
     format('anon_fn=%s sd_bad=%s rls_off=%s',anon_fn,sd_bad,rls_off));
end $$;

-- [13] 가짜 손님 100건 올림 → 요청 본문 전부 거절 + 클라우드 어느 표에도 그 글자 0건
do $$
declare i int; r jsonb; rej int := 0; found int := 0; sentinel text := '홍길동01099998888비밀메모';
  rec record; v_sql text; cnt int;
begin
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  for i in 1..100 loop
    -- 분당 제한이 시험을 방해하지 않도록 매 회 창을 초기화한다(이 시험의 관심은 "손님 열 0건 저장")
    reset role;
    update public.device_state set win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
    set local role authenticated;
    r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
      't','booking','seq',1000+i,'d', jsonb_build_object(
        'id', gen_random_uuid(),'block_unit_id','a1100000-0000-0000-0000-00000000000a',
        'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
        'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual',
        'guest_name', sentinel, 'guest_phone','010-9999-8888', 'memo', sentinel))));
    if (r->'results'->0->>'why')='unknown_field' then rej := rej + 1; end if;
  end loop;
  -- 모든 public 표의 모든 text 열에서 sentinel 검색
  reset role;
  for rec in
    select c.relname tbl, a.attname col
    from pg_class c join pg_namespace n on n.oid=c.relnamespace
    join pg_attribute a on a.attrelid=c.oid
    join pg_type t on t.oid=a.atttypid
    where n.nspname='public' and c.relkind='r' and a.attnum>0 and not a.attisdropped
      and t.typname in ('text','varchar','bpchar')
  loop
    v_sql := format('select count(*) from public.%I where %I like %L', rec.tbl, rec.col, '%'||sentinel||'%');
    execute v_sql into cnt; found := found + coalesce(cnt,0);
  end loop;
  insert into test.results(num,label,pass,detail) values
    ('13','가짜 손님 100건: 전부 거절 + 저장 0건', rej=100 and found=0, format('rejected=%s found=%s',rej,found));
end $$;

-- [14] 같은 조직 둘째 숙소 교차: 기기 갑(숙소1) 이 숙소2 의 객실로 예약 → unit_not_in_site
do $$
declare r jsonb;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);  -- 숙소1 기기
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',20,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000c1','block_unit_id','a2200000-0000-0000-0000-00000000000a', -- 숙소2 객실
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  insert into test.results(num,label,pass,detail) values
    ('14','같은 조직 둘째 숙소 교차 → unit_not_in_site', (r->'results'->0->>'why')='unit_not_in_site', r::text);
end $$;

-- [15a] 순번 되감기(replay): 새 행(seq=40) 뒤에 옛 데이터(seq=30) → stale, 데이터 무변화
do $$
declare r1 jsonb; r2 jsonb; v_status text;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0, through_seq=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r1 := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',40,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000d1','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  r2 := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',30,'d', jsonb_build_object(                                      -- 더 작은 순번(되감기)
      'id','a0a00000-0000-0000-0000-0000000000d1','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','cancelled','source','manual'))));
  reset role;
  select status into v_status from public.booking where id='a0a00000-0000-0000-0000-0000000000d1';
  insert into test.results(num,label,pass,detail) values
    ('15a','순번 되감기 → stale, 무변화', (r2->'results'->0->>'r')='stale' and v_status='confirmed',
     format('r=%s status=%s',r2->'results'->0->>'r',v_status));
end $$;

-- [15b] 순번 오염(터무니없이 큰 순번) → epoch_bumped, 세대 올라감
do $$
declare r jsonb; v_epoch int;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0, through_seq=10 where site_id='a1000000-0000-0000-0000-00000000000a';
  update public.site set epoch=0, state='active' where id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq', 10 + 1000000 + 5,'d', jsonb_build_object(                        -- through_seq + gap 초과
      'id','a0a00000-0000-0000-0000-0000000000d2','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  reset role;
  select epoch into v_epoch from public.site where id='a1000000-0000-0000-0000-00000000000a';
  insert into test.results(num,label,pass,detail) values
    ('15b','순번 오염 → epoch_bumped + 세대 올림', (r->>'why')='epoch_bumped' and v_epoch=1,
     format('why=%s epoch=%s',r->>'why',v_epoch));
  -- 뒷 시험을 위해 세대 복구
  update public.site set epoch=0, state='active' where id='a1000000-0000-0000-0000-00000000000a';
  update public.device_state set through_seq=0 where site_id='a1000000-0000-0000-0000-00000000000a';
end $$;

-- [16] 격리 1건이 뒤 행을 막지 않는다: [나쁜 seq=1, 좋은 seq=2] → 나쁜 격리, 좋은 적용
do $$
declare r jsonb; good_applied boolean; bad_rejected boolean;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0, through_seq=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(
    jsonb_build_object('t','booking','seq',1,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000e1','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','WRONG','source','manual')),   -- 나쁜 값
    jsonb_build_object('t','booking','seq',2,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000e2','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));  -- 좋은 행
  reset role;
  good_applied := exists(select 1 from public.booking where id='a0a00000-0000-0000-0000-0000000000e2');
  bad_rejected := exists(select 1 from public.quarantine where row_id='a0a00000-0000-0000-0000-0000000000e1');
  insert into test.results(num,label,pass,detail) values
    ('16','격리 1건이 뒤 행 안 막음', good_applied and bad_rejected and (r->'counts'->>'applied')='1',
     format('good=%s bad_quar=%s counts=%s',good_applied,bad_rejected,r->'counts'));
end $$;

-- [17] 전역 권한 회수가 실제로 듣는지: anon=실행불가, authenticated=실행가능
do $$
declare anon_can boolean; auth_can boolean;
begin
  reset role;
  anon_can := has_function_privilege('anon','sync.push(int,jsonb,jsonb)','execute');
  auth_can := has_function_privilege('authenticated','sync.push(int,jsonb,jsonb)','execute');
  insert into test.results(num,label,pass,detail) values
    ('17','전역 회수: anon 실행불가·사람 실행가능', anon_can=false and auth_can=true,
     format('anon=%s auth=%s',anon_can,auth_can));
end $$;

-- [18] 로그인(사람) 역할 표 읽기가 실제로 되는지: 주인 갑이 자기 숙소를 본다(>=1)
do $$
declare v int;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  select count(*) into v from public.site where org_id='a0000000-0000-0000-0000-00000000000a';
  insert into test.results(num,label,pass,detail) values ('18','주인: 자기 숙소 읽기 됨(명시 권한)', v=2, 'rows='||v);
end $$;

-- [19] force RLS 여도 definer(소유자=우회 역할) 가 실제로 쓰는지: 기기 갑 정상 예약 적용
do $$
declare r jsonb;
begin
  reset role;
  update public.device_state set win_start=null, win_calls=0, through_seq=0, booking_count=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  perform set_config('test.uid','a00000dd-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{}'::text, true);
  set local role authenticated;
  r := sync.push(0,'{}'::jsonb, jsonb_build_array(jsonb_build_object(
    't','booking','seq',50,'d', jsonb_build_object(
      'id','a0a00000-0000-0000-0000-0000000000f9','block_unit_id','a1100000-0000-0000-0000-00000000000a',
      'stay_type','night','checkin_at','2026-12-25T06:00:00Z','checkout_at','2026-12-26T02:00:00Z',
      'block_from','2026-12-25','block_to','2026-12-26','status','confirmed','source','manual'))));
  insert into test.results(num,label,pass,detail) values
    ('19','force RLS + definer 실제 쓰기 성공', (r->'counts'->>'applied')='1', r::text);
end $$;

-- [20] 기기 끊기(감사 ④): 주인이 sync.suspend_device → 숙소 suspended + 기기 계정 삭제
do $$
declare r jsonb; v_state text; v_dev int;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);  -- owner A
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  r := sync.suspend_device('a2000000-0000-0000-0000-00000000000a');             -- 숙소2 기기 끊기
  reset role;
  select state into v_state from public.site where id='a2000000-0000-0000-0000-00000000000a';
  select count(*) into v_dev from public.org_member where site_id='a2000000-0000-0000-0000-00000000000a' and role='device';
  insert into test.results(num,label,pass,detail) values
    ('20','주인 기기 끊기 → suspended + 기기 삭제', (r->>'ok')='true' and v_state='suspended' and v_dev=0,
     format('ok=%s state=%s dev=%s',r->>'ok',v_state,v_dev));
end $$;

-- [20b] 남의 숙소 기기는 못 끊는다: 주인 갑이 을 숙소 → not_owner
do $$
declare r jsonb;
begin
  perform set_config('test.uid','a0000001-0000-0000-0000-00000000000a', true);
  perform set_config('test.claims','{"aal":"aal2"}'::text, true);
  set local role authenticated;
  r := sync.suspend_device('b1000000-0000-0000-0000-00000000000b');
  insert into test.results(num,label,pass,detail) values
    ('20b','주인 갑: 을 숙소 끊기 거절', (r->>'why')='not_owner', r::text);
end $$;

-- [21] 내보내기 판정(감사 ⑥): 상태별 http 코드
do $$
declare th text := repeat('a',64); r200 jsonb; r_susp jsonb; r_stale jsonb; r_unc jsonb; r_404 jsonb;
begin
  reset role;
  -- 신선 상태로 맞춘다: 숙소1 active, 접촉 now, 밀림 0, 격리 예약 0
  update public.site set state='active', epoch=0 where id='a1000000-0000-0000-0000-00000000000a';
  update public.device_state set last_contact_at=now(), oldest_pending_sec=0, rejected_booking=0,
    win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  insert into public.ical_export(id,org_id,site_id,unit_id,token_hash) values
    (gen_random_uuid(),'a0000000-0000-0000-0000-00000000000a','a1000000-0000-0000-0000-00000000000a',
     'a1100000-0000-0000-0000-00000000000a', th) on conflict (token_hash) do nothing;
  r200 := app.ical_lookup(th);
  -- 정지
  update public.site set state='suspended' where id='a1000000-0000-0000-0000-00000000000a';
  r_susp := app.ical_lookup(th);
  -- 불확실(접촉 오래 전)
  update public.site set state='active' where id='a1000000-0000-0000-0000-00000000000a';
  update public.device_state set last_contact_at=now()-interval '40 minutes' where site_id='a1000000-0000-0000-0000-00000000000a';
  r_unc := app.ical_lookup(th);
  -- 밀림·정체
  update public.device_state set last_contact_at=now(), oldest_pending_sec=900 where site_id='a1000000-0000-0000-0000-00000000000a';
  r_stale := app.ical_lookup(th);
  -- 무효 토큰
  r_404 := app.ical_lookup(repeat('f',64));
  insert into test.results(num,label,pass,detail) values
    ('21','내보내기 판정 200/503/503/503/404',
     (r200->>'http')='200' and (r_susp->>'http')='503' and (r_unc->>'http')='503'
       and (r_stale->>'http')='503' and (r_404->>'http')='404',
     format('fresh=%s susp=%s unc=%s stale=%s notoken=%s',
       r200->>'http',r_susp->>'http',r_unc->>'http',r_stale->>'http',r_404->>'http'));
  -- 복구
  update public.device_state set oldest_pending_sec=0 where site_id='a1000000-0000-0000-0000-00000000000a';
end $$;

-- [21b] 내보내기: 신선할 때 외부 차단(airbnb_block)은 내보내지 않는다
do $$
declare th text := repeat('a',64); r jsonb; v_cnt int;
begin
  reset role;
  update public.site set state='active' where id='a1000000-0000-0000-0000-00000000000a';
  update public.device_state set last_contact_at=now(), oldest_pending_sec=0, rejected_booking=0,
    win_start=null, win_calls=0 where site_id='a1000000-0000-0000-0000-00000000000a';
  -- 외부 차단 1건 직접 삽입(시드)
  insert into public.booking(id,org_id,site_id,block_unit_id,stay_type,checkin_at,checkout_at,
    block_from,block_to,status,source,epoch,seq,updated_at) values
    (gen_random_uuid(),'a0000000-0000-0000-0000-00000000000a','a1000000-0000-0000-0000-00000000000a',
     'a1100000-0000-0000-0000-00000000000a','night','2027-01-10T06:00:00Z','2027-01-11T02:00:00Z',
     '2027-01-10','2027-01-11','confirmed','airbnb_block',0,9001,now());
  r := app.ical_lookup(th);
  v_cnt := (select count(*) from jsonb_array_elements(r->'nights') n
            where (n->>'from')='2027-01-10');
  insert into test.results(num,label,pass,detail) values
    ('21b','신선 200 + 외부 차단 제외', (r->>'http')='200' and v_cnt=0, format('http=%s airbnb_in=%s',r->>'http',v_cnt));
end $$;


-- ───────────────────────── 5. 결과 출력 ─────────────────────────
reset role;
\echo ''
\echo '================= 교차 격리 시험 결과 ================='
select num as "번호", (case when pass then 'PASS' else 'FAIL' end) as "판정", label as "시험", detail as "세부"
from test.results order by id;

\echo ''
select count(*) filter (where pass) as "통과", count(*) filter (where not pass) as "실패", count(*) as "전체"
from test.results;

-- 하나라도 실패하면 0 이 아닌 코드로 끝내 배포를 막는다
do $$
declare n int;
begin
  select count(*) into n from test.results where not pass;
  if n > 0 then
    raise exception '격리 시험 실패 % 건 — 배포 금지', n;
  end if;
end $$;
\echo '모든 시험 통과.'
