-- =====================================================================
-- 무인 숙박 「공개용 1판」 얇은 클라우드 — 2단계: 엣지 함수 받침 (쓰기를 한 거래로 묶는 내부 함수)
-- 설계 근거: docs/unmanned-os/03-설계-C-공개1판-v2.md (3.2, 3.4, 3.5, 4.3)
--
-- 이 파일은 "엣지 함수(signup·invite-accept·pair-device·org-terminate)만" 부르는 받침이다.
-- 모두 service_role 전용(비밀 열쇠). 사람·기기·익명 토큰으로는 절대 부를 수 없다(감사 ⓐ·③).
-- 엣지 함수가 계정을 만든 "뒤", 여러 표에 걸친 쓰기를 "한 거래"로 끝내려고 둔다.
-- (PostgREST 로 표를 하나씩 쓰면 중간 실패 때 반쪽만 남는다. 그래서 여기로 모은다.)
--
-- 1단계(0001·0002)는 손대지 않는다. 격리 자체 시험(test/isolation_test.sql)은 그대로 통과한다.
-- =====================================================================

-- ───────────────────────── 1. 주소별 호출 수 제한 표 ─────────────────────────
-- 설계 3.4: signup·pair-device 는 "주소별 분당 5회". 엣지 함수가 이 표로 센다.
-- RLS 켜고 정책을 하나도 두지 않는다 → service_role(정책 우회)만 닿는다. 사람·익명 0.
create table public.edge_throttle (
  bucket     text primary key,                 -- 예: 'signup:1.2.3.4', 'pair:1.2.3.4'
  win_start  timestamptz not null default now(),
  win_calls  int not null default 0
);
alter table public.edge_throttle enable row level security;
alter table public.edge_throttle force  row level security;
revoke all on public.edge_throttle from anon, authenticated, public;


-- ───────────────────────── 2. app.edge_throttle_hit — 한 번 센다(반환값) ─────────────────────────
-- 돌려주는 값: true 면 허용, false 면 한도 초과. 예외를 던지지 않는다(설계 ⓔ, 반환값 원칙).
create or replace function app.edge_throttle_hit(p_bucket text, p_limit int, p_window_sec int)
returns boolean language plpgsql security definer set search_path = '' as $$
declare v_now timestamptz := now(); v_start timestamptz; v_calls int;
begin
  insert into public.edge_throttle(bucket, win_start, win_calls)
    values (p_bucket, v_now, 1)
  on conflict (bucket) do update set
    win_start = case when v_now - public.edge_throttle.win_start > make_interval(secs => p_window_sec)
                     then v_now else public.edge_throttle.win_start end,
    win_calls = case when v_now - public.edge_throttle.win_start > make_interval(secs => p_window_sec)
                     then 1 else public.edge_throttle.win_calls + 1 end
  returning win_calls into v_calls;
  return v_calls <= p_limit;
end $$;


-- ───────────────────────── 3. app.signup_commit — 주인 가입의 표 쓰기(한 거래) ─────────────────────────
-- 엣지 함수가 (ⓐ 시범코드 소진 ⓑ 유출 비번 검사 ⓒ 인증 사용자 생성)까지 끝낸 "뒤" 부른다.
-- 조직 + 주인 소속 + 숙소 1곳 + 자기 확인 기록 + 첫 짝짓기 코드를 한 번에 넣는다.
-- p_consents: [{"kind":"terms","doc_version":"..."}, ...] (kind 는 consent_log 의 허용 목록만)
create or replace function app.signup_commit(
  p_owner uuid, p_org_name text, p_site_name text, p_timezone text,
  p_pairing_hash text, p_pairing_expires timestamptz, p_consents jsonb
) returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_org uuid; v_site uuid; v_c jsonb;
begin
  insert into public.org(name, created_by)
    values (left(coalesce(p_org_name,''),120), p_owner) returning id into v_org;

  insert into public.site(org_id, name, timezone, state)
    values (v_org, left(coalesce(p_site_name,''),120), coalesce(nullif(p_timezone,''),'Asia/Seoul'), 'setup')
    returning id into v_site;

  insert into public.org_member(org_id, user_id, role) values (v_org, p_owner, 'owner');

  for v_c in select * from jsonb_array_elements(coalesce(p_consents,'[]'::jsonb)) loop
    insert into public.consent_log(org_id, user_id, kind, doc_version)
      values (v_org, p_owner, v_c->>'kind', left(coalesce(v_c->>'doc_version','0'),40));
  end loop;

  if p_pairing_hash is not null then
    insert into public.pairing(org_id, site_id, code_hash, expires_at, created_by)
      values (v_org, v_site, p_pairing_hash, p_pairing_expires, p_owner);
  end if;

  insert into public.account_log(org_id, actor, action) values (v_org, p_owner, 'owner_signup');
  return jsonb_build_object('org_id', v_org, 'site_id', v_site);
end $$;


