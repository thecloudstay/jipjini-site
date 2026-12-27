-- 평형별 도면 자료를 서버 뒤로 + 고객사 통로. 설명은 docs/평형자료_서버이전.md (2026-12-26 첫 판, 12-27 고객사·등급·압축 더함)
--   여러 번 돌려도 안전하다: 있는 것은 두고 함수·보기만 새 판으로 바꾼다. 자료 줄은 지우지 않는다.
--   제한 값은 여기 적지 않는다(이 저장소가 공개라서) — plans_priv.conf 표에만 둔다. 값이 없으면 읽기는 모두 막힌다(닫힌 쪽이 기본).
create schema if not exists plans_priv;
revoke all on schema plans_priv from public, anon, authenticated;
create extension if not exists pgcrypto with schema extensions;

-- ── 1. 도면 자료
create table if not exists plans_priv.apt (code text primary key, name text not null, h text not null, updated_at timestamptz not null default now(),
  gu text not null default '', dong text not null default '', road text not null default '', jibun text not null default '', nn text not null default '', na text not null default '', nums text[] not null default '{}');
--   z = 도면 한 장(plan)을 gzip 으로 누른 것. 그대로 넣을 때의 3분의 1 크기다. rooms = 좌표 없는 방 넓이표
create table if not exists plans_priv.typ (
  code text not null references plans_priv.apt(code) on delete cascade, ord int not null,
  name text not null, m2 float8 not null default 0, py int, score int, grade text not null default '정식', why text,
  sum jsonb not null default '{}', nroom int not null default 0, nbath int not null default 0, rooms jsonb not null default '[]', z bytea not null, primary key (code, ord));
alter table plans_priv.typ alter column z set storage external;
--   끼워 넣기 화면용(방 좌표 없음): 방 넓이·누름 격자를 gzip 으로 누른 것. 그림은 비공개 창고 plans 의 <단지>_<순번>.png
create table if not exists plans_priv.emb (code text not null references plans_priv.apt(code) on delete cascade, ord int not null, h text not null, z bytea not null, primary key (code, ord));
create table if not exists plans_priv.note (k text primary key, v jsonb not null, at timestamptz not null default now());   -- 콘솔 아침 보고가 읽는 요약(품질 검사 결과 등)

-- ── 2. 제한·기록
create table if not exists plans_priv.conf (k text primary key, v int not null, note text);
create table if not exists plans_priv.call (id bigint generated always as identity primary key, at timestamptz not null default now(),
  cust text not null default '', tier text not null, code text not null default '', ord int, origin text, iph text not null, st int not null default 200);
create index if not exists call_iph_at on plans_priv.call (iph, at desc);
create index if not exists call_cust_at on plans_priv.call (cust, at desc);
create table if not exists plans_priv.use_day (day date not null, cust text not null, tier text not null, st int not null, n int not null default 0, primary key (day, cust, tier, st));   -- 부른 횟수 하루치. 지우지 않는다
create table if not exists plans_priv.sync_key (kh text primary key, memo text, made_at timestamptz not null default now(), last_at timestamptz);   -- 자료 올리기 열쇠(지문만)

-- ── 3. 고객사
create table if not exists plans_priv.cust (id text primary key check (id ~ '^[a-z0-9_-]{2,30}$'), name text not null, test boolean not null default false, paused boolean not null default false,
  api text[] not null default '{}', min_calls int not null default 120, day_new int not null default 2000, starts date, ends date, memo text, made_at timestamptz not null default now());
--   web = 홈페이지에 붙이는 열쇠(보여도 되는 값, 등록한 홈페이지에서만 듣는다) · server = 고객사 서버가 쓰는 열쇠(남에게 보이면 안 되는 값). 원문은 두지 않고 지문만 둔다
create table if not exists plans_priv.cust_key (kh text primary key, cust text not null references plans_priv.cust(id) on delete cascade, kind text not null check (kind in ('web', 'server')),
  origins text[] not null default '{}', tail text not null, live boolean not null default true, made_at timestamptz not null default now(), last_at timestamptz);
create index if not exists cust_key_cust on plans_priv.cust_key (cust);
--   견적 1건 장부. ok = 요금에 세는 줄. 세지 않은 줄도 까닭(why)과 함께 남긴다
create table if not exists plans_priv.est (id bigint generated always as identity primary key, cust text not null references plans_priv.cust(id), uid text not null, who text not null default '', via text not null default '화면',
  code text not null, ord int not null, grade text not null, rooms int[], balc int[], m2 float8, ok boolean not null, why text not null default '', origin text, at timestamptz not null default now(), unique (cust, uid));
