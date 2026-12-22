-- 무인 운영 코어 1차 스키마 (포스트그레스 17, 슈퍼베이스)
-- 원칙: 테이블은 public, 도우미는 비공개 스키마 app. 전 테이블 RLS. anon 은 아무것도 못 한다.
-- 장치 명령의 상태 전이는 RPC 로만 한다(직접 UPDATE 권한 없음).

create extension if not exists btree_gist with schema extensions;

create schema if not exists app;
revoke all on schema app from public;

-- ───────────────────────── 1. 테이블 ─────────────────────────

create table public.org (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table public.org_member (
  org_id      uuid not null references public.org(id),
  user_id     uuid not null references auth.users(id) on delete cascade,
  role        text not null default 'staff' check (role in ('owner','manager','staff')),
  created_at  timestamptz not null default now(),
  primary key (org_id, user_id)
);
create index org_member_user_idx on public.org_member (user_id);

-- 기존(OLD) 프로젝트 사용자 → 코어 조직 권한 허용목록. 로그인 다리만 읽는다.
create table public.sso_grant (
  old_uid     uuid not null,
  org_id      uuid not null references public.org(id),
  role        text not null default 'owner' check (role in ('owner','manager','staff')),
  created_at  timestamptz not null default now(),
  primary key (old_uid, org_id)
);

create table public.site (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null references public.org(id),
  name        text not null,
  timezone    text not null default 'Asia/Seoul',
  attrs       jsonb not null default '{}'::jsonb,
  active      boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (org_id, id),
  unique (org_id, name)
);

-- 유닛: 객실·매대칸·창고 위치. type 으로 업종 구분, 특화값은 attrs.
create table public.unit (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null,
  site_id     uuid not null,
  type        text not null default 'room',
  name        text not null,
  attrs       jsonb not null default '{}'::jsonb,
  sort        integer not null default 0,
  active      boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  foreign key (org_id, site_id) references public.site (org_id, id),
  unique (org_id, id),
  unique (org_id, site_id, id),
  unique (site_id, name)
);

-- 재고·가용: 숙박은 day 별 요금·판매중지, 매장·물류는 item 별 수량(day 는 null).
create table public.inventory (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null,
  unit_id     uuid not null,
  item        text not null default '',
  day         date,
  qty         numeric not null default 1 check (qty >= 0),
  price       integer check (price >= 0),
  closed      boolean not null default false,
  updated_at  timestamptz not null default now(),
  foreign key (org_id, unit_id) references public.unit (org_id, id),
  unique nulls not distinct (unit_id, item, day)
);

create table public.customer (
  id          uuid primary key default gen_random_uuid(),
  org_id      uuid not null references public.org(id),
  name        text,
  phone       text,
  memo        text,
  attrs       jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (org_id, id)
);
create index customer_phone_idx on public.customer (org_id, phone);

-- 점유: 예약(stay)·막음(block)·판매(sale)를 하나로.
create table public.occupancy (
  id           uuid primary key default gen_random_uuid(),
  org_id       uuid not null,
  site_id      uuid not null,
  unit_id      uuid not null,
  customer_id  uuid,
  kind         text not null default 'stay' check (kind in ('stay','block','sale')),
  status       text not null default 'booked'
               check (status in ('booked','checked_in','checked_out','cancelled','no_show')),
  start_at     timestamptz not null,
  end_at       timestamptz not null,
  source       text not null default 'console',
  source_ref   text,
  guest_count  integer check (guest_count >= 0),
  amount       integer check (amount >= 0),
  memo         text,
  is_test      boolean not null default false,
  created_by   uuid default auth.uid(),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  constraint occupancy_time_ck check (end_at > start_at),
  foreign key (org_id, site_id, unit_id) references public.unit (org_id, site_id, id),
  foreign key (org_id, customer_id) references public.customer (org_id, id),
  unique (org_id, id),
  -- 같은 유닛에서 살아 있는 예약·막음은 시간이 겹칠 수 없다(위반 시 SQLSTATE 23P01).
  constraint occupancy_no_overlap exclude using gist (
    unit_id with =,
    tstzrange(start_at, end_at, '[)') with &&
  ) where (kind in ('stay','block') and status in ('booked','checked_in'))
);
create index occupancy_site_start_idx on public.occupancy (site_id, start_at);
create unique index occupancy_source_ref_uq on public.occupancy (org_id, source, source_ref)
  where source_ref is not null;

create table public.payment (
  id            uuid primary key default gen_random_uuid(),
  org_id        uuid not null references public.org(id),
  occupancy_id  uuid,
  customer_id   uuid,
  amount        integer not null,
  currency      text not null default 'KRW',
  method        text,
  status        text not null default 'pending' check (status in ('pending','paid','refunded','failed')),
  paid_at       timestamptz,
  ext_ref       text,
  memo          text,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  foreign key (org_id, occupancy_id) references public.occupancy (org_id, id),
  foreign key (org_id, customer_id) references public.customer (org_id, id)
);
create index payment_occupancy_idx on public.payment (occupancy_id);

-- 재고 변동 원장: 넣기만 한다(수정·삭제 불가).
create table public.stock_ledger (
  id          bigint generated always as identity primary key,
  org_id      uuid not null,
  unit_id     uuid not null,
  item        text not null,
  delta       numeric not null check (delta <> 0),
  reason      text not null,
  ref_type    text,
  ref_id      uuid,
  memo        text,
  created_by  uuid default auth.uid(),
  created_at  timestamptz not null default now(),
  foreign key (org_id, unit_id) references public.unit (org_id, id)
);
create index stock_ledger_unit_idx on public.stock_ledger (unit_id, item, created_at);

-- 장치. vendit_bridge = 사람이 콘솔에서 기존 벤디트 경로로 대신 실행하는 가상 장치,
-- agent = 현장 통제기(장치 토큰으로 device-api 를 부른다).
create table public.device (
  id            uuid primary key default gen_random_uuid(),
  org_id        uuid not null,
  site_id       uuid not null,
  name          text not null,
  kind          text not null check (kind in ('vendit_bridge','agent')),
  attrs         jsonb not null default '{}'::jsonb,
  active        boolean not null default true,
  last_seen_at  timestamptz,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  foreign key (org_id, site_id) references public.site (org_id, id),
  unique (org_id, id),
  unique (site_id, name)
);

-- 장치 토큰은 해시만, 별도 테이블에(어떤 API 역할에도 권한 없음).
create table public.device_secret (
  device_id   uuid primary key references public.device(id) on delete cascade,
  token_hash  text not null unique,
  created_at  timestamptz not null default now()
);

create table public.device_command (
  id               uuid primary key default gen_random_uuid(),
  org_id           uuid not null,
  device_id        uuid not null,
  occupancy_id     uuid,
  unit_id          uuid,
  kind             text not null check (kind in ('issue_key')),
  payload          jsonb not null default '{}'::jsonb,
  idempotency_key  text not null check (length(idempotency_key) between 8 and 100),
  status           text not null default 'queued'
                   check (status in ('queued','claimed','sent','confirmed','failed','expired')),
  error_code       text,
  result           jsonb not null default '{}'::jsonb,
  created_by       uuid,
  created_at       timestamptz not null default now(),
  claimed_at       timestamptz,
  sent_at          timestamptz,
  finished_at      timestamptz,
  expires_at       timestamptz not null,
  updated_at       timestamptz not null default now(),
  foreign key (org_id, device_id) references public.device (org_id, id),
  foreign key (org_id, occupancy_id) references public.occupancy (org_id, id),
  foreign key (org_id, unit_id) references public.unit (org_id, id),
  unique (org_id, idempotency_key)
);
-- 한 예약에 진행 중인 발급 명령은 하나뿐.
create unique index device_command_one_active_uq on public.device_command (occupancy_id, kind)
  where status in ('queued','claimed','sent');
create index device_command_queue_idx on public.device_command (device_id, created_at)
  where status = 'queued';
create index device_command_org_created_idx on public.device_command (org_id, created_at desc);

-- 명령 상태 변화 기록(감사용, 넣기만).
create table public.device_command_log (
  id           bigint generated always as identity primary key,
  org_id       uuid not null,
  command_id   uuid not null references public.device_command(id),
  from_status  text,
  to_status    text not null,
  actor_type   text not null check (actor_type in ('user','device','system')),
  actor_id     uuid,
  detail       jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now()
);
create index device_command_log_cmd_idx on public.device_command_log (command_id, id);

-- 채널 피드: export = 우리 .ics 내보내기(token 이 주소), import = 남의 .ics 가져오기(2차).
create table public.channel_feed (
  id               uuid primary key default gen_random_uuid(),
  org_id           uuid not null,
  unit_id          uuid not null,
  direction        text not null check (direction in ('export','import')),
  channel          text not null default 'ical',
  token            text not null unique
                   default (replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '')),
  import_url       text,
  active           boolean not null default true,
  last_fetched_at  timestamptz,
  last_synced_at   timestamptz,
  last_status      text,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  foreign key (org_id, unit_id) references public.unit (org_id, id),
  constraint channel_feed_import_ck check (direction = 'export' or import_url is not null)
);
create index channel_feed_unit_idx on public.channel_feed (unit_id);

