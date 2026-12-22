create or replace function public.command_advance(
  p_command_id uuid,
  p_to text,
  p_detail jsonb default '{}'::jsonb
) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  c public.device_command;
  d public.device;
begin
  select * into c from public.device_command where id = p_command_id for update;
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
create or replace function public.command_confirm(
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
  select * into c from public.device_command where id = p_command_id for update;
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
create or replace function public.device_report(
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
  select * into c from public.device_command where id = p_command_id and device_id = d.id for update;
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
create or replace function app.cmd_move(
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
  if p_to = 'claimed' then
    perform 1 from public.occupancy o
     where o.id = c.occupancy_id and o.status in ('booked','checked_in') and o.end_at > now()
       and o.unit_id = c.unit_id
       and o.start_at = (c.payload->>'valid_from')::timestamptz
       and o.end_at   = (c.payload->>'valid_until')::timestamptz
       for share;
    if not found then
      raise exception 'occupancy_changed' using errcode = 'P0001';
    end if;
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
create or replace function public.device_poll(p_token text, p_limit integer default 1) returns jsonb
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
    begin
      c := app.cmd_move(r.id, 'claimed', 'device', d.id, '{}'::jsonb, null);
      v_cmds := v_cmds || jsonb_build_array(to_jsonb(c));
    exception when sqlstate 'P0001' then
      if sqlerrm <> 'occupancy_changed' then raise; end if;
      perform app.cmd_move(r.id, 'failed', 'system', null, '{}'::jsonb, 'occupancy_changed');
    end;
  end loop;
  return jsonb_build_object(
    'device_id', d.id,
    'server_time', now(),
    'poll_after_ms', 10000,
    'commands', v_cmds
  );
end
$$;
alter default privileges revoke execute on functions from public;
alter default privileges in schema public revoke all on tables from authenticated;
alter default privileges in schema public revoke all on functions from authenticated;


-- 한 번이라도 집어 간(claimed) 발급이 있으면 카드가 나갔을 수 있다 → 재발급 확인(p_reissue=true) 필요
do $$
declare v text; n text;
begin
  v := pg_get_functiondef('public.issue_command_create(uuid,text,uuid,boolean)'::regprocedure);
  n := replace(v, $q$and kind = 'issue_key' and status = 'confirmed')$q$, $q$and kind = 'issue_key' and claimed_at is not null)$q$);
  if n = v then raise exception 'patch_target_not_found'; end if;
  execute n;
end
$$;