create index if not exists est_rep on plans_priv.est (cust, who, code, ord, at desc);
create index if not exists est_month on plans_priv.est (cust, at);
--   구간 단가: upto 번째 건까지 한 건에 won 원(마지막 구간은 upto 를 비운다). cust='*' 는 따로 정하지 않은 고객사 모두. 값은 대표가 정한 뒤 넣는다
create table if not exists plans_priv.price (cust text not null, step int not null, upto int, won int not null, primary key (cust, step));

do $$ declare t text; begin
  foreach t in array array['apt','typ','emb','note','conf','call','use_day','sync_key','cust','cust_key','est','price'] loop execute format('alter table plans_priv.%I enable row level security', t); end loop; end $$;
revoke all on all tables in schema plans_priv from public, anon, authenticated;

-- ── 4. 자료 넣기(jj-plan-sync 만 부른다)
create or replace function public.jj_plan_put(p_list jsonb) returns int language plpgsql security definer set search_path = '' as $$
declare x jsonb; c text; n int := 0; k int;
begin
  for x in select * from jsonb_array_elements(p_list) loop
    c := x->>'c'; if c !~ '^A[0-9]{5,12}$' or coalesce(jsonb_array_length(x->'t'), 0) = 0 then raise exception '자료 모양이 다름: %', c; end if;
    insert into plans_priv.apt(code, name, h) values (c, x->>'n', x->>'h') on conflict (code) do update set name = excluded.name, h = excluded.h, updated_at = now();
    delete from plans_priv.typ where code = c and ord >= jsonb_array_length(x->'t');
    insert into plans_priv.typ(code, ord, name, m2, py, score, grade, why, sum, nroom, nbath, rooms, z)
    select c, (e.i - 1)::int, e.t->>'이름', (e.t->>'전용')::float8, (e.t->>'평')::int, (e.t->>'점수')::float8::int, coalesce(e.t->>'등급', '정식'), e.t->>'등급사유', coalesce(e.t->'sum', '{}'),
      coalesce((e.t->>'방')::int, 0), coalesce((e.t->>'욕실')::int, 0), e.t->'rooms', decode(e.t->>'z', 'base64')
    from jsonb_array_elements(x->'t') with ordinality e(t, i)
    on conflict (code, ord) do update set name = excluded.name, m2 = excluded.m2, py = excluded.py, score = excluded.score, grade = excluded.grade, why = excluded.why, sum = excluded.sum, nroom = excluded.nroom, nbath = excluded.nbath, rooms = excluded.rooms, z = excluded.z;
    get diagnostics k = row_count; n := n + k;
    delete from plans_priv.emb m where m.code = c and not exists (select 1 from plans_priv.typ t where t.code = c and t.ord = m.ord);
  end loop; return n;
end $$;
create or replace function public.jj_plan_put_emb(p_list jsonb) returns int language plpgsql security definer set search_path = '' as $$
declare n int; begin
  insert into plans_priv.emb(code, ord, h, z) select e->>'c', (e->>'i')::int, e->>'h', decode(e->>'z', 'base64') from jsonb_array_elements(p_list) e
    where exists (select 1 from plans_priv.typ t where t.code = e->>'c' and t.ord = (e->>'i')::int)
  on conflict (code, ord) do update set h = excluded.h, z = excluded.z; get diagnostics n = row_count; return n; end $$;
create or replace function public.jj_plan_hashes(p_emb boolean default false) returns jsonb language sql stable security definer set search_path = '' as $$
  select case when p_emb then (select coalesce(jsonb_object_agg(code || '_' || ord, h), '{}') from plans_priv.emb) else (select coalesce(jsonb_object_agg(code, h), '{}') from plans_priv.apt) end $$;
create or replace function public.jj_plan_del(p_codes text[]) returns int language plpgsql security definer set search_path = '' as $$
declare n int; begin if coalesce(array_length(p_codes, 1), 0) > 50 then raise exception '한 번에 50곳까지만 뺀다'; end if;
  delete from plans_priv.apt where code = any(p_codes); get diagnostics n = row_count; return n; end $$;