-- ───────────────────────── 2. 도우미 함수(비공개 스키마) ─────────────────────────

create function app.role_rank(p_role text) returns integer
language sql immutable set search_path = '' as $$
  select case p_role when 'owner' then 3 when 'manager' then 2 when 'staff' then 1 else 0 end
$$;

-- 내가 p_min_role 이상인 조직 목록. 정의자 권한이라 org_member 정책과 재귀하지 않는다.
create function app.my_org_ids(p_min_role text default 'staff') returns uuid[]
language sql stable security definer set search_path = '' as $$
  select coalesce(array_agg(m.org_id), '{}'::uuid[])
  from public.org_member m
  where m.user_id = (select auth.uid())
    and app.role_rank(m.role) >= app.role_rank(p_min_role)
$$;

create function app.require_role(p_org uuid, p_min_role text) returns void
language plpgsql stable security definer set search_path = '' as $$
begin
  if (select auth.uid()) is null or p_org is null
     or not (p_org = any (app.my_org_ids(p_min_role))) then
    raise exception 'forbidden' using errcode = '42501';
  end if;
end
$$;

create function app.hash_token(p_token text) returns text
language sql immutable set search_path = '' as $$
  select encode(sha256(convert_to(p_token, 'UTF8')), 'hex')
$$;

