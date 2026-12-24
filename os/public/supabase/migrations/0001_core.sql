-- =====================================================================
-- 무인 숙박 「공개용 1판」 얇은 클라우드 — 1단계: 핵심 스키마 + 행 수준 보안 + 권한
-- 설계 근거: docs/unmanned-os/03-설계-C-공개1판-v2.md (2, 3장)
--
-- 이 파일은 비민감 요약의 읽기 사본 + 계정·숙소·초대·짝짓기·해지의 원본만 담는다.
-- 손님 이름·전화·메모·금액 열은 어느 표에도 "두지 않는다"(설계 2.4, 금지 ⓓ·13번 시험).
--
-- ── 배포 전제(대표가 새 슈퍼베이스 계정을 주면 할 일은 README 참고) ──
--  · 이 사업(프로젝트)은 운휴원·집지니와 "다른 계정/조직"이어야 한다(설계 9.4).
--  · 인증 서명키는 "비대칭"(ECC/RSA)만 쓴다. 공유 비밀(HS256) JWT 비밀은 쓰지 않는다(설계 ⑤).
--    숙소 컴퓨터·폰 화면에는 "공개키"만 내려간다. 비밀키는 슈퍼베이스가 쥐고 함수 환경변수에만.
--  · 공개 가입(auth 의 이메일 가입)은 끈다. 계정은 엣지 함수(signup·invite-accept·pair-device)만 만든다.
--  · 이 스키마는 auth 스키마(auth.users, auth.uid(), auth.jwt())가 이미 있다고 전제한다(슈퍼베이스 기본).
--    로컬 시험에서는 test/isolation_test.sql 가 그 자리표(shim)를 먼저 만든 뒤 이 파일을 적용한다.
-- =====================================================================

-- ───────────────────────── 0. 스키마 ─────────────────────────

-- app: API 에 노출하지 않는 도우미 스키마. 정책이 호출자 자신만 보게 하는 함수가 여기 산다.
create schema if not exists app;

-- sync: API 에 노출하되 실행 권한은 로그인 계정에만. 기기 쓰기가 지나는 유일한 문.
create schema if not exists sync;


-- ───────────────────────── 1. 표 ─────────────────────────
-- 공통 규칙(설계 2.1): 기본 키는 UUID(기기가 로컬에서 만든다). 순서는 (epoch, seq) 쌍으로만 정한다.
-- 자유 글 열(note/memo/jsonb) 없음. 필수 설정값은 정식 열.

-- 1.1 조직
create table public.org (
  id          uuid primary key default gen_random_uuid(),
  name        text not null check (char_length(name) <= 120),
  created_by  uuid not null references auth.users(id),
  created_at  timestamptz not null default now(),
  deleted_at  timestamptz
);

-- 1.2 숙소 — epoch(세대, 클라우드만 올림)와 member_version(계정 목록 판 번호)의 원본
create table public.site (
  id             uuid primary key default gen_random_uuid(),
  org_id         uuid not null references public.org(id) on delete cascade,
  name           text not null check (char_length(name) <= 120),
  timezone       text not null default 'Asia/Seoul',
  state          text not null default 'setup'
                   check (state in ('setup','active','resyncing','uncertain','suspended')),
  epoch          int  not null default 0,          -- 클라우드만 올린다(begin_resync·pair·suspend)
  member_version int  not null default 0,          -- 계정 목록이 바뀌면 올린다
  updated_at     timestamptz not null default now(),
  deleted_at     timestamptz,
  unique (org_id, id)                               -- 복합 외래 키의 부모
);
create index site_org_idx on public.site(org_id);

