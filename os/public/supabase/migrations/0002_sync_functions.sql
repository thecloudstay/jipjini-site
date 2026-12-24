-- =====================================================================
-- 무인 숙박 「공개용 1판」 얇은 클라우드 — 1단계: 서버 함수(쓰기가 지나는 유일한 문)
-- 설계 근거: docs/unmanned-os/03-설계-C-공개1판-v2.md (2.5, 3.4, 5.6, 6.4)
--
-- 감사 지적 반영 지점:
--  ① 순번은 서버가 관리: device_state.through_seq(받은 최대 순번). 터무니없이 큰/되감긴 순번 처리.
--     조건부 갱신((epoch,seq)가 더 새 것일 때만). 거절 행은 격리 표로, 뒤 행은 계속 진행.
--  ② 기기 쓰기는 sync.push 하나로만. 조직·숙소는 서버가 정하고 요청값은 무시.
--     객실이 그 숙소 소속인지 복합 외래 키로 검증. 행 수 상한은 "계수 열"로. 거절은 예외 아닌 반환값.
--  ④ 기기 끊기(sync.suspend_device), 주인 비밀번호 재설정 "자리"(app.admin_mark_owner_reset).
--  ⑥ 내보내기 판정(app.ical_lookup): 구조적으로 빌 수 있는 상태만 404/503, 그 밖엔 마지막 사본으로 200.
--
-- 모든 쓰기 함수는 security definer. 소유자(배포 때 postgres)는 정책 우회 역할이라 force RLS 를 통과한다.
-- (배포 검사에서 "실제 쓰기 성공"으로 확인한다 — test/isolation_test.sql 시험 16.)
-- =====================================================================

-- ───────────────────────── 0. 상수 ─────────────────────────
-- 상한값(설계 3.4). 바꾸려면 여기만 고친다.
create or replace function sync._cap_booking() returns int  language sql immutable set search_path='' as $$ select 20000 $$;
create or replace function sync._cap_unit()    returns int  language sql immutable set search_path='' as $$ select 100 $$;
create or replace function sync._cap_batch()    returns int  language sql immutable set search_path='' as $$ select 200 $$;
create or replace function sync._cap_body()     returns int  language sql immutable set search_path='' as $$ select 262144 $$;   -- 256KB
create or replace function sync._cap_rpm()      returns int  language sql immutable set search_path='' as $$ select 30 $$;
create or replace function sync._seq_gap()      returns bigint language sql immutable set search_path='' as $$ select 1000000::bigint $$;  -- 터무니없는 순번 간격