create function app.new_token() returns text
language sql volatile set search_path = '' as $$
  select replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '')
$$;

create function app.touch_updated_at() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.updated_at := now();
  return new;
end
$$;

create function app.deny_change() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'append_only' using errcode = 'P0001';
end
$$;

-- 명령 상태기계의 마지막 방어선: 어떤 경로로 고치든 허용된 전이만 통과.
create function app.device_command_guard() returns trigger
language plpgsql set search_path = '' as $$
begin
  if (new.id, new.org_id, new.device_id, new.kind, new.payload, new.idempotency_key, new.created_at)
       is distinct from
     (old.id, old.org_id, old.device_id, old.kind, old.payload, old.idempotency_key, old.created_at)
     or new.occupancy_id is distinct from old.occupancy_id
     or new.unit_id is distinct from old.unit_id
     or new.created_by is distinct from old.created_by then
    raise exception 'immutable_column' using errcode = 'P0001';
  end if;
  if old.status in ('confirmed','failed','expired') then
    raise exception 'terminal_state' using errcode = 'P0001';
  end if;
  if new.status = old.status then
    raise exception 'invalid_transition' using errcode = 'P0001';
  end if;
  if not (
       (old.status = 'queued'  and new.status in ('claimed','failed','expired'))
    or (old.status = 'claimed' and new.status in ('sent','failed','expired'))
    or (old.status = 'sent'    and new.status in ('confirmed','failed','expired'))
  ) then
    raise exception 'invalid_transition' using errcode = 'P0001';
  end if;
  return new;
end
$$;

-- 상태 전이의 유일한 통로. 잠금 → 전이 → 기록.
create function app.cmd_move(
  p_id uuid, p_to text, p_actor_type text, p_actor_id uuid,
  p_detail jsonb default '{}'::jsonb, p_error_code text default null
) returns public.device_command
language plpgsql security definer set search_path = '' as $$
declare
  c    public.device_command;
  v_from text;
begin
  select * into c from public.device_command where id = p_id for update;
  if not found then
    raise exception 'command_not_found' using errcode = 'P0001';
  end if;
  v_from := c.status;
  -- 대기 시간이 지난 명령은 새로 집어 갈 수 없다(물리 실행 전 단계에서만 막는다).
  if p_to = 'claimed' and c.expires_at <= now() then
    raise exception 'command_expired' using errcode = 'P0001';
  end if;
  update public.device_command set
    status      = p_to,
    error_code  = case when p_to = 'failed' then coalesce(p_error_code, 'failed') else error_code end,
    result      = result || jsonb_build_object(p_to, coalesce(p_detail, '{}'::jsonb)),
    claimed_at  = case when p_to = 'claimed' then now() else claimed_at end,
    sent_at     = case when p_to = 'sent' then now() else sent_at end,
    finished_at = case when p_to in ('confirmed','failed','expired') then now() else finished_at end,
    expires_at  = case when p_to = 'claimed' then now() + interval '5 minutes'
                       when p_to = 'sent'    then now() + interval '24 hours'
                       else expires_at end
  where id = p_id
  returning * into c;
  insert into public.device_command_log (org_id, command_id, from_status, to_status, actor_type, actor_id, detail)
  values (c.org_id, c.id, v_from, p_to, p_actor_type, p_actor_id, coalesce(p_detail, '{}'::jsonb));
  return c;
