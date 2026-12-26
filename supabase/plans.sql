-- 2026-12-26 평형별 도면 자료를 서버 뒤로. 설명은 docs/평형자료_서버이전.md
--   제한 값은 여기 적지 않는다(이 저장소가 공개라서) — plans_priv.conf 표에만 둔다. 값이 비어 있으면 읽기는 모두 막힌다(닫힌 쪽이 기본).
create schema if not exists plans_priv;
revoke all on schema plans_priv from public, anon, authenticated;

create table if not exists plans_priv.apt (code text primary key, name text not null, h text not null, updated_at timestamptz not null default now());
create table if not exists plans_priv.typ (
  code text not null references plans_priv.apt(code) on delete cascade, ord int not null,
  name text not null, m2 double precision not null default 0, score int, sum jsonb not null default '{}', nroom int not null default 0, nbath int not null default 0,
  src text, plan jsonb not null, primary key (code, ord));
create table if not exists plans_priv.call (id bigint generated always as identity primary key, at timestamptz not null default now(),
  tier text not null, code text not null, ord int, origin text, iph text not null, st int not null default 200);
create index if not exists call_iph_at on plans_priv.call (iph, at desc);
create index if not exists call_at on plans_priv.call (at desc);
create table if not exists plans_priv.conf (k text primary key, v int not null, note text);
alter table plans_priv.apt enable row level security;
alter table plans_priv.typ enable row level security;
alter table plans_priv.call enable row level security;
alter table plans_priv.conf enable row level security;
revoke all on all tables in schema plans_priv from public, anon, authenticated;

-- 한 단지 넣기(있으면 통째로 바꿈)
create or replace function public.jj_plan_put(p_code text, p_h text, p_doc jsonb) returns int language plpgsql security definer set search_path = '' as $$
declare n int;
begin
  if p_code !~ '^A[0-9]{5,12}$' or jsonb_typeof(p_doc->'평형') is distinct from 'array' or jsonb_array_length(p_doc->'평형') = 0 then raise exception '자료 모양이 다름: %', p_code; end if;
  insert into plans_priv.apt(code, name, h) values (p_code, coalesce(p_doc->>'단지', p_code), p_h)
    on conflict (code) do update set name = excluded.name, h = excluded.h, updated_at = now();
  delete from plans_priv.typ where code = p_code;
  insert into plans_priv.typ(code, ord, name, m2, score, sum, nroom, nbath, src, plan)
  select p_code, (e.i - 1)::int, coalesce(e.t->>'이름', ''), coalesce((e.t->>'전용')::float8, 0), (e.t->>'점수')::float8::int, coalesce(e.t->'plan'->'sum', '{}'),
    (select count(*) from jsonb_array_elements(e.t->'plan'->'rooms') r where r->>'kind' in ('방', '안방')),
    (select count(*) from jsonb_array_elements(e.t->'plan'->'rooms') r where r->>'kind' = '욕실'),
    e.t->>'출처', e.t->'plan'
  from jsonb_array_elements(p_doc->'평형') with ordinality e(t, i);
  get diagnostics n = row_count; return n;
end $$;