-- ───────────────────────── 1. 행 한 개 반영(app.apply_row) ─────────────────────────
-- 반환: jsonb { r:'applied'|'stale'|'rejected', why?:사유 }
-- 조직·숙소·세대는 "인자로 받은 서버가 정한 값"만 쓴다. 요청 본문의 org/site 는 애초에 보지 않는다.
create or replace function app.apply_row(
  p_org uuid, p_site uuid, p_epoch int, p_row jsonb
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  v_table text := p_row ->> 't';
  v_op    text := coalesce(p_row ->> 'op', 'upsert');
  v_seq   bigint := (p_row ->> 'seq')::bigint;
  v_d     jsonb := coalesce(p_row -> 'd', '{}'::jsonb);
  v_id    text  := v_d ->> 'id';
  v_keys  text[];
  v_allow text[];
  v_existing_site uuid;
  v_n     int;
begin
  -- (a) 표 이름 허용 목록
  if v_table not in ('site','unit','booking','cleaning','conflict') then
    return jsonb_build_object('r','rejected','why','unknown_field');
  end if;

  -- (b) 열 이름 허용 목록 대조 — 모르는 열이 하나라도 있으면 거절(손님 열 방어의 넷째 겹, 감사 ⑥/13번 시험)
  v_allow := case v_table
    when 'site'     then array['id','name','timezone']
    when 'unit'     then array['id','name','sort_order','active','deleted_at']
    when 'booking'  then array['id','unit_id','block_unit_id','stay_type','checkin_at','checkout_at',
                               'block_from','block_to','status','source','has_conflict','deleted_at']
    when 'cleaning' then array['unit_id','state']
    when 'conflict' then array['id','unit_id','block_from','block_to','kind','deleted_at']
  end;
  select array_agg(k) into v_keys from jsonb_object_keys(v_d) k;
  if v_keys is not null then
    if exists (select 1 from unnest(v_keys) k where k <> all(v_allow)) then
      return jsonb_build_object('r','rejected','why','unknown_field');
    end if;
  end if;

  -- ── 표별 처리 ──────────────────────────────────────────────
  if v_table = 'site' then
    -- 숙소 이름·시간대만 바꾼다(세대·상태는 서버만). 조건부 갱신.
    update public.site s set
      name = coalesce(v_d->>'name', s.name),
      timezone = coalesce(v_d->>'timezone', s.timezone),
      updated_at = now()
    where s.id = p_site and s.org_id = p_org and p_epoch >= 0;  -- site 는 seq 비교 대상 아님(원본이 클라우드)
    return jsonb_build_object('r','applied');

  elsif v_table = 'unit' then
    if v_id is null then return jsonb_build_object('r','rejected','why','bad_value'); end if;
    begin
      insert into public.unit as u (id, org_id, site_id, name, sort_order, active, epoch, seq, updated_at, deleted_at)
      values (
        v_id::uuid, p_org, p_site,
        left(coalesce(v_d->>'name',''),60),
        coalesce((v_d->>'sort_order')::int,0),
        coalesce((v_d->>'active')::boolean,true),
        p_epoch, v_seq, now(),
        nullif(v_d->>'deleted_at','')::timestamptz
      )
      on conflict (id) do update set
        name=excluded.name, sort_order=excluded.sort_order, active=excluded.active,
        epoch=excluded.epoch, seq=excluded.seq, updated_at=now(), deleted_at=excluded.deleted_at
      where u.org_id = p_org and u.site_id = p_site
        and (u.epoch, u.seq) < (excluded.epoch, excluded.seq);
    exception
      when unique_violation then return jsonb_build_object('r','rejected','why','foreign_id');
      when others then return jsonb_build_object('r','rejected','why','bad_value');
    end;
    get diagnostics v_n = row_count;
    if v_n = 0 then
      -- 0행: 남의 숙소 번호였나, 아니면 더 새 행이 이미 있나
      select site_id into v_existing_site from public.unit where id = v_id::uuid;
      if v_existing_site is not null and v_existing_site <> p_site then
        return jsonb_build_object('r','rejected','why','foreign_id');
      end if;
      return jsonb_build_object('r','stale');       -- 더 새 행이 이미 있음(성공으로 센다)
    end if;
    return jsonb_build_object('r','applied','new', (v_existing_site is null));

  elsif v_table = 'booking' then
    if v_id is null then return jsonb_build_object('r','rejected','why','bad_value'); end if;
    -- 값 형식 검사
    if (v_d->>'status') is null or (v_d->>'status') not in
         ('held','confirmed','checked_in','checked_out','cancelled','no_show')
       or (v_d->>'stay_type') not in ('night','dayuse')
       or (v_d->>'source') not in ('manual','airbnb_block') then
      return jsonb_build_object('r','rejected','why','bad_value');
    end if;
    -- 막는 방이 이 숙소의 객실인지(복합 외래 키 전에 미리 확인해 사유를 또렷이)
    if not exists (select 1 from public.unit u
                   where u.id = (v_d->>'block_unit_id')::uuid and u.site_id = p_site) then
      return jsonb_build_object('r','rejected','why','unit_not_in_site');
    end if;
    if (v_d->>'unit_id') is not null and (v_d->>'unit_id') <> ''
       and not exists (select 1 from public.unit u
                       where u.id = (v_d->>'unit_id')::uuid and u.site_id = p_site) then
      return jsonb_build_object('r','rejected','why','unit_not_in_site');
    end if;
    -- 남의 예약 번호로 덮어쓰기 막기
    select site_id into v_existing_site from public.booking where id = v_id::uuid;
    if v_existing_site is not null and v_existing_site <> p_site then
      return jsonb_build_object('r','rejected','why','foreign_id');
    end if;
    -- 행 수 상한(계수 열로). 새 행일 때만 센다.
    if v_existing_site is null then
      select booking_count into v_n from public.device_state where site_id = p_site for update;
      if coalesce(v_n,0) >= sync._cap_booking() and nullif(v_d->>'deleted_at','') is null then
        return jsonb_build_object('r','rejected','why','row_cap');
      end if;
    end if;
    begin
      insert into public.booking as b (id, org_id, site_id, unit_id, block_unit_id, stay_type,
        checkin_at, checkout_at, block_from, block_to, status, source, has_conflict,
        epoch, seq, updated_at, deleted_at)
      values (
        v_id::uuid, p_org, p_site,
        nullif(v_d->>'unit_id','')::uuid, (v_d->>'block_unit_id')::uuid,
        v_d->>'stay_type', (v_d->>'checkin_at')::timestamptz, (v_d->>'checkout_at')::timestamptz,
        (v_d->>'block_from')::date, (v_d->>'block_to')::date, v_d->>'status', v_d->>'source',
        coalesce((v_d->>'has_conflict')::boolean,false),
        p_epoch, v_seq, now(), nullif(v_d->>'deleted_at','')::timestamptz
      )
      on conflict (id) do update set
        unit_id=excluded.unit_id, block_unit_id=excluded.block_unit_id, stay_type=excluded.stay_type,
        checkin_at=excluded.checkin_at, checkout_at=excluded.checkout_at,
        block_from=excluded.block_from, block_to=excluded.block_to, status=excluded.status,
        source=excluded.source, has_conflict=excluded.has_conflict,
        epoch=excluded.epoch, seq=excluded.seq, updated_at=now(), deleted_at=excluded.deleted_at
      where b.org_id = p_org and b.site_id = p_site
        and (b.epoch, b.seq) < (excluded.epoch, excluded.seq);
    exception
      when unique_violation then return jsonb_build_object('r','rejected','why','foreign_id');
      when others then return jsonb_build_object('r','rejected','why','bad_value');
    end;
    get diagnostics v_n = row_count;
    if v_n = 0 then return jsonb_build_object('r','stale'); end if;
    if v_existing_site is null then
      update public.device_state set booking_count = booking_count + 1 where site_id = p_site;
    end if;
    return jsonb_build_object('r','applied');

  elsif v_table = 'cleaning' then
    if (v_d->>'unit_id') is null then return jsonb_build_object('r','rejected','why','bad_value'); end if;
    if (v_d->>'state') not in ('dirty','cleaning','clean','inspect','blocked') then
      return jsonb_build_object('r','rejected','why','bad_value');
    end if;
    if not exists (select 1 from public.unit u
                   where u.id = (v_d->>'unit_id')::uuid and u.site_id = p_site) then
      return jsonb_build_object('r','rejected','why','unit_not_in_site');
    end if;
    insert into public.cleaning as c (unit_id, org_id, site_id, state, epoch, seq, updated_at)
    values ((v_d->>'unit_id')::uuid, p_org, p_site, v_d->>'state', p_epoch, v_seq, now())
    on conflict (unit_id) do update set
      state=excluded.state, epoch=excluded.epoch, seq=excluded.seq, updated_at=now()
    where c.org_id = p_org and c.site_id = p_site
      and (c.epoch, c.seq) < (excluded.epoch, excluded.seq);
    get diagnostics v_n = row_count;
    if v_n = 0 then return jsonb_build_object('r','stale'); end if;
    return jsonb_build_object('r','applied');

  elsif v_table = 'conflict' then
    if v_id is null then return jsonb_build_object('r','rejected','why','bad_value'); end if;
    if (v_d->>'kind') not in ('import_vs_manual','manual_vs_manual') then
      return jsonb_build_object('r','rejected','why','bad_value');
    end if;
    if not exists (select 1 from public.unit u
                   where u.id = (v_d->>'unit_id')::uuid and u.site_id = p_site) then
      return jsonb_build_object('r','rejected','why','unit_not_in_site');
    end if;
    select site_id into v_existing_site from public.conflict where id = v_id::uuid;
    if v_existing_site is not null and v_existing_site <> p_site then
      return jsonb_build_object('r','rejected','why','foreign_id');
    end if;
    begin
      insert into public.conflict as k (id, org_id, site_id, unit_id, block_from, block_to, kind,
        epoch, seq, updated_at, deleted_at)
      values (v_id::uuid, p_org, p_site, (v_d->>'unit_id')::uuid,
        (v_d->>'block_from')::date, (v_d->>'block_to')::date, v_d->>'kind',
        p_epoch, v_seq, now(), nullif(v_d->>'deleted_at','')::timestamptz)
      on conflict (id) do update set
        unit_id=excluded.unit_id, block_from=excluded.block_from, block_to=excluded.block_to,
        kind=excluded.kind, epoch=excluded.epoch, seq=excluded.seq,
        updated_at=now(), deleted_at=excluded.deleted_at
      where k.org_id = p_org and k.site_id = p_site
        and (k.epoch, k.seq) < (excluded.epoch, excluded.seq);
    exception when others then return jsonb_build_object('r','rejected','why','bad_value'); end;
    get diagnostics v_n = row_count;
    if v_n = 0 then return jsonb_build_object('r','stale'); end if;
    return jsonb_build_object('r','applied');
  end if;

  return jsonb_build_object('r','rejected','why','unknown_field');
end $$;


-- ───────────────────────── 2. sync.push — 변경분 올리기(기기 전용) ─────────────────────────
create or replace function sync.push(p_epoch int, p_status jsonb, p_rows jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_uid  uuid := (select auth.uid());
  v_org  uuid; v_site uuid; v_state text; v_epoch int;
  v_now  timestamptz := now();
  v_win_start timestamptz; v_win_calls int;
  v_row  jsonb; v_res jsonb; v_r text; v_why text; v_seq bigint;
  v_max_seq bigint := 0;
  v_results jsonb := '[]'::jsonb;
  v_applied int := 0; v_stale int := 0; v_rej int := 0;
begin
  -- ① 호출자는 기기 계정이어야 한다. 조직·숙소는 "여기서" 정해지고 요청값을 믿지 않는다(감사 ②).
  select m.org_id, m.site_id into v_org, v_site
    from public.org_member m where m.user_id = v_uid and m.role = 'device';
  if v_site is null then
    return jsonb_build_object('ok', false, 'why', 'not_device');
  end if;

  -- ② 숙소 행을 잠그고 상태·세대를 본다
  select s.state, s.epoch into v_state, v_epoch from public.site s
    where s.id = v_site and s.org_id = v_org and s.deleted_at is null for update;
  if v_state is null or v_state = 'suspended' then
    return jsonb_build_object('ok', false, 'why', 'site_closed');
  end if;
  if p_epoch <> v_epoch then
    return jsonb_build_object('ok', false, 'why', 'epoch_mismatch', 'epoch', v_epoch);
  end if;

  -- device_state 가 없으면 만든다
  insert into public.device_state(site_id, org_id) values (v_site, v_org)
    on conflict (site_id) do nothing;

  -- ③-a 분당 호출 수 제한(반환값으로. 예외 아님 — 호출 수·순번 되감기 방지, 감사 ②)
  select win_start, win_calls into v_win_start, v_win_calls
    from public.device_state where site_id = v_site for update;
  if v_win_start is null or v_now - v_win_start > interval '60 seconds' then
    v_win_start := v_now; v_win_calls := 1;
  else
    v_win_calls := v_win_calls + 1;
  end if;
  update public.device_state set win_start = v_win_start, win_calls = v_win_calls,
    last_contact_at = v_now
    where site_id = v_site;
  if v_win_calls > sync._cap_rpm() then
    return jsonb_build_object('ok', false, 'why', 'rate_limited', 'epoch', v_epoch);
  end if;

  -- ③-b 묶음 크기·본문 크기(반환값으로. 통신 오류처럼 취급해 나눠 다시 보냄)
  if p_rows is not null and jsonb_typeof(p_rows) = 'array' then
    if jsonb_array_length(p_rows) > sync._cap_batch()
       or octet_length(p_rows::text) > sync._cap_body() then
      return jsonb_build_object('ok', false, 'why', 'too_large', 'epoch', v_epoch);
    end if;
  end if;

  -- ③-c 순번 온전성(감사 ①): 터무니없이 큰 순번이 하나라도 있으면 세대 올려 강제 재동기화
  if p_rows is not null and jsonb_typeof(p_rows) = 'array' then
    for v_row in select * from jsonb_array_elements(p_rows) loop
      v_seq := (v_row->>'seq')::bigint;
      if v_seq is null or v_seq <= 0 then
        continue;  -- 개별 행 bad_value 는 apply_row 가 잡는다
      end if;
      if v_seq > (select through_seq from public.device_state where site_id = v_site) + sync._seq_gap() then
        update public.site set epoch = epoch + 1, state = 'resyncing', updated_at = v_now
          where id = v_site;
        update public.device_state set through_seq = 0, booking_count = booking_count,
          unit_count = unit_count where site_id = v_site;
        return jsonb_build_object('ok', false, 'why', 'epoch_bumped',
          'epoch', v_epoch + 1, 'reason', 'seq_out_of_range');
      end if;
    end loop;
  end if;

  -- ④ 행마다 반영(순번 오름차순). 거절 행은 격리 표로 옮기고 다음 행 진행(대기열 안 막힘, 감사 ①).
  if p_rows is not null and jsonb_typeof(p_rows) = 'array' then
    for v_row in
      select e from jsonb_array_elements(p_rows) e
      order by (e->>'seq')::bigint
    loop
      v_seq := (v_row->>'seq')::bigint;
      v_res := app.apply_row(v_org, v_site, v_epoch, v_row);
      v_r := v_res->>'r'; v_why := v_res->>'why';
      if v_seq is not null and v_seq > v_max_seq then v_max_seq := v_seq; end if;
      if v_r = 'applied' then
        v_applied := v_applied + 1;
      elsif v_r = 'stale' then
        v_stale := v_stale + 1;
        v_results := v_results || jsonb_build_object('seq', v_seq, 'r', 'stale');
      else
        v_rej := v_rej + 1;
        insert into public.quarantine(org_id, site_id, table_name, row_id, seq, reason)
          values (v_org, v_site, coalesce(v_row->>'t','?'),
                  coalesce(v_row->'d'->>'id', v_row->'d'->>'unit_id','?'),
                  coalesce(v_seq,0), coalesce(v_why,'rejected'));
        v_results := v_results || jsonb_build_object('seq', v_seq, 'r', 'rejected', 'why', v_why);
      end if;
    end loop;
  end if;

  -- 받은 최대 순번 갱신(이 순번까지는 전부 올렸거나 격리했음, 감사 ①)
  update public.device_state set
    through_seq = greatest(through_seq, v_max_seq),
    last_push_ok_at = v_now
    where site_id = v_site;

  -- ⑤ device_state 에 상태 숫자 기록(p_status 의 숫자만. 글자 값은 판 번호 20자뿐)
  if p_status is not null then
    update public.device_state set
      pending_count      = coalesce((p_status->>'pending_count')::int, pending_count),
      oldest_pending_sec = coalesce((p_status->>'oldest_pending_sec')::int, oldest_pending_sec),
      rejected_count     = coalesce((p_status->>'rejected_count')::int, rejected_count),
      rejected_booking   = coalesce((p_status->>'rejected_booking')::int, rejected_booking),
      disk_free_mb       = coalesce((p_status->>'disk_free_mb')::int, disk_free_mb),
      feed_fail_count    = coalesce((p_status->>'feed_fail_count')::int, feed_fail_count),
      backup_ok_at       = coalesce(nullif(p_status->>'backup_ok_at','')::timestamptz, backup_ok_at),
      app_version        = coalesce(left(nullif(p_status->>'app_version',''),20), app_version)
      where site_id = v_site;
  end if;

  -- ⑥ 응답: 숙소 상태, 세대, 계정 목록 판 번호, applied 가 아닌 행 목록만
  return jsonb_build_object(
    'ok', true,
    'epoch', v_epoch,
    'site_state', v_state,
    'member_version', (select member_version from public.site where id = v_site),
    'counts', jsonb_build_object('applied', v_applied, 'stale', v_stale, 'rejected', v_rej),
    'results', v_results
  );
end $$;


-- ───────────────────────── 3. sync.pull_control — 계정 목록·숙소 상태(기기 전용) ─────────────────────────
-- 판 번호(member_version)가 바뀌었을 때만 부른다. 기기가 받아 로컬 계정 목록을 맞춘다.
create or replace function sync.pull_control()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v_org uuid; v_site uuid; v_members jsonb;
begin
  select m.org_id, m.site_id into v_org, v_site
    from public.org_member m where m.user_id = v_uid and m.role = 'device';
  if v_site is null then return jsonb_build_object('ok', false, 'why', 'not_device'); end if;

  select coalesce(jsonb_agg(jsonb_build_object(
           'user_id', m.user_id, 'login_id', u.email, 'role', m.role)), '[]'::jsonb)
    into v_members
    from public.org_member m join auth.users u on u.id = m.user_id
    where m.org_id = v_org and m.role in ('owner','staff');

  return jsonb_build_object('ok', true,
    'site_state', (select state from public.site where id = v_site),
    'epoch', (select epoch from public.site where id = v_site),
    'member_version', (select member_version from public.site where id = v_site),
    'members', v_members);
end $$;


-- ───────────────────────── 4. 재동기화(기기 전용) ─────────────────────────
-- begin_resync: 세대 올림 + 상태 resyncing + through_seq 0. 이때부터 내보내기는 오류 응답.
create or replace function sync.begin_resync()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v_org uuid; v_site uuid; v_epoch int;
begin
  select m.org_id, m.site_id into v_org, v_site
    from public.org_member m where m.user_id = v_uid and m.role = 'device';
  if v_site is null then return jsonb_build_object('ok', false, 'why', 'not_device'); end if;
  update public.site set epoch = epoch + 1, state = 'resyncing', updated_at = now()
    where id = v_site and org_id = v_org returning epoch into v_epoch;
  update public.device_state set through_seq = 0 where site_id = v_site;
  return jsonb_build_object('ok', true, 'epoch', v_epoch);
end $$;

-- finish_resync: 옛 세대 행 지움 표시 + 상태 active 복귀. (대조는 verify 가 따로 한다.)
create or replace function sync.finish_resync()
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v_org uuid; v_site uuid; v_epoch int; v_n int; v_cnt int;
begin
  select m.org_id, m.site_id into v_org, v_site
    from public.org_member m where m.user_id = v_uid and m.role = 'device';
  if v_site is null then return jsonb_build_object('ok', false, 'why', 'not_device'); end if;
  select epoch into v_epoch from public.site where id = v_site;

  update public.booking  set deleted_at = now()
    where site_id = v_site and epoch < v_epoch and deleted_at is null;
  get diagnostics v_n = row_count;
  update public.unit     set deleted_at = now()
    where site_id = v_site and epoch < v_epoch and deleted_at is null;
  update public.conflict set deleted_at = now()
    where site_id = v_site and epoch < v_epoch and deleted_at is null;

  -- booking_count 다시 계산(지움 아닌 살아 있는 행)
  select count(*) into v_cnt from public.booking where site_id = v_site and deleted_at is null;
  update public.device_state set booking_count = v_cnt where site_id = v_site;

  update public.site set state = 'active', updated_at = now() where id = v_site;
  return jsonb_build_object('ok', true, 'epoch', v_epoch, 'retired', v_n);
end $$;


-- ───────────────────────── 5. sync.verify — 막힌 밤 지문 대조(기기 전용) ─────────────────────────
-- p_units: [{unit_id, nights, digest}] — 기기가 계산한 것. 서버가 같은 방식으로 다시 계산해 비교.
create or replace function sync.verify(p_units jsonb)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_uid uuid := (select auth.uid()); v_org uuid; v_site uuid; v_tz text;
  v_u jsonb; v_unit uuid; v_srv_digest text; v_srv_nights int; v_mismatch jsonb := '[]'::jsonb;
  v_today date;
begin
  select m.org_id, m.site_id into v_org, v_site
    from public.org_member m where m.user_id = v_uid and m.role = 'device';
  if v_site is null then return jsonb_build_object('ok', false, 'why', 'not_device'); end if;
  select timezone into v_tz from public.site where id = v_site;
  v_today := (now() at time zone v_tz)::date;

  for v_u in select * from jsonb_array_elements(coalesce(p_units,'[]'::jsonb)) loop
    v_unit := (v_u->>'unit_id')::uuid;
    -- 서버 지문: 이 방을 막는 살아 있는 예약의 오늘~365일 막힌 밤 집합을 모아 정렬 후 sha256
    with nights as (
      select distinct d::date as n
      from public.booking b,
           lateral generate_series(greatest(b.block_from, v_today),
                                   b.block_to - 1, interval '1 day') d
      where b.block_unit_id = v_unit and b.site_id = v_site
        and b.deleted_at is null
        and b.status in ('held','confirmed','checked_in')
        and b.block_to - 1 >= v_today
    ), joined as (
      select string_agg(to_char(n,'YYYY-MM-DD'), ',' order by n) s, count(*) c from nights
    )
    select encode(sha256(convert_to(coalesce(s,''),'UTF8')),'hex'), coalesce(c,0)
      into v_srv_digest, v_srv_nights from joined;

    if v_srv_digest is distinct from (v_u->>'digest') then
      v_mismatch := v_mismatch || jsonb_build_object(
        'unit_id', v_unit, 'server_nights', v_srv_nights, 'device_nights', (v_u->>'nights')::int);
    end if;
  end loop;

  if jsonb_array_length(v_mismatch) > 0 then
    update public.site set state = 'uncertain', updated_at = now()
      where id = v_site and state = 'active';
    return jsonb_build_object('ok', false, 'why', 'mismatch', 'units', v_mismatch);
  end if;
  update public.device_state set verify_ok_at = now() where site_id = v_site;
  return jsonb_build_object('ok', true);
end $$;


-- ───────────────────────── 6. sync.suspend_device — 기기 끊기(주인 전용, 감사 ④) ─────────────────────────
-- 소속 행을 직접 못 쓰므로(정책상), 이 함수가 유일한 실행 수단이다.
-- 주인이 자기 조직의 숙소에 대해서만. 숙소 상태 suspended + 세대 올림 + 기기 계정 삭제.
create or replace function sync.suspend_device(p_site_id uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_uid uuid := (select auth.uid()); v_org uuid;
begin
  select s.org_id into v_org from public.site s
    where s.id = p_site_id
      and exists (select 1 from public.org_member m
                  where m.org_id = s.org_id and m.user_id = v_uid and m.role = 'owner');
  if v_org is null then return jsonb_build_object('ok', false, 'why', 'not_owner'); end if;

  delete from public.org_member where site_id = p_site_id and role = 'device';
  update public.site set state = 'suspended', epoch = epoch + 1, updated_at = now()
    where id = p_site_id;
  insert into public.account_log(org_id, actor, action) values (v_org, v_uid, 'device_suspended');
  return jsonb_build_object('ok', true);
end $$;


-- ───────────────────────── 7. 주인 비밀번호 재설정 "자리"(내부 도구, 감사 ④) ─────────────────────────
-- 실제 비밀번호 변경은 슈퍼베이스 인증 관리 API 로 우리 내부 도구(서비스 역할)가 한다(README).
-- 여기서는 본인 확인 통과 사실을 account_log 에 남기는 자리만 둔다. 사람 토큰으로는 부를 수 없다.
create or replace function app.admin_mark_owner_reset(p_org uuid, p_actor uuid)
returns void language sql security definer set search_path = '' as $$
  insert into public.account_log(org_id, actor, action) values (p_org, p_actor, 'owner_reset');
$$;


-- ───────────────────────── 8. app.ical_lookup — 내보내기 판정(감사 ⑥) ─────────────────────────
-- 엣지 함수 ical 이 서비스 역할로 부른다. 토큰 해시로 객실을 찾아 상태를 판정하고,
-- 신선할 때만 막힌 밤 범위를 돌려준다. 달력 글(.ics) 만들기는 엣지 함수가 한다(os/supabase/functions/ical 재사용).
--
-- 판정 원칙: "구조적으로 빌 수 있는 상태"(짝짓기 직후·재동기화·정지·해지·무효 토큰)에서만 오류.
--            그 밖(꺼짐·끊김·밀림·격리·낡음)은 "마지막 사본으로 200"이 아니라...
--   다시: 설계 5.6 표를 그대로 따른다 —
--     · active + 신선(접촉 25분 이내, 가장 오래 밀린 행 600초 이하, 격리 예약 0) → 200 + 달력
--     · 가장 오래 밀린 행 600초 초과 → 503(밀림·정체)
--     · 접촉 25분 초과 / 격리 예약 1+ / state=uncertain → 503(불확실)
--     · state in (resyncing,setup) → 503(다시 올리는 중·재짝짓기)
--     · state=suspended → 503(기기 끊김)
--     · 토큰 없음/회수/조직 삭제 → 404
--     · 토큰당 시간당 12회 초과 → 429
--   어떤 503·404·429 에도 달력 본문을 싣지 않는다. "사건 없는 200"으로 대신하지 않는다.
create or replace function app.ical_lookup(p_token_hash text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare
  v_ex record; v_site record; v_ds record; v_now timestamptz := now();
  v_win_start timestamptz; v_win_hits int; v_nights jsonb;
begin
  select e.id, e.org_id, e.site_id, e.unit_id, e.revoked_at, e.win_start, e.win_hits
    into v_ex
    from public.ical_export e where e.token_hash = p_token_hash;
  if v_ex.id is null or v_ex.revoked_at is not null then
    return jsonb_build_object('http', 404, 'reason', 'no_token');
  end if;

  select s.state, s.deleted_at into v_site from public.site s where s.id = v_ex.site_id;
  if v_site.deleted_at is not null or v_site.state is null then
    return jsonb_build_object('http', 404, 'reason', 'org_gone');
  end if;

  -- 토큰당 시간당 12회 제한
  if v_ex.win_start is null or v_now - v_ex.win_start > interval '1 hour' then
    v_win_start := v_now; v_win_hits := 1;
  else
    v_win_start := v_ex.win_start; v_win_hits := v_ex.win_hits + 1;
  end if;
  update public.ical_export set win_start = v_win_start, win_hits = v_win_hits where id = v_ex.id;
  if v_win_hits > 12 then
    return jsonb_build_object('http', 429, 'reason', 'too_many');
  end if;

  select * into v_ds from public.device_state where site_id = v_ex.site_id;

  -- 구조적으로 빌 수 있는 상태(503/404 우선)
  if v_site.state = 'suspended' then
    return jsonb_build_object('http', 503, 'reason', 'suspended');
  elsif v_site.state in ('resyncing','setup') then
    return jsonb_build_object('http', 503, 'reason', 'resync');
  elsif v_site.state = 'uncertain' then
    return jsonb_build_object('http', 503, 'reason', 'uncertain');
  elsif v_ds.site_id is null or v_ds.last_contact_at is null
        or v_now - v_ds.last_contact_at > interval '25 minutes' then
    return jsonb_build_object('http', 503, 'reason', 'uncertain');   -- 꺼짐·끊김 구분 불가
  elsif coalesce(v_ds.rejected_booking,0) > 0 then
    return jsonb_build_object('http', 503, 'reason', 'uncertain');
  elsif coalesce(v_ds.oldest_pending_sec,0) > 600 then
    return jsonb_build_object('http', 503, 'reason', 'stale');
  end if;

  -- 신선: 이 객실을 막는 살아 있는 "수동" 예약의 막힌 밤 범위. 외부 차단은 내보내지 않는다(되돌이 고리 방지).
  select coalesce(jsonb_agg(jsonb_build_object('from', block_from, 'to', block_to)
                            order by block_from), '[]'::jsonb)
    into v_nights
    from public.booking
    where block_unit_id = v_ex.unit_id and site_id = v_ex.site_id
      and deleted_at is null and source = 'manual'
      and status in ('held','confirmed','checked_in');

  return jsonb_build_object('http', 200, 'reason', 'fresh',
    'unit_id', v_ex.unit_id, 'nights', v_nights);
end $$;


-- ───────────────────────── 9. 함수 실행권한(감사 ③) ─────────────────────────
-- 기기·사람이 부르는 sync.* 는 authenticated 에만. 내부용 app.* 는 service_role 에만(또는 아무에게도).
revoke all on all functions in schema sync from public, anon;
revoke all on all functions in schema app  from public, anon;

grant execute on function sync.push(int, jsonb, jsonb) to authenticated;
grant execute on function sync.pull_control()           to authenticated;
grant execute on function sync.begin_resync()           to authenticated;
grant execute on function sync.finish_resync()          to authenticated;
grant execute on function sync.verify(jsonb)            to authenticated;
grant execute on function sync.suspend_device(uuid)     to authenticated;

-- 내부 도구(서비스 역할)만: 내보내기 판정과 주인 재설정 자리
grant execute on function app.ical_lookup(text)              to service_role;
grant execute on function app.admin_mark_owner_reset(uuid, uuid) to service_role;

-- 상수 함수는 sync.push 내부에서만 쓰이므로 외부 실행권을 주지 않는다(definer 안에서 호출됨).