end
$$;

-- 기한이 지난 진행 중 명령을 expired 로 닫는다. 자동 재시도는 없다.
create function app.expire_stale(p_org uuid default null, p_device uuid default null) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  r record;
  n integer := 0;
begin
  for r in
    select id from public.device_command
    where status in ('queued','claimed','sent') and expires_at <= now()
      and (p_org is null or org_id = p_org)
      and (p_device is null or device_id = p_device)
    for update skip locked
  loop
    perform app.cmd_move(r.id, 'expired', 'system', null, '{}'::jsonb, null);
    n := n + 1;
  end loop;
  return n;
end
$$;

create function app.device_by_token(p_token text) returns public.device
language plpgsql stable security definer set search_path = '' as $$
declare
  d public.device;
begin
  if p_token is null or length(p_token) < 32 then
    raise exception 'invalid_token' using errcode = 'P0001';
  end if;
  select dv.* into d
  from public.device_secret s join public.device dv on dv.id = s.device_id
  where s.token_hash = app.hash_token(p_token) and dv.active;
  if not found then
    raise exception 'invalid_token' using errcode = 'P0001';
  end if;
  return d;
end
$$;

-- ───────────────────────── 3. 트리거 ─────────────────────────

create trigger org_touch            before update on public.org            for each row execute function app.touch_updated_at();
create trigger site_touch           before update on public.site           for each row execute function app.touch_updated_at();
create trigger unit_touch           before update on public.unit           for each row execute function app.touch_updated_at();
create trigger inventory_touch      before update on public.inventory      for each row execute function app.touch_updated_at();
create trigger customer_touch       before update on public.customer       for each row execute function app.touch_updated_at();
create trigger occupancy_touch      before update on public.occupancy      for each row execute function app.touch_updated_at();
create trigger payment_touch        before update on public.payment        for each row execute function app.touch_updated_at();
create trigger device_touch         before update on public.device         for each row execute function app.touch_updated_at();
create trigger channel_feed_touch   before update on public.channel_feed   for each row execute function app.touch_updated_at();
create trigger device_command_touch before update on public.device_command for each row execute function app.touch_updated_at();

create trigger device_command_guard before update on public.device_command
  for each row execute function app.device_command_guard();
create trigger device_command_no_delete before delete on public.device_command
  for each row execute function app.deny_change();
create trigger device_command_log_append_only before update or delete on public.device_command_log
  for each row execute function app.deny_change();
create trigger stock_ledger_append_only before update or delete on public.stock_ledger
  for each row execute function app.deny_change();

-- ───────────────────────── 4. RPC (화면용: authenticated) ─────────────────────────

