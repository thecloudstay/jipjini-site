-- 기본형·확장형 표시를 서버 자료에도 싣기 위한 준비 (2026-12-28). 아직 서버에 넣지 않았다.
--   지금 서버 표(plans_priv.typ)에는 표시 칸이 없어 연동창구와 끼워 넣기 화면은 표시를 내보내지 못한다.
--   있는 함수는 하나도 바꾸지 않고 칸과 넣기 함수만 더한다. 여러 번 돌려도 안전하다.
-- 여는 차례
--   1) 이 파일을 돌린다
--   2) tools/plans_sync.mjs 의 shape() 가 「형: t.형?.구분, 튼몫: t.형?.튼몫」 을 함께 보내게 하고, 서버 함수 jj-plan-sync 의 「넣기」 뒤에 jj_plan_put_form 을 부른다. FORM 값을 올려 모두 다시 보낸다
--   3) 서버에 지금 들어 있는 jj_cust_read 의 주택형 줄 두 곳에 '형', t.form, '튼몫', t.opened 를 더하고(저장소의 plans.sql 이 서버보다 옛 판일 수 있으니 서버 것을 받아 고친다), jj-embed/core.js 의 typ() 에 같은 두 칸을 더한다
--   4) 구분 전인 주택형은 「구분 전」 그대로 내보낸다. 둘째 그림의 방 이름·넓이는 싣지 않는다
alter table plans_priv.typ add column if not exists form text not null default '구분 전' check (form in ('기본형', '확장형', '구분 전'));
alter table plans_priv.typ add column if not exists opened float8;   -- 튼몫: 발코니에서 방으로 바뀐 넓이 ÷ 첫째 그림의 바닥 전체
create or replace function public.jj_plan_put_form(p_list jsonb) returns int language plpgsql security definer set search_path = '' as $$
declare n int; begin
  update plans_priv.typ y set form = coalesce(e.t->>'형', '구분 전'), opened = (e.t->>'튼몫')::float8
    from jsonb_array_elements(p_list) x, jsonb_array_elements(x->'t') with ordinality e(t, i)
    where y.code = x->>'c' and y.ord = (e.i - 1)::int and y.name = e.t->>'이름';
  get diagnostics n = row_count; return n; end $$;
revoke all on function public.jj_plan_put_form(jsonb) from public, anon, authenticated;
grant execute on function public.jj_plan_put_form(jsonb) to service_role;