-- 1.3 소속 — 사람(owner/staff)과 기기(device) 역할. 기기는 반드시 숙소 1곳에 묶인다.
create table public.org_member (
  org_id     uuid not null references public.org(id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  role       text not null check (role in ('owner','staff','device')),
  site_id    uuid,                                  -- device 는 필수, 사람은 비움
  created_at timestamptz not null default now(),
  primary key (org_id, user_id),
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade,
  check ((role = 'device') = (site_id is not null))  -- 기기만, 그리고 반드시 숙소 1곳
);
create index org_member_user_idx on public.org_member(user_id);
-- 숙소당 기기 1개, 기기 계정 1개는 조직 1곳에만
create unique index one_device_per_site on public.org_member(site_id) where role = 'device';
create unique index device_single_org   on public.org_member(user_id) where role = 'device';

-- 1.4 객실
create table public.unit (
  id         uuid primary key,
  org_id     uuid not null,
  site_id    uuid not null,
  name       text not null check (char_length(name) <= 60),
  sort_order int  not null default 0,
  active     boolean not null default true,
  epoch      int    not null,
  seq        bigint not null,
  updated_at timestamptz not null,
  deleted_at timestamptz,
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade,
  unique (site_id, id),                              -- booking 의 복합 외래 키 부모
  unique (org_id, id)
);
create index unit_site_idx on public.unit(site_id);

-- 1.5 예약 요약 — "손님 열이 아예 없다". 날짜·방·상태·막힌 밤만.
create table public.booking (
  id            uuid primary key,
  org_id        uuid not null,
  site_id       uuid not null,
  unit_id       uuid,                                -- 화면 표시용. 비면 「미지정」
  block_unit_id uuid not null,                       -- 실제로 막는 방(지정 방 또는 임시 자리)
  stay_type     text not null check (stay_type in ('night','dayuse')),
  checkin_at    timestamptz not null,
  checkout_at   timestamptz not null,
  block_from    date not null,
  block_to      date not null,                       -- 끝 날짜는 포함하지 않음
  status        text not null check (status in
                  ('held','confirmed','checked_in','checked_out','cancelled','no_show')),
  source        text not null check (source in ('manual','airbnb_block')),
  has_conflict  boolean not null default false,
  epoch         int    not null,
  seq           bigint not null,
  updated_at    timestamptz not null,
  deleted_at    timestamptz,
  check (checkout_at > checkin_at),                  -- 날짜가 아니라 시각 기준(설계 2.6)
  check (block_to >= block_from),
  foreign key (org_id, site_id)        references public.site(org_id, id) on delete cascade,
  foreign key (site_id, block_unit_id) references public.unit(site_id, id),
  foreign key (site_id, unit_id)       references public.unit(site_id, id)
);
create index booking_block_idx on public.booking(block_unit_id, block_from, block_to)
  where deleted_at is null and status in ('held','confirmed','checked_in');
create index booking_site_idx on public.booking(site_id);

-- 1.6 청소 상태 — 객실당 1행
create table public.cleaning (
  unit_id    uuid primary key,
  org_id     uuid not null,
  site_id    uuid not null,
  state      text not null check (state in ('dirty','cleaning','clean','inspect','blocked')),
  epoch      int    not null,
  seq        bigint not null,
  updated_at timestamptz not null,
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade,
  foreign key (site_id, unit_id) references public.unit(site_id, id) on delete cascade
);

-- 1.7 충돌 — 외부 차단과 살아 있는 예약이 겹친 밤. 비민감(방·밤·종류만). 폰에도 보인다.
create table public.conflict (
  id         uuid primary key,
  org_id     uuid not null,
  site_id    uuid not null,
  unit_id    uuid not null,
  block_from date not null,
  block_to   date not null,
  kind       text not null check (kind in ('import_vs_manual','manual_vs_manual')),
  epoch      int    not null,
  seq        bigint not null,
  updated_at timestamptz not null,
  deleted_at timestamptz,
  check (block_to >= block_from),
  foreign key (org_id, site_id)  references public.site(org_id, id) on delete cascade,
  foreign key (site_id, unit_id) references public.unit(site_id, id) on delete cascade
);
create index conflict_site_idx on public.conflict(site_id);

-- 1.8 기기 상태 — 숙소당 1행. 폰 상태 줄과 내보내기 판정의 근거(설계 2.5 조건 4, 5.6).
--     through_seq(받은 최대 순번)와 행 수 계수(booking_count·unit_count)를 서버가 쥔다(감사 ①·②).
create table public.device_state (
  site_id            uuid primary key,
  org_id             uuid not null,
  last_contact_at    timestamptz,                    -- 숙소 컴퓨터가 마지막으로 닿은 시각
  last_push_ok_at    timestamptz,                    -- 마지막 올리기 성공 시각
  pending_count      int not null default 0,         -- 기기가 알려 준 밀린 건수
  oldest_pending_sec int not null default 0,         -- 가장 오래 밀린 행의 나이(초)
  rejected_count     int not null default 0,         -- 기기가 알려 준 격리 행 수
  rejected_booking   int not null default 0,         -- 그중 예약 행 수(내보내기 판정에 쓴다)
  through_seq        bigint not null default 0,       -- ★ 서버가 쥐는 "받은 최대 순번"(감사 ①)
  booking_count      int not null default 0,         -- ★ 행 수 상한용 계수(감사 ②) — 행마다 세지 않는다
  unit_count         int not null default 0,         -- ★ 같음
  verify_ok_at       timestamptz,                    -- 마지막 막힌 밤 대조 일치 시각
  app_version        text check (char_length(app_version) <= 20),
  disk_free_mb       int,
  feed_fail_count    int,
  backup_ok_at       timestamptz,
  win_start          timestamptz,                    -- 분당 호출 수 제한 창
  win_calls          int not null default 0,
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade
);

-- 1.9 달력 내보내기 — 주소 속 토큰은 "해시만" 저장(설계 ⑤, 금지 ⓒ)
create table public.ical_export (
  id         uuid primary key default gen_random_uuid(),
  org_id     uuid not null,
  site_id    uuid not null,
  unit_id    uuid not null,
  token_hash text not null unique,                   -- sha256(토큰 256비트) 의 16진 문자열
  created_at timestamptz not null default now(),
  revoked_at timestamptz,
  win_start  timestamptz,                            -- 토큰당 시간당 횟수 제한 창
  win_hits   int not null default 0,
  foreign key (org_id, site_id)  references public.site(org_id, id) on delete cascade,
  foreign key (site_id, unit_id) references public.unit(site_id, id) on delete cascade
);
create index ical_export_site_idx on public.ical_export(site_id);

-- 1.10 직원 초대 — 메일 주소를 받지 않는다. 코드 해시만(설계 3.2).
create table public.invite (
  id         uuid primary key default gen_random_uuid(),
  org_id     uuid not null references public.org(id) on delete cascade,
  code_hash  text not null unique,
  expires_at timestamptz not null,
  accepted_at timestamptz,
  created_by uuid not null
);

-- 1.11 숙소 컴퓨터 짝짓기(1회용)
create table public.pairing (
  id         uuid primary key default gen_random_uuid(),
  org_id     uuid not null,
  site_id    uuid not null,
  code_hash  text not null unique,
  expires_at timestamptz not null,
  used_at    timestamptz,
  created_by uuid not null,
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade
);

-- 1.12 시범 가입 코드 — 정책 없음. 함수(signup)만 읽는다.
create table public.pilot_code (
  code_hash  text primary key,
  expires_at timestamptz not null,
  used_at    timestamptz
);

-- 1.13 가입 때 자기 확인·동의 기록
create table public.consent_log (
  id         bigint generated always as identity primary key,
  org_id     uuid not null references public.org(id) on delete cascade,
  user_id    uuid not null,
  kind       text not null check (kind in
               ('terms','privacy','biz_registered','age_check_means','install_agent')),
  doc_version text not null,
  at         timestamptz not null default now()
);

-- 1.14 계정 기록 — 계정·권한 변경만(손님 자료 아님)
create table public.account_log (
  id         bigint generated always as identity primary key,
  org_id     uuid not null references public.org(id) on delete cascade,
  actor      uuid,
  action     text not null check (char_length(action) <= 60),
  at         timestamptz not null default now()
);
create index account_log_org_idx on public.account_log(org_id, at);

-- 1.15 격리(거절행) — 서버가 거절한 행의 기록. sync.push 가 넣는다(감사 ①).
--      대기열을 막지 않도록 거절 행은 여기로 옮기고 다음 행을 진행한다.
create table public.quarantine (
  id         bigint generated always as identity primary key,
  org_id     uuid not null,
  site_id    uuid not null,
  table_name text not null,
  row_id     text not null,
  seq        bigint not null,
  reason     text not null,                          -- unknown_field|bad_value|unit_not_in_site|foreign_id|row_cap|too_long
  at         timestamptz not null default now(),
  foreign key (org_id, site_id) references public.site(org_id, id) on delete cascade
);
create index quarantine_site_idx on public.quarantine(site_id, at);


-- ───────────────────────── 2. 도우미 함수(정책이 쓴다) ─────────────────────────
-- security definer 라 org_member 를 정책 우회해 읽는다. 호출자 자신의 조직만 돌려준다.
-- 기기(device) 역할은 여기에 잡히지 않는다 → 기기 토큰으로는 어떤 표도 못 본다.

create or replace function app.my_orgs() returns setof uuid
language sql stable security definer set search_path = '' as $$
  select m.org_id from public.org_member m
  where m.user_id = (select auth.uid()) and m.role in ('owner','staff')
$$;

create or replace function app.my_owner_orgs() returns setof uuid
language sql stable security definer set search_path = '' as $$
  select m.org_id from public.org_member m
  where m.user_id = (select auth.uid()) and m.role = 'owner'
$$;


-- ───────────────────────── 3. 행 수준 보안 켜기 ─────────────────────────
-- 모든 표에 enable + force. force 를 거는 이유: 표 소유 역할까지 정책을 받게 해, 실수로 소유자 권한으로
-- 도는 코드가 격리를 뚫지 못하게 한다. 쓰기는 security definer 함수(소유자=정책 우회 역할)만 통과한다.

do $$
declare t text;
begin
  foreach t in array array[
    'org','site','org_member','unit','booking','cleaning','conflict','device_state',
    'ical_export','invite','pairing','pilot_code','consent_log','account_log','quarantine'
  ] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('alter table public.%I force  row level security', t);
  end loop;
end $$;


-- ───────────────────────── 4. 정책 ─────────────────────────
-- 공통 제한 정책: 사람 계정은 앱 인증기를 통과한 토큰(aal2)이어야 한다(설계 3.2, 10번 시험).
-- 읽기 정책: 자기 조직 것만. 조직 번호 일치가 모든 정책의 조건이다(금지 ⓓ).
-- 쓰기 정책: site·unit·booking·cleaning·conflict·device_state 에는 "직접 쓰기 정책이 없다"(감사 ②).
--            그 표들은 sync 함수(security definer)로만 바뀐다.

-- 4.1 읽기 전용 요약 표(사람은 자기 조직 것만 읽는다, 쓰기 정책 없음)
do $$
declare t text;
begin
  foreach t in array array['site','unit','booking','cleaning','conflict','device_state'] loop
    execute format($f$
      create policy %1$s_aal2 on public.%1$s as restrictive for all to authenticated
        using ((select auth.jwt() ->> 'aal') = 'aal2');
    $f$, t);
    execute format($f$
      create policy %1$s_read on public.%1$s for select to authenticated
        using (org_id in (select app.my_orgs()));
    $f$, t);
  end loop;
end $$;

-- 4.2 조직
create policy org_aal2 on public.org as restrictive for all to authenticated
  using ((select auth.jwt() ->> 'aal') = 'aal2');
create policy org_read on public.org for select to authenticated
  using (id in (select app.my_orgs()));
-- 만들기는 signup, 지우기는 org-terminate 엣지 함수(서비스 역할)가 한다. 직접 쓰기 정책 없음.

-- 4.3 소속 — 같은 조직 소속원이 읽는다. 쓰기는 주인이 자기 조직의 직원 행을 "지우기"만.
create policy member_aal2 on public.org_member as restrictive for all to authenticated
  using ((select auth.jwt() ->> 'aal') = 'aal2');
create policy member_read on public.org_member for select to authenticated
  using (org_id in (select app.my_orgs()));
create policy member_del_staff on public.org_member for delete to authenticated
  using (org_id in (select app.my_owner_orgs()) and role = 'staff');
-- 기기 행은 직접 못 지운다. sync.suspend_device(감사 ④)로만.

-- 4.4 주인이 읽고 쓰는 표: ical_export, invite, pairing
--     넣는 행의 조직·숙소·객실은 복합 외래 키가 묶는다(11번 시험: 남의 객실 번호면 외래 키 거절).
do $$
declare t text;
begin
  foreach t in array array['ical_export','invite','pairing'] loop
    execute format($f$
      create policy %1$s_aal2 on public.%1$s as restrictive for all to authenticated
        using ((select auth.jwt() ->> 'aal') = 'aal2');
    $f$, t);
    execute format($f$
      create policy %1$s_read on public.%1$s for select to authenticated
        using (org_id in (select app.my_owner_orgs()));
    $f$, t);
    execute format($f$
      create policy %1$s_ins on public.%1$s for insert to authenticated
        with check (org_id in (select app.my_owner_orgs()));
    $f$, t);
    execute format($f$
      create policy %1$s_upd on public.%1$s for update to authenticated
        using (org_id in (select app.my_owner_orgs()))
        with check (org_id in (select app.my_owner_orgs()));
    $f$, t);
    execute format($f$
      create policy %1$s_del on public.%1$s for delete to authenticated
        using (org_id in (select app.my_owner_orgs()));
    $f$, t);
  end loop;
end $$;

-- 4.5 기록 표: 주인이 자기 조직 것만 읽는다. 쓰기 정책 없음(함수가 넣는다).
do $$
declare t text;
begin
  foreach t in array array['consent_log','account_log','quarantine'] loop
    execute format($f$
      create policy %1$s_aal2 on public.%1$s as restrictive for all to authenticated
        using ((select auth.jwt() ->> 'aal') = 'aal2');
    $f$, t);
    execute format($f$
      create policy %1$s_read on public.%1$s for select to authenticated
        using (org_id in (select app.my_owner_orgs()));
    $f$, t);
  end loop;
end $$;

-- 4.6 pilot_code: 정책을 "하나도" 두지 않는다 → 함수(security definer)만 읽는다. 사람·기기 모두 0행.


-- ───────────────────────── 5. 권한 — 익명 0, 사람 명시 부여(감사 ③) ─────────────────────────
-- 핵심: alter default privileges 의 "전역형"(IN SCHEMA 없이)을 써야 전역 기본 실행권한(PUBLIC)을 지운다.
--       스키마 한정 회수만으로는 PUBLIC 의 전역 기본권한이 남는다.

-- 5.1 익명(anon): 실행·표접근 0
revoke all on schema public from anon;
revoke all on all tables    in schema public from anon;
revoke all on all functions in schema public from anon;
revoke all on all routines  in schema public from anon;
alter default privileges in schema public revoke all     on tables    from anon;
alter default privileges in schema public revoke execute on functions from anon;

-- 5.2 PUBLIC(모든 역할 공통) 전역 기본 실행권한 회수 — ★ 전역형(IN SCHEMA 없음)
--     이렇게 해야 앞으로 만드는 함수가 자동으로 PUBLIC 실행 가능해지지 않는다(감사 ③).
alter default privileges revoke execute on functions from public;
alter default privileges revoke execute on routines  from public;
-- 이미 만든 함수들의 PUBLIC 실행권한도 회수
revoke all on all functions in schema app  from public;
revoke all on all functions in schema sync from public;
revoke execute on function app.my_orgs()       from public;
revoke execute on function app.my_owner_orgs() from public;

-- 5.3 스키마 사용권 — PUBLIC 에서 거두고 authenticated 에만 준다
revoke usage on schema public from public;
grant usage on schema public to authenticated;
grant usage on schema sync   to authenticated;
-- app 스키마는 authenticated 에게 "사용권만" 준다(정책 안에서 함수가 불린다). 직접 호출용 함수는 아래에서 개별 부여.
grant usage on schema app to authenticated;

-- 5.4 사람(authenticated) 표 읽기 권한 "명시 부여"
--     ★ 이게 없으면 정책이 통과해도 표 단위 권한이 없어 사람 조회가 전부 막힌다(감사 ③).
grant select on
  public.org, public.site, public.org_member, public.unit, public.booking,
  public.cleaning, public.conflict, public.device_state
  to authenticated;
-- 주인이 쓰는 표: 읽기·쓰기(정책이 자기 조직 주인으로 좁힌다)
grant select, insert, update, delete on
  public.ical_export, public.invite, public.pairing to authenticated;
-- 기록 표: 읽기만
grant select on public.consent_log, public.account_log, public.quarantine to authenticated;
-- 소속 표: 읽기 + 지우기(직원 행)
grant delete on public.org_member to authenticated;

-- 5.5 정책이 호출하는 도우미 함수: authenticated 에만 실행권
grant execute on function app.my_orgs()       to authenticated;
grant execute on function app.my_owner_orgs() to authenticated;

-- 5.6 식별 열(generated identity)·시퀀스는 authenticated 가 직접 쓸 일이 없다.
--     consent_log·account_log·quarantine 은 함수(definer)만 넣으므로 시퀀스 권한을 주지 않는다.