-- 카드 발급 명령 생성. 같은 중복방지키로 다시 부르면 기존 명령을 돌려준다(deduped=true).
create function public.issue_command_create(
  p_occupancy_id uuid,
  p_idempotency_key text,
  p_device_id uuid default null,
  p_reissue boolean default false
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  o  public.occupancy;
  u  public.unit;
  d  public.device;
  c  public.device_command;
  n  integer;
begin
  select * into o from public.occupancy where id = p_occupancy_id;
  if not found then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  perform app.require_role(o.org_id, 'staff');
  if p_idempotency_key is null or length(p_idempotency_key) not between 8 and 100 then
    raise exception 'invalid_idempotency_key' using errcode = 'P0001';
  end if;

  -- 같은 예약에 대한 동시 요청을 줄 세운다.
  select * into o from public.occupancy where id = p_occupancy_id for update;

  select * into c from public.device_command
  where org_id = o.org_id and idempotency_key = p_idempotency_key;
  if found then
    if c.occupancy_id is distinct from o.id or c.kind <> 'issue_key' then
      raise exception 'idempotency_conflict' using errcode = 'P0001';
    end if;
    return to_jsonb(c) || jsonb_build_object('deduped', true);
  end if;

  perform app.expire_stale(o.org_id, null);

  -- 예약 유효성
  if o.kind <> 'stay' then
    raise exception 'occupancy_not_stay' using errcode = 'P0001';
  end if;
  if o.status not in ('booked','checked_in') then
    raise exception 'occupancy_not_active' using errcode = 'P0001';
  end if;
  if o.end_at <= now() then
    raise exception 'occupancy_ended' using errcode = 'P0001';
  end if;
  if o.start_at > now() + interval '24 hours' then
    raise exception 'too_early' using errcode = 'P0001';
  end if;

  select * into u from public.unit where id = o.unit_id;
  if not u.active then
    raise exception 'unit_inactive' using errcode = 'P0001';
  end if;

  -- 장치 고르기: 지정이 없으면 그 사업장의 켜진 장치가 정확히 하나일 때만 자동 선택.
  if p_device_id is null then
    select count(*) into n from public.device where site_id = o.site_id and active;
    if n <> 1 then
      raise exception 'device_required' using errcode = 'P0001';
    end if;
    select * into d from public.device where site_id = o.site_id and active;
  else
    select * into d from public.device where id = p_device_id and org_id = o.org_id;
    if not found then
      raise exception 'device_not_found' using errcode = 'P0001';
    end if;
    if not d.active then
      raise exception 'device_inactive' using errcode = 'P0001';
    end if;
    if d.site_id <> o.site_id then
      raise exception 'device_site_mismatch' using errcode = 'P0001';
    end if;
  end if;

  if d.kind = 'vendit_bridge' and coalesce(u.attrs ->> 'vendit_room_id', '') = '' then
    raise exception 'unit_not_mapped' using errcode = 'P0001';
  end if;

  if exists (select 1 from public.device_command
             where occupancy_id = o.id and kind = 'issue_key'
               and status in ('queued','claimed','sent')) then
    raise exception 'active_command_exists' using errcode = 'P0001';
  end if;
  if not coalesce(p_reissue, false)
     and exists (select 1 from public.device_command
                 where occupancy_id = o.id and kind = 'issue_key' and status = 'confirmed') then
    raise exception 'already_issued' using errcode = 'P0001';
  end if;

  insert into public.device_command
    (org_id, device_id, occupancy_id, unit_id, kind, payload, idempotency_key, status, created_by, expires_at)
  values (
    o.org_id, d.id, o.id, u.id, 'issue_key',
    jsonb_build_object(
      'action', 'issueKeyCard',
      'unit_name', u.name,
      'room_no', u.attrs ->> 'room_no',
      'vendit_room_id', u.attrs ->> 'vendit_room_id',
      'receipt', false,
      'valid_from', o.start_at,
      'valid_until', o.end_at,
      'reissue', coalesce(p_reissue, false)
    ),
    p_idempotency_key, 'queued', (select auth.uid()), now() + interval '10 minutes'
  )
  returning * into c;

  insert into public.device_command_log (org_id, command_id, from_status, to_status, actor_type, actor_id, detail)
  values (c.org_id, c.id, null, 'queued', 'user', (select auth.uid()), '{}'::jsonb);

  return to_jsonb(c) || jsonb_build_object('deduped', false);
end
$$;

-- 사람이 콘솔에서 대신 실행하는 장치(vendit_bridge)의 명령 전이: claimed / sent / failed.
-- agent 장치의 명령은 아직 대기(queued)일 때 failed(취소)만 할 수 있다.
create function public.command_advance(
  p_command_id uuid,
  p_to text,
  p_detail jsonb default '{}'::jsonb
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  c public.device_command;
  d public.device;
begin
  select * into c from public.device_command where id = p_command_id;
  if not found then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  perform app.require_role(c.org_id, 'staff');
  if p_to is null or p_to not in ('claimed','sent','failed') then
    raise exception 'invalid_target' using errcode = 'P0001';
  end if;
  select * into d from public.device where id = c.device_id;
  if d.kind <> 'vendit_bridge' and not (p_to = 'failed' and c.status = 'queued') then
    raise exception 'not_bridge_device' using errcode = 'P0001';
  end if;
  c := app.cmd_move(
    c.id, p_to, 'user', (select auth.uid()), coalesce(p_detail, '{}'::jsonb),
    case when p_to = 'failed' then coalesce(nullif(p_detail ->> 'error_code', ''), 'failed') end
  );
  return to_jsonb(c);
end
$$;

-- 사람이 현장에서 본 결과 기록. sent 상태에서만. 둘 다 참이면 confirmed, 아니면 failed.
create function public.command_confirm(
  p_command_id uuid,
  p_dispensed boolean,
  p_door_opened boolean,
  p_note text default null
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  c    public.device_command;
  v_to text;
begin
  select * into c from public.device_command where id = p_command_id;
  if not found then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  perform app.require_role(c.org_id, 'staff');
  if p_dispensed is null or p_door_opened is null then
    raise exception 'invalid_argument' using errcode = 'P0001';
  end if;
  if c.status <> 'sent' then
    raise exception 'not_sent' using errcode = 'P0001';
  end if;
  v_to := case when p_dispensed and p_door_opened then 'confirmed' else 'failed' end;
  c := app.cmd_move(
    c.id, v_to, 'user', (select auth.uid()),
    jsonb_build_object('dispensed', p_dispensed, 'door_opened', p_door_opened, 'note', p_note),
    case when not p_dispensed then 'not_dispensed' when not p_door_opened then 'door_not_opened' end
  );
  return to_jsonb(c);
end
$$;

-- 내 조직의 기한 지난 명령 닫기. 닫은 건수.
create function public.command_expire_stale() returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_org uuid;
  n integer := 0;
begin
  if (select auth.uid()) is null then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  foreach v_org in array app.my_org_ids('staff') loop
    n := n + app.expire_stale(v_org, null);
  end loop;
  return n;
end
$$;

-- 현장 통제기 등록. 토큰은 이 응답에서 한 번만 보인다(DB 에는 해시만).
create function public.device_register(
  p_site_id uuid,
  p_name text,
  p_kind text default 'agent'
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  s       public.site;
  d       public.device;
  v_token text;
begin
  select * into s from public.site where id = p_site_id;
  if not found then
    raise exception 'forbidden' using errcode = '42501';
  end if;
  perform app.require_role(s.org_id, 'manager');
  insert into public.device (org_id, site_id, name, kind)
  values (s.org_id, s.id, p_name, p_kind)
  returning * into d;
  v_token := app.new_token();
  insert into public.device_secret (device_id, token_hash) values (d.id, app.hash_token(v_token));
  return jsonb_build_object('device_id', d.id, 'token', v_token);
end
$$;

-- ───────────────────────── 5. RPC (엣지함수용: service_role 전용) ─────────────────────────

-- 장치 폴링 = 대기 명령을 집어 claimed 로 만들고 돌려준다(한 명령은 한 번만 전달된다).
create function public.device_poll(p_token text, p_limit integer default 1) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  d    public.device;
  c    public.device_command;
  r    record;
  v_cmds jsonb := '[]'::jsonb;
begin
  d := app.device_by_token(p_token);
  update public.device set last_seen_at = now() where id = d.id;
  perform app.expire_stale(null, d.id);
  for r in
    select id from public.device_command
    where device_id = d.id and status = 'queued'
    order by created_at
    limit least(greatest(coalesce(p_limit, 1), 1), 10)
    for update skip locked
  loop
    c := app.cmd_move(r.id, 'claimed', 'device', d.id, '{}'::jsonb, null);
    v_cmds := v_cmds || jsonb_build_array(to_jsonb(c));
  end loop;
  return jsonb_build_object(
    'device_id', d.id,
    'server_time', now(),
    'poll_after_ms', 10000,
    'commands', v_cmds
  );
end
$$;

-- 장치 보고: sent / confirmed / failed. 같은 상태를 다시 보고하면 그대로 돌려준다(보고 재전송 안전).
create function public.device_report(
  p_token text,
  p_command_id uuid,
  p_status text,
  p_detail jsonb default '{}'::jsonb
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  d public.device;
  c public.device_command;
begin
  d := app.device_by_token(p_token);
  if p_status is null or p_status not in ('sent','confirmed','failed') then
    raise exception 'invalid_target' using errcode = 'P0001';
  end if;
  select * into c from public.device_command where id = p_command_id and device_id = d.id;
  if not found then
    raise exception 'command_not_found' using errcode = 'P0001';
  end if;
  update public.device set last_seen_at = now() where id = d.id;
  if c.status = p_status then
    return to_jsonb(c);
  end if;
  c := app.cmd_move(
    c.id, p_status, 'device', d.id, coalesce(p_detail, '{}'::jsonb),
    case when p_status = 'failed' then coalesce(nullif(p_detail ->> 'error_code', ''), 'failed') end
  );
  return to_jsonb(c);
end
$$;

-- 로그인 다리 1: 기존 uid 가 허용목록에 있는지, 그 메일의 코어 사용자가 이미 있는지.
create function public.sso_allowed(p_old_uid uuid, p_email text) returns jsonb
language sql stable security definer set search_path = '' as $$
  select jsonb_build_object(
    'allowed', exists (select 1 from public.sso_grant g where g.old_uid = p_old_uid),
    'user_id', (select u.id from auth.users u where lower(u.email) = lower(p_email) limit 1)
  )
$$;

-- 로그인 다리 2: 허용목록대로 조직 구성원으로 붙인다. 붙인(갱신한) 건수.
create function public.sso_attach(p_user_id uuid, p_old_uid uuid) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  n integer;
begin
  insert into public.org_member (org_id, user_id, role)
  select g.org_id, p_user_id, g.role from public.sso_grant g where g.old_uid = p_old_uid
  on conflict (org_id, user_id) do update set role = excluded.role;
  get diagnostics n = row_count;
  return n;
end
$$;

-- iCal 내보내기 자료. 개인정보 없음. 시험 예약(is_test)은 내보내지 않는다.
create function public.ical_feed(p_token text) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  f public.channel_feed;
  v jsonb;
begin
  select * into f from public.channel_feed
  where token = p_token and direction = 'export' and active;
  if not found then
    raise exception 'feed_not_found' using errcode = 'P0001';
  end if;
  update public.channel_feed set last_fetched_at = now() where id = f.id;
  select jsonb_build_object(
    'feed_id', f.id,
    'unit_id', u.id,
    'unit_name', u.name,
    'site_name', s.name,
    'timezone', s.timezone,
    'generated_at', now(),
    'events', coalesce((
      select jsonb_agg(jsonb_build_object(
               'id', o.id, 'start_at', o.start_at, 'end_at', o.end_at, 'updated_at', o.updated_at
             ) order by o.start_at)
      from public.occupancy o
      where o.unit_id = u.id
        and o.kind in ('stay','block')
        and o.status in ('booked','checked_in')
        and not o.is_test
        and o.end_at > now() - interval '1 day'
    ), '[]'::jsonb)
  ) into v
  from public.unit u join public.site s on s.id = u.site_id
  where u.id = f.unit_id;
  return v;
end
$$;

-- ───────────────────────── 6. RLS ─────────────────────────

alter table public.org                enable row level security;
alter table public.org_member         enable row level security;
alter table public.sso_grant          enable row level security;
alter table public.site               enable row level security;
alter table public.unit               enable row level security;
alter table public.inventory          enable row level security;
alter table public.customer           enable row level security;
alter table public.occupancy          enable row level security;
alter table public.payment            enable row level security;
alter table public.stock_ledger       enable row level security;
alter table public.device             enable row level security;
alter table public.device_secret      enable row level security;
alter table public.device_command     enable row level security;
alter table public.device_command_log enable row level security;
alter table public.channel_feed       enable row level security;
-- sso_grant, device_secret 은 정책이 없다 = API 역할로는 아무도 못 본다.

create policy org_select on public.org for select to authenticated
  using (id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy org_update on public.org for update to authenticated
  using (id = any ((select app.my_org_ids('owner'))::uuid[]))
  with check (id = any ((select app.my_org_ids('owner'))::uuid[]));

create policy org_member_select on public.org_member for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy site_select on public.site for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy site_insert on public.site for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy site_update on public.site for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

create policy unit_select on public.unit for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy unit_insert on public.unit for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy unit_update on public.unit for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

create policy inventory_select on public.inventory for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy inventory_insert on public.inventory for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy inventory_update on public.inventory for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy inventory_delete on public.inventory for delete to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

create policy customer_select on public.customer for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy customer_insert on public.customer for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy customer_update on public.customer for update to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy occupancy_select on public.occupancy for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy occupancy_insert on public.occupancy for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy occupancy_update on public.occupancy for update to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy payment_select on public.payment for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy payment_insert on public.payment for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy payment_update on public.payment for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

create policy stock_ledger_select on public.stock_ledger for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy stock_ledger_insert on public.stock_ledger for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy device_select on public.device for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));
create policy device_update on public.device for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

create policy device_command_select on public.device_command for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy device_command_log_select on public.device_command_log for select to authenticated
  using (org_id = any ((select app.my_org_ids('staff'))::uuid[]));

create policy channel_feed_select on public.channel_feed for select to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy channel_feed_insert on public.channel_feed for insert to authenticated
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy channel_feed_update on public.channel_feed for update to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]))
  with check (org_id = any ((select app.my_org_ids('manager'))::uuid[]));
create policy channel_feed_delete on public.channel_feed for delete to authenticated
  using (org_id = any ((select app.my_org_ids('manager'))::uuid[]));

-- ───────────────────────── 7. 권한 ─────────────────────────
-- 먼저 전부 거둔 뒤 필요한 것만 준다(프로젝트 기본 GRANT 유무와 무관하게 같은 결과).

revoke all on
  public.org, public.org_member, public.sso_grant, public.site, public.unit, public.inventory,
  public.customer, public.occupancy, public.payment, public.stock_ledger, public.device,
  public.device_secret, public.device_command, public.device_command_log, public.channel_feed
from public, anon, authenticated, service_role;

-- 앞으로 이 스키마에 생기는 것도 anon 에게는 자동으로 열리지 않게.
alter default privileges in schema public revoke all on tables from anon;
alter default privileges in schema public revoke all on sequences from anon;
alter default privileges in schema public revoke all on functions from anon;

grant usage on schema public to authenticated, service_role;
grant usage on schema app to authenticated, service_role;

-- 화면(로그인 사용자)
grant select                         on public.org                to authenticated;
grant update (name)                  on public.org                to authenticated;
grant select                         on public.org_member         to authenticated;
grant select, insert, update         on public.site               to authenticated;
grant select, insert, update         on public.unit               to authenticated;
grant select, insert, update, delete on public.inventory          to authenticated;
grant select, insert, update         on public.customer           to authenticated;
grant select, insert, update         on public.occupancy          to authenticated;
grant select, insert, update         on public.payment            to authenticated;
grant select, insert                 on public.stock_ledger       to authenticated;
grant select                         on public.device             to authenticated;
grant update (name, active, attrs)   on public.device             to authenticated;
grant select                         on public.device_command     to authenticated;
grant select                         on public.device_command_log to authenticated;
grant select, insert, update, delete on public.channel_feed       to authenticated;

-- 엣지함수(service_role). 명령·기록·토큰·허용목록은 여기서도 직접 못 고친다(RPC 로만).
grant select, insert, update, delete on
  public.org, public.org_member, public.site, public.unit, public.inventory, public.customer,
  public.occupancy, public.payment, public.device, public.channel_feed
to service_role;
grant select, insert on public.stock_ledger       to service_role;
grant select         on public.device_command     to service_role;
grant select         on public.device_command_log to service_role;
grant select         on public.sso_grant          to service_role;

-- 함수: 기본으로 열리는 PUBLIC 실행권을 거두고 역할별로 준다.
revoke all on all functions in schema app from public, anon, authenticated, service_role;
grant execute on function app.role_rank(text)   to authenticated, service_role;
grant execute on function app.my_org_ids(text)  to authenticated, service_role;

revoke all on function public.issue_command_create(uuid, text, uuid, boolean)   from public, anon, authenticated, service_role;
revoke all on function public.command_advance(uuid, text, jsonb)                from public, anon, authenticated, service_role;
revoke all on function public.command_confirm(uuid, boolean, boolean, text)     from public, anon, authenticated, service_role;
revoke all on function public.command_expire_stale()                            from public, anon, authenticated, service_role;
revoke all on function public.device_register(uuid, text, text)                 from public, anon, authenticated, service_role;
revoke all on function public.device_poll(text, integer)                        from public, anon, authenticated, service_role;
revoke all on function public.device_report(text, uuid, text, jsonb)            from public, anon, authenticated, service_role;
revoke all on function public.sso_allowed(uuid, text)                           from public, anon, authenticated, service_role;
revoke all on function public.sso_attach(uuid, uuid)                            from public, anon, authenticated, service_role;
revoke all on function public.ical_feed(text)                                   from public, anon, authenticated, service_role;

grant execute on function public.issue_command_create(uuid, text, uuid, boolean) to authenticated;
grant execute on function public.command_advance(uuid, text, jsonb)              to authenticated;
grant execute on function public.command_confirm(uuid, boolean, boolean, text)   to authenticated;
grant execute on function public.command_expire_stale()                          to authenticated;
grant execute on function public.device_register(uuid, text, text)               to authenticated;

grant execute on function public.device_poll(text, integer)                      to service_role;
grant execute on function public.device_report(text, uuid, text, jsonb)          to service_role;
grant execute on function public.sso_allowed(uuid, text)                         to service_role;
grant execute on function public.sso_attach(uuid, uuid)                          to service_role;
grant execute on function public.ical_feed(text)                                 to service_role;

-- ───────────────────────── 8. 실시간(있을 때만) ─────────────────────────

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
    alter publication supabase_realtime add table public.device_command;
  end if;
end
$$;

notify pgrst, 'reload schema';