-- 읽기: 제한 확인 → 기록 → 자료. 단지 번호 하나씩만. 목록 전체를 주는 길은 없다.
--   p_tier: list(평형 이름만) · rooms(방 넓이, 좌표는 함수가 뺌) · view(한 평형 화면용) · cad(한 평형 편집기용)
--   같은 것을 다시 여는 것(새로고침·천장 높이 바꾸기)은 새로 세지 않는다. 다만 부른 횟수 자체에도 위가 있다.
create or replace function public.jj_plan_read(p_tier text, p_code text, p_ord int, p_near float8, p_iph text, p_origin text) returns jsonb language plpgsql security definer set search_path = '' as $$
declare c jsonb; o int := p_ord; nm text; now_ timestamptz := now(); day0 timestamptz := date_trunc('day', now() at time zone 'Asia/Seoul') at time zone 'Asia/Seoul';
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
  select count(*) filter (where x.at > now_ - interval '60 seconds'), count(*) into a, d from plans_priv.call x where x.iph = p_iph and x.at >= day0 and x.st <> 429;
  if a >= coalesce((c->>'min_calls')::int, 0) then why := 'min'; elsif d >= coalesce((c->>'day_calls')::int, 0) then why := 'day'; end if;
  if why is null then
    select count(distinct x.code || ':' || coalesce(x.ord, -1)) filter (where x.at > now_ - interval '60 seconds'), count(distinct x.code || ':' || coalesce(x.ord, -1)), coalesce(bool_or(x.code = p_code and x.ord is not distinct from o), false)
      into m, d, seen from plans_priv.call x where x.iph = p_iph and x.at >= day0 and x.st = 200 and (case when x.tier in ('list', 'rooms') then 'rooms' else x.tier end) = g;
    if not seen then
      if m >= coalesce((c->>(g || '_min'))::int, 0) then why := 'min'; elsif d >= coalesce((c->>(g || '_day'))::int, 0) then why := 'day';
      else
        select count(*) into tot from plans_priv.call x where x.at >= day0 and x.st = 200 and (case when x.tier in ('list', 'rooms') then 'rooms' else x.tier end) = g;
        if tot >= coalesce((c->>(g || '_all'))::int, 0) then why := 'all'; end if;
      end if;
    end if;
  end if;
  if why is not null then   -- 막힌 기록은 1분에 한 줄만(기록 표가 붇지 않게)
    if not exists (select 1 from plans_priv.call x where x.iph = p_iph and x.st = 429 and x.at > now_ - interval '60 seconds') then
      insert into plans_priv.call(tier, code, ord, origin, iph, st) values (p_tier, left(p_code, 14), o, left(p_origin, 60), p_iph, 429); end if;
    return jsonb_build_object('st', 429, 'retry', case when why = 'min' then 60 else ceil(extract(epoch from day0 + interval '1 day' - now_))::int end);
  end if;
  insert into plans_priv.call(tier, code, ord, origin, iph, st) values (p_tier, left(p_code, 14), o, left(p_origin, 60), p_iph, case when nm is null then 404 else 200 end);
  if nm is null then return jsonb_build_object('st', 404); end if;
  select jsonb_build_object('st', 200, '단지', nm, 'i', o,
      '평형', jsonb_agg(jsonb_build_object('이름', t.name, '전용', t.m2, '점수', t.score, 'sum', t.sum, '방', t.nroom, '욕실', t.nbath)
        || case when p_tier = 'rooms' then jsonb_build_object('plan', jsonb_build_object('mmpp', t.plan->'mmpp', 'rooms', t.plan->'rooms')) else '{}'::jsonb end order by t.ord))
    into r from plans_priv.typ t where t.code = p_code;
  if o is not null then r := r || jsonb_build_object('plan', (select t.plan from plans_priv.typ t where t.code = p_code and t.ord = o)); end if;
  return r;
end $$;

-- 맞추기용(jj-plan-sync 만 부른다)
create or replace function public.jj_plan_hashes() returns jsonb language sql stable security definer set search_path = '' as $$ select coalesce(jsonb_object_agg(code, h), '{}') from plans_priv.apt $$;
create or replace function public.jj_plan_del(p_codes text[]) returns int language plpgsql security definer set search_path = '' as $$
declare n int; begin if coalesce(array_length(p_codes, 1), 0) > 50 then raise exception '한 번에 50곳까지만 뺀다'; end if;
  delete from plans_priv.apt where code = any(p_codes); get diagnostics n = row_count; return n; end $$;

revoke all on function public.jj_plan_put(text, text, jsonb), public.jj_plan_read(text, text, int, float8, text, text), public.jj_plan_hashes(), public.jj_plan_del(text[]) from public, anon, authenticated;
grant execute on function public.jj_plan_put(text, text, jsonb), public.jj_plan_read(text, text, int, float8, text, text), public.jj_plan_hashes(), public.jj_plan_del(text[]) to service_role;

-- 기록은 60일만 둔다
do $$ begin if exists (select 1 from pg_extension where extname = 'pg_cron') then
  perform cron.schedule('jj-plan-call-clean', '41 4 * * *', $c$delete from plans_priv.call where at < now() - interval '60 days'$c$); end if; end $$;