create or replace function public.jj_plan_note(p_k text, p_v jsonb) returns void language sql security definer set search_path = '' as $$
  insert into plans_priv.note(k, v) values (left(p_k, 30), p_v) on conflict (k) do update set v = excluded.v, at = now() $$;
create or replace function public.jj_plan_sync_ok(p_kh text) returns boolean language plpgsql security definer set search_path = '' as $$
begin update plans_priv.sync_key set last_at = now() where kh = p_kh; return found; end $$;

-- 찾기용 글: 소문자, 괄호 안·빈칸·점·붙임표·「아파트」를 뺀다
create or replace function plans_priv.norm(s text) returns text language sql immutable set search_path = '' as $$
  select regexp_replace(regexp_replace(regexp_replace(lower(coalesce(s, '')), '\(.*?\)', '', 'g'), '[[:space:]·,.\-]', '', 'g'), '아파트|apt', '', 'g') $$;
--   주소는 이미 이 데이터베이스에 있는 국토교통부 단지 표(public.apt_complexes)에서 옮긴다. 올리기가 끝날 때마다 부른다
create or replace function public.jj_plan_addr() returns jsonb language plpgsql security definer set search_path = '' as $$
declare n int; begin
  update plans_priv.apt a set gu = coalesce(c.sigungu, ''), dong = coalesce(c.eupmyeon, ''), road = btrim(coalesce(c.road_address, '')), jibun = btrim(coalesce(c.jibun_address, '')) from public.apt_complexes c where c.kapt_code = a.code;
  update plans_priv.apt a set nn = plans_priv.norm(name), na = plans_priv.norm(gu || dong || road || jibun),
    nums = array(select distinct plans_priv.norm(w) from regexp_split_to_table(road || ' ' || jibun, '\s+') w where w ~ '^[0-9]');
  select count(*) into n from plans_priv.apt where road = '' and jibun = '';
  return jsonb_build_object('단지', (select count(*) from plans_priv.apt), '주소없음', n); end $$;

-- ── 5. 읽기: 집지니 사이트용. 제한 확인 → 기록 → 자료. 단지 번호 하나씩만. 목록 전체를 주는 길은 없다
--   p_tier: list(평형 이름만) · rooms(방 넓이, 좌표 없음) · view(한 평형 화면용) · cad(한 평형 편집기용)
--   같은 것을 다시 여는 것(새로고침·천장 높이 바꾸기)은 새로 세지 않는다. 다만 부른 횟수 자체에도 위가 있다
create or replace function plans_priv.log(p_cust text, p_tier text, p_code text, p_ord int, p_origin text, p_iph text, p_st int) returns void language sql security definer set search_path = '' as $$
  insert into plans_priv.call(cust, tier, code, ord, origin, iph, st) values (p_cust, p_tier, left(coalesce(p_code, ''), 14), p_ord, left(p_origin, 80), p_iph, p_st);
  insert into plans_priv.use_day(day, cust, tier, st, n) values ((now() at time zone 'Asia/Seoul')::date, p_cust, p_tier, p_st, 1) on conflict (day, cust, tier, st) do update set n = plans_priv.use_day.n + 1 $$;
create or replace function plans_priv.head(t plans_priv.typ) returns jsonb language sql immutable set search_path = '' as $$
  select jsonb_build_object('이름', t.name, '전용', t.m2, '평', t.py, '표기', '전용 ' || to_char(t.m2, 'FM9990.00') || '㎡', '점수', t.score, 'sum', t.sum, '방', t.nroom, '욕실', t.nbath)
    || case when t.grade = '정식' then '{}'::jsonb else jsonb_build_object('등급', t.grade, '등급사유', t.why) end $$;