-- ───────────────────────── 4. app.invite_commit — 직원 가입의 표 쓰기(한 거래) ─────────────────────────
-- 초대 코드를 "한 문장으로" 소진(미사용·기한 내)하고, 성공할 때만 직원 소속 행을 넣는다.
create or replace function app.invite_commit(p_user uuid, p_code_hash text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_org uuid;
begin
  update public.invite set accepted_at = now()
    where code_hash = p_code_hash and accepted_at is null and expires_at > now()
    returning org_id into v_org;
  if v_org is null then
    return jsonb_build_object('ok', false, 'why', 'bad_code');
  end if;
  insert into public.org_member(org_id, user_id, role) values (v_org, p_user, 'staff');
  insert into public.account_log(org_id, actor, action) values (v_org, p_user, 'staff_joined');
  return jsonb_build_object('ok', true, 'org_id', v_org);
end $$;


-- ───────────────────────── 5. app.pair_commit — 숙소 컴퓨터 짝짓기의 표 쓰기(한 거래) ─────────────────────────
-- 설계 3.5: 짝짓기 코드 소진 → 옛 기기 계정 삭제 → 새 기기 소속 → 세대 올림·상태 resyncing.
-- 옛 기기 "인증 사용자" 삭제는 엣지 함수가 관리 API 로 한다(여기선 그 번호만 돌려준다).
create or replace function app.pair_commit(p_device_user uuid, p_code_hash text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_org uuid; v_site uuid; v_epoch int; v_old uuid;
begin
  update public.pairing set used_at = now()
    where code_hash = p_code_hash and used_at is null and expires_at > now()
    returning org_id, site_id into v_org, v_site;
  if v_site is null then
    return jsonb_build_object('ok', false, 'why', 'bad_code');
  end if;

  -- 옛 기기 소속 행 지우고 그 인증 사용자 번호를 돌려준다(엣지가 계정을 지운다)
  delete from public.org_member where site_id = v_site and role = 'device'
    returning user_id into v_old;

  insert into public.org_member(org_id, user_id, role, site_id)
    values (v_org, p_device_user, 'device', v_site);

  -- device_state 가 없으면 만든다(순번 0 에서 시작)
  insert into public.device_state(site_id, org_id) values (v_site, v_org)
    on conflict (site_id) do update set through_seq = 0;

  update public.site set epoch = epoch + 1, state = 'resyncing', updated_at = now()
    where id = v_site returning epoch into v_epoch;

  insert into public.account_log(org_id, actor, action) values (v_org, p_device_user, 'device_paired');
  return jsonb_build_object('ok', true, 'org_id', v_org, 'site_id', v_site,
    'epoch', v_epoch, 'old_device_user', v_old);
end $$;


-- ───────────────────────── 6. app.terminate_prepare — 해지 전 "지울 것 미리 보기" ─────────────────────────
-- 아무것도 지우지 않는다. 지울 행 수 + 이 조직에만 속한 계정 번호(고아)만 돌려준다.
-- 엣지 함수가 내보내기 안내 화면을 그릴 때 쓴다(설계 4.3 「내보내기 안내」 단계).
create or replace function app.terminate_prepare(p_org uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
begin
  return jsonb_build_object(
    'org_id', p_org,
    'counts', jsonb_build_object(
      'site',    (select count(*) from public.site    where org_id = p_org),
      'unit',    (select count(*) from public.unit    where org_id = p_org),
      'booking', (select count(*) from public.booking where org_id = p_org and deleted_at is null),
      'member',  (select count(*) from public.org_member where org_id = p_org),
      'ical',    (select count(*) from public.ical_export where org_id = p_org)
    ),
    -- 이 조직 "말고는" 어디에도 안 속한 계정(해지하면 함께 지울 대상)
    'orphan_users', (
      select coalesce(jsonb_agg(user_id), '[]'::jsonb) from (
        select m.user_id from public.org_member m
        where m.org_id = p_org
          and not exists (select 1 from public.org_member o
                          where o.user_id = m.user_id and o.org_id <> p_org)
      ) q)
  );
end $$;


-- ───────────────────────── 7. app.terminate_commit — 조직 연쇄 삭제(한 거래) ─────────────────────────
-- 고아 계정 번호를 "먼저 모아" 돌려준 뒤 조직을 지운다(연쇄). 지운 뒤엔 번호를 못 구하기 때문.
-- 인증 사용자 삭제는 엣지 함수가 관리 API 로 한다.
create or replace function app.terminate_commit(p_org uuid, p_actor uuid)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare v_counts jsonb; v_orphans jsonb;
begin
  select (app.terminate_prepare(p_org))->'counts'       into v_counts;
  select (app.terminate_prepare(p_org))->'orphan_users' into v_orphans;

  -- 조직을 지우면 site·org_member·unit·booking·cleaning·conflict·device_state·ical_export·
  -- invite·pairing·consent_log·account_log·quarantine 이 외래 키 on delete cascade 로 함께 지워진다.
  delete from public.org where id = p_org;

  return jsonb_build_object('ok', true, 'deleted', v_counts, 'orphan_users', v_orphans);
end $$;


-- ───────────────────────── 8. 실행권한 — service_role 에만(감사 ③) ─────────────────────────
-- 전제 바로잡기: service_role 은 custom 스키마 "사용권"이 자동으로 없다. app 스키마 안의 함수를
-- 엣지 함수(서비스 역할)가 부르려면 usage 가 필요하다. 0002 의 app.ical_lookup 에도 똑같이 필요하다.
-- (격리 자체 시험은 postgres 로 app.ical_lookup 을 부르므로 이 구멍을 드러내지 않았다. 라이브 전 확인 항목.)
grant usage on schema app to service_role;

revoke all on function
  app.edge_throttle_hit(text, int, int),
  app.signup_commit(uuid, text, text, text, text, timestamptz, jsonb),
  app.invite_commit(uuid, text),
  app.pair_commit(uuid, text),
  app.terminate_prepare(uuid),
  app.terminate_commit(uuid, uuid)
  from public, anon, authenticated;

grant execute on function
  app.edge_throttle_hit(text, int, int),
  app.signup_commit(uuid, text, text, text, text, timestamptz, jsonb),
  app.invite_commit(uuid, text),
  app.pair_commit(uuid, text),
  app.terminate_prepare(uuid),
  app.terminate_commit(uuid, uuid)
  to service_role;