create or replace function public.jj_plan_read(p_tier text, p_code text, p_ord int, p_near float8, p_iph text, p_origin text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c jsonb; o int := p_ord; nm text; now_ timestamptz := now(); day0 timestamptz := date_trunc('day', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul'; today date := (now() at time zone 'Asia/Seoul')::date;
  g text := case when p_tier in ('list', 'rooms') then 'rooms' else p_tier end; m int; d int; a int; tot int; seen boolean; why text; r jsonb;
begin
  if p_tier not in ('list', 'rooms', 'view', 'cad') then return jsonb_build_object('st', 400); end if;
  select a1.name into nm from plans_priv.apt a1 where a1.code = p_code;
  if p_tier in ('list', 'rooms') then o := null;
  elsif nm is not null then
    if o is null then select t.ord into o from plans_priv.typ t where t.code = p_code order by case when p_near is null then 0 else abs(t.m2 - p_near) end, t.ord limit 1; end if;
    if not exists (select 1 from plans_priv.typ t where t.code = p_code and t.ord = o) then nm := null; end if;
  end if;
  select coalesce(jsonb_object_agg(k, v), '{}') into c from plans_priv.conf;
  perform pg_advisory_xact_lock(hashtextextended('jj_plan' || p_iph, 0));
  select count(*) filter (where x.at > now_ - interval '60 seconds'), count(*) into a, d from plans_priv.call x where x.iph = p_iph and x.cust = '' and x.at >= day0 and x.st <> 429;
  if a >= coalesce((c->>'min_calls')::int, 0) then why := 'min'; elsif d >= coalesce((c->>'day_calls')::int, 0) then why := 'day'; end if;
  if why is null then
    select count(distinct x.code || ':' || coalesce(x.ord, -1)) filter (where x.at > now_ - interval '60 seconds'), count(distinct x.code || ':' || coalesce(x.ord, -1)), coalesce(bool_or(x.code = p_code and x.ord is not distinct from o), false)
      into m, d, seen from plans_priv.call x where x.iph = p_iph and x.cust = '' and x.at >= day0 and x.st = 200 and (case when x.tier in ('list', 'rooms') then 'rooms' else x.tier end) = g;
    if not seen then
      if m >= coalesce((c->>(g || '_min'))::int, 0) then why := 'min'; elsif d >= coalesce((c->>(g || '_day'))::int, 0) then why := 'day'; end if; end if;
    if why is null then   -- 하루 전체 위: 무료 전송량을 지키는 마지막 문
      select coalesce(sum(u.n), 0) into tot from plans_priv.use_day u where u.day = today and u.cust = '' and u.st = 200 and (case when u.tier in ('list', 'rooms') then 'rooms' else u.tier end) = g;
      if tot >= coalesce((c->>(g || '_all'))::int, 0) then why := 'all'; end if; end if;
  end if;
  if why is not null then   -- 막힌 기록은 1분에 한 줄만(기록 표가 붇지 않게)
    if not exists (select 1 from plans_priv.call x where x.iph = p_iph and x.st = 429 and x.at > now_ - interval '60 seconds') then perform plans_priv.log('', p_tier, p_code, o, p_origin, p_iph, 429); end if;
    return jsonb_build_object('st', 429, 'retry', case when why = 'min' then 60 else ceil(extract(epoch from day0 + interval '1 day' - now_))::int end);
  end if;
  perform plans_priv.log('', p_tier, p_code, o, p_origin, p_iph, case when nm is null then 404 else 200 end);
  if nm is null then return jsonb_build_object('st', 404); end if;
  select jsonb_build_object('st', 200, '단지', nm, 'i', o, '평형', jsonb_agg(plans_priv.head(t) || case when p_tier = 'rooms' then jsonb_build_object('plan', jsonb_build_object('rooms', t.rooms)) else '{}'::jsonb end order by t.ord))
    into r from plans_priv.typ t where t.code = p_code;
  if o is not null then r := r || jsonb_build_object('z', (select encode(t.z, 'base64') from plans_priv.typ t where t.code = p_code and t.ord = o)); end if;
  return r;
end $$;

-- ── 6. 읽기: 고객사용
--   입장: 홈페이지 열쇠 지문 + 브라우저가 붙인 출처
create or replace function public.jj_cust_open(p_kh text, p_origin text, p_iph text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare k plans_priv.cust_key; u plans_priv.cust; n int; mx int; d date := (now() at time zone 'Asia/Seoul')::date;
begin
  select v into mx from plans_priv.conf where conf.k = 'emb_min';
  select count(*) into n from plans_priv.call x where x.iph = p_iph and x.tier = 'open' and x.at > now() - interval '60 seconds';
  if n >= coalesce(mx, 0) then return jsonb_build_object('st', 429, 'retry', 60); end if;
  select * into k from plans_priv.cust_key y where y.kh = p_kh and y.live and y.kind = 'web' and p_origin = any(y.origins);
  if found then select * into u from plans_priv.cust z where z.id = k.cust and not z.paused and coalesce(z.starts, d) <= d and coalesce(z.ends, d) >= d; end if;
  if u.id is null then perform plans_priv.log('', 'open', null, null, p_origin, p_iph, 403); return jsonb_build_object('st', 403); end if;
  update plans_priv.cust_key set last_at = now() where kh = p_kh and (last_at is null or last_at < now() - interval '10 minutes');
  perform plans_priv.log(u.id, 'open', null, null, p_origin, p_iph, 200); return jsonb_build_object('st', 200, '고객사', u.id, '시험', u.test);
end $$;
--   단지 찾기: 낱말이 모두 이름·시군구·동·도로명·지번 어딘가에 있어야 한다. 하나도 없으면 맞는 낱말이 가장 많은 곳을 「비슷」으로 준다
create or replace function plans_priv.find(p_q text, p_n int) returns jsonb language plpgsql stable security definer set search_path = '' as $$
declare toks text[]; whole text; best int; near boolean := false; r jsonb;
begin
  select coalesce(array_agg(x.t order by x.i), '{}') into toks from (select plans_priv.norm(w) t, i from regexp_split_to_table(btrim(left(p_q, 60)), '\s+') with ordinality s(w, i) where w !~ '^[0-9]+(동|호|층|평|평형)$') x where x.t <> '';
  whole := array_to_string(toks, ''); if length(whole) < 2 or array_length(toks, 1) > 10 then return jsonb_build_object('목록', '[]'::jsonb, '비슷', false); end if;
  with h as (select a.code, a.name, a.road, a.jibun, a.gu, a.dong, a.nn, s.n, s.p, (s.n = array_length(toks, 1) or position(whole in a.nn) > 0 or position(whole in a.na || a.nn) > 0 or position(whole in plans_priv.norm(a.dong) || a.nn) > 0) al
      from plans_priv.apt a cross join lateral (select count(*) filter (where q.v > 0) n, sum(q.v) p from (select case when t ~ '^[0-9]+(번길|로|길)?$' then case when t = any(a.nums) then 3 when position(t in a.nn) > 0 then 2 when exists (select 1 from unnest(a.nums) z where starts_with(z, t)) then 1 else 0 end
        when position(t in a.nn) > 0 then 3 when position(t in a.na) > 0 then 2 else 0 end v from unnest(toks) t) q) s),
    m as (select exists (select 1 from h where al) any_, (select max(n) from h) mx),
    k as (select h.*, not m.any_ nr, h.p + case when nn = whole then 50 when starts_with(nn, whole) then 20 when position(whole in nn) > 0 then 10 else 0 end - length(nn) / 50.0 sc from h, m where case when m.any_ then h.al else array_length(toks, 1) > 1 and m.mx > 0 and h.n = m.mx end order by sc desc, code limit least(p_n, 20))
  select jsonb_build_object('목록', coalesce(jsonb_agg(jsonb_build_object('c', k.code, '이름', k.name, '주소', coalesce(nullif(k.road, ''), nullif(k.jibun, ''), btrim(k.gu || ' ' || k.dong)), '지번', k.jibun, '주택형', (select count(*) from plans_priv.typ t where t.code = k.code)) order by k.sc desc, k.code), '[]'), '비슷', coalesce(bool_or(k.nr), false)) into r from k;
  return r;
end $$;
--   p_kh 가 있으면 고객사 서버(열쇠 지문), 없으면 끼워 넣기 화면(표를 확인한 뒤 고객사 번호로)
--   find · types · plan(끼워 넣기 그림과 격자) · done(확정 앞의 확인) / 서버 전용: rooms(방 넓이) · qty(물량) · coords(좌표 원값, 계약에 있을 때만)
create or replace function public.jj_cust_read(p_cust text, p_kh text, p_tier text, p_code text, p_ord int, p_q text, p_iph text, p_origin text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare u plans_priv.cust; k plans_priv.cust_key; c jsonb; a plans_priv.apt; t plans_priv.typ; e plans_priv.emb; day0 timestamptz := date_trunc('day', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul'; d date := (now() at time zone 'Asia/Seoul')::date;
  n int; w int := 0; one boolean := p_tier in ('plan', 'done', 'qty', 'coords'); pic boolean := p_tier in ('plan', 'qty', 'coords'); r jsonb;
begin
  if p_kh is not null then select * into k from plans_priv.cust_key y where y.kh = p_kh and y.live and y.kind = 'server'; if not found then return jsonb_build_object('st', 403); end if; p_cust := k.cust;
    update plans_priv.cust_key set last_at = now() where kh = p_kh and (last_at is null or last_at < now() - interval '10 minutes'); end if;
  select * into u from plans_priv.cust z where z.id = p_cust and not z.paused and coalesce(z.starts, d) <= d and coalesce(z.ends, d) >= d; if not found then return jsonb_build_object('st', 401); end if;
  if p_kh is null and not exists (select 1 from plans_priv.cust_key y where y.cust = u.id and y.live and y.kind = 'web' and p_origin = any(y.origins)) then return jsonb_build_object('st', 401); end if;
  if p_tier not in ('find', 'types', 'plan', 'done', 'rooms', 'qty', 'coords') or (p_kh is null and p_tier in ('rooms', 'qty', 'coords')) then return jsonb_build_object('st', 400); end if;
  if p_kh is not null and not (p_tier in ('find', 'types') or p_tier = any(u.api)) then return jsonb_build_object('st', 403); end if;
  select coalesce(jsonb_object_agg(conf.k, v), '{}') into c from plans_priv.conf;
  perform pg_advisory_xact_lock(hashtextextended('jj_cust' || u.id || case when p_kh is null then p_iph else '' end, 0));
  if p_kh is null then select count(*) into n from plans_priv.call x where x.iph = p_iph and x.cust = u.id and x.at > now() - interval '60 seconds' and x.st <> 429; if n >= coalesce((c->>'emb_min')::int, 0) then w := 60; end if;
  else select count(*) into n from plans_priv.call x where x.cust = u.id and x.at > now() - interval '60 seconds' and x.st <> 429; if n >= u.min_calls then w := 60; end if; end if;
  if w = 0 and pic and not exists (select 1 from plans_priv.call x where x.cust = u.id and x.iph = p_iph and x.at >= day0 and x.st = 200 and x.code = p_code and x.ord = p_ord) then   -- 새로 여는 주택형만 센다
    if p_kh is null then select count(distinct x.code || ':' || x.ord) into n from plans_priv.call x where x.cust = u.id and x.iph = p_iph and x.at >= day0 and x.st = 200 and x.ord is not null; if n >= coalesce((c->>'emb_person_day')::int, 0) then w := 3600; end if; end if;
    select count(distinct x.code || ':' || x.ord) into n from plans_priv.call x where x.cust = u.id and x.at >= day0 and x.st = 200 and x.ord is not null; if n >= u.day_new then w := 3600; end if; end if;
  if w = 0 and pic then select coalesce(sum(y.n), 0) into n from plans_priv.use_day y where y.day = d and y.cust <> '' and y.st = 200 and y.tier in ('plan', 'qty', 'coords'); if n >= coalesce((c->>'cust_all')::int, 0) then w := 3600; end if; end if;
  if w > 0 then if not exists (select 1 from plans_priv.call x where x.cust = u.id and x.iph = p_iph and x.st = 429 and x.at > now() - interval '60 seconds') then perform plans_priv.log(u.id, p_tier, p_code, p_ord, p_origin, p_iph, 429); end if;
    return jsonb_build_object('st', 429, 'retry', w); end if;
  if p_tier = 'find' then perform plans_priv.log(u.id, 'find', null, null, p_origin, p_iph, 200); return plans_priv.find(p_q, 20) || jsonb_build_object('st', 200, '고객사', u.id); end if;
  select * into a from plans_priv.apt z where z.code = p_code;
  if one and a.code is not null then select * into t from plans_priv.typ z where z.code = p_code and z.ord = p_ord; end if;
  if a.code is null or (one and t.code is null) then perform plans_priv.log(u.id, p_tier, p_code, p_ord, p_origin, p_iph, 404); return jsonb_build_object('st', 404); end if;
  if p_tier in ('plan', 'done') then select * into e from plans_priv.emb z where z.code = p_code and z.ord = p_ord; if e.code is null then perform plans_priv.log(u.id, p_tier, p_code, p_ord, p_origin, p_iph, 404); return jsonb_build_object('st', 404); end if; end if;
  perform plans_priv.log(u.id, p_tier, p_code, case when one then p_ord end, p_origin, p_iph, 200);
  r := jsonb_build_object('st', 200, '고객사', u.id, '시험', u.test, '단지', a.name, '주소', coalesce(nullif(a.road, ''), nullif(a.jibun, ''), btrim(a.gu || ' ' || a.dong)), '지번', a.jibun);
  if one then return r || jsonb_build_object('i', t.ord, '이름', t.name, '전용', t.m2, '평', t.py, '등급', t.grade, '등급사유', t.why, 'z', encode(case when p_tier in ('plan', 'done') then e.z else t.z end, 'base64')); end if;
  return r || jsonb_build_object('주택형', (select jsonb_agg(jsonb_build_object('i', y.ord, '이름', y.name, '전용', y.m2, '표기', '전용 ' || to_char(y.m2, 'FM9990.00') || '㎡', '평', y.py, '등급', y.grade, '등급사유', y.why, '방수', y.nroom, '욕실수', y.nbath)
    || case when p_tier = 'rooms' then jsonb_build_object('방', y.rooms) else '{}'::jsonb end order by y.ord) from plans_priv.typ y where y.code = p_code));
end $$;
--   견적 1건 적기. 세는 규칙은 docs/평형자료_서버이전.md 「견적 1건」
create or replace function public.jj_cust_done(p_cust text, p_uid text, p_who text, p_via text, p_code text, p_ord int, p_rooms int[], p_balc int[], p_m2 float8, p_origin text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare s plans_priv.est; u plans_priv.cust; sec int; y text := ''; g text;
begin
  select * into u from plans_priv.cust z where z.id = p_cust; if not found then return jsonb_build_object('st', 401); end if;
  perform pg_advisory_xact_lock(hashtextextended('jj_est' || p_cust || p_who || p_code || p_ord, 0));
  select * into s from plans_priv.est z where z.cust = p_cust and z.uid = p_uid;   -- 끊겨서 다시 보낸 것은 같은 번호
  if not found then
    select v into sec from plans_priv.conf where k = 'repeat_sec'; select grade into g from plans_priv.typ z where z.code = p_code and z.ord = p_ord;
    if u.test then y := '시험 열쇠';
    elsif exists (select 1 from plans_priv.est z where z.cust = p_cust and z.who = p_who and z.code = p_code and z.ord = p_ord and z.ok and z.at > now() - make_interval(secs => coalesce(sec, 1800))) then y := '되풀이'; end if;
    insert into plans_priv.est(cust, uid, who, via, code, ord, grade, rooms, balc, m2, ok, why, origin) values (p_cust, p_uid, p_who, p_via, p_code, p_ord, coalesce(g, '정식'), p_rooms, p_balc, p_m2, y = '', y, left(p_origin, 80))
      on conflict (cust, uid) do nothing returning * into s;
    if s.id is null then select * into s from plans_priv.est z where z.cust = p_cust and z.uid = p_uid; end if;
  end if;
  return jsonb_build_object('st', 200, '번호', 'JJ' || lpad(s.id::text, 8, '0'), '인정', s.ok, '까닭', s.why);
end $$;

-- ── 7. 월별 집계(정산용)
create or replace view plans_priv.month_use as
  with e as (select cust, to_char(at at time zone 'Asia/Seoul', 'YYYY-MM') m, count(*) filter (where ok) ok, count(*) filter (where ok and grade <> '정식') pend, count(*) filter (where why = '되풀이') rep, count(*) filter (where why = '시험 열쇠') test from plans_priv.est group by 1, 2),
    c as (select cust, to_char(day, 'YYYY-MM') m, sum(n) all_, sum(n) filter (where tier = 'find') find, sum(n) filter (where tier in ('plan', 'qty', 'coords') and st = 200) pic, sum(n) filter (where st = 429) stop from plans_priv.use_day where cust <> '' group by 1, 2)
  select coalesce(e.cust, c.cust) as 고객사, u.name as 이름, coalesce(e.m, c.m) as 달, coalesce(e.ok, 0) as 견적건수, coalesce(e.pend, 0) as 그중_검수전, coalesce(e.rep, 0) as 안센것_되풀이, coalesce(e.test, 0) as 안센것_시험, coalesce(c.all_, 0) as 부른횟수, coalesce(c.find, 0) as 찾기, coalesce(c.pic, 0) as 도면열기, coalesce(c.stop, 0) as 막힘
  from e full join c on c.cust = e.cust and c.m = e.m left join plans_priv.cust u on u.id = coalesce(e.cust, c.cust);
--   구간 요금: 구간마다 그 구간에 든 건수 × 단가를 더한다. 단가를 넣지 않은 고객사는 금액이 비어 있다. 부가세 별도
create or replace view plans_priv.month_bill as
  select m.고객사, m.이름, m.달, m.견적건수, (select sum(greatest(0, least(m.견적건수, coalesce(p.upto, 2147483647)) - p.lo)::bigint * p.won) from (select x.*, coalesce(lag(x.upto) over (order by x.step), 0) lo from plans_priv.price x
    where x.cust = case when exists (select 1 from plans_priv.price z where z.cust = m.고객사) then m.고객사 else '*' end) p) as 금액_부가세별도 from plans_priv.month_use m;
revoke all on plans_priv.month_use, plans_priv.month_bill from public, anon, authenticated;
--   콘솔이 읽는 요약(서비스 열쇠로만)
create or replace function public.jj_plan_stat() returns jsonb language sql stable security definer set search_path = '' as $$
  select jsonb_build_object('단지', (select count(*) from plans_priv.apt), '평형', (select count(*) from plans_priv.typ), '검수전', (select count(*) from plans_priv.typ where grade <> '정식'), '끼워넣기', (select count(*) from plans_priv.emb),
    '마지막_자료', (select max(updated_at) from plans_priv.apt), '적어둔것', (select coalesce(jsonb_object_agg(k, jsonb_build_object('v', v, 'at', at)), '{}') from plans_priv.note),
    '이번달', (select coalesce(jsonb_agg(to_jsonb(b)), '[]') from plans_priv.month_bill b where b.달 = to_char(now() at time zone 'Asia/Seoul', 'YYYY-MM')),
    '사이트_어제', (select coalesce(jsonb_object_agg(tier || ':' || st, n), '{}') from plans_priv.use_day where cust = '' and day = (now() at time zone 'Asia/Seoul')::date - 1)) $$;

-- ── 8. 고객사 넣기(대표 확인 뒤 데이터베이스에서 직접). 열쇠 원문은 이때 한 번만 보인다
create or replace function plans_priv.new_key(p_cust text, p_kind text, p_origins text[] default '{}') returns text language plpgsql set search_path = '' as $$
declare k text := case p_kind when 'web' then 'jw_' else 'js_' end || encode(extensions.gen_random_bytes(24), 'hex'); o text;
begin
  foreach o in array p_origins loop if o !~ '^https://[a-z0-9.-]+(:[0-9]+)?$' then raise exception '홈페이지 주소는 https://이름 까지만(끝에 / 없이): %', o; end if; end loop;
  if p_kind = 'web' and coalesce(array_length(p_origins, 1), 0) = 0 then raise exception '홈페이지 열쇠에는 주소가 하나 이상 있어야 합니다'; end if;
  insert into plans_priv.cust_key(kh, cust, kind, origins, tail) values (encode(extensions.digest(k, 'sha256'), 'hex'), p_cust, p_kind, p_origins, right(k, 4)); return k; end $$;

-- ── 9. 권한: 서버 함수(서비스 열쇠)만
do $$ declare f record; begin
  for f in select p.oid::regprocedure s, n.nspname from pg_proc p join pg_namespace n on n.oid = p.pronamespace where (n.nspname = 'public' and (p.proname like 'jj\_plan\_%' or p.proname in ('jj_cust_open', 'jj_cust_read', 'jj_cust_done'))) or n.nspname = 'plans_priv' loop
    execute format('revoke all on function %s from public, anon, authenticated', f.s); if f.nspname = 'public' then execute format('grant execute on function %s to service_role', f.s); end if;
  end loop; end $$;

-- ── 10. 비공개 그림 창고와 청소
do $$ begin if to_regclass('storage.buckets') is not null then insert into storage.buckets(id, name, public) values ('plans', 'plans', false) on conflict (id) do nothing; end if; end $$;
do $$ begin if exists (select 1 from pg_extension where extname = 'pg_cron') then   -- 부른 기록 원본은 40일만(하루치 횟수와 견적 장부는 남는다)
  perform cron.schedule('jj-plan-call-clean', '41 4 * * *', $c$delete from plans_priv.call where at < now() - interval '40 days'$c$); end if; end $$;
