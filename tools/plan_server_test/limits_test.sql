-- 시험용 한도(진짜 값은 저장소에 적지 않는다)
insert into plans_priv.conf(k, v) values ('min_calls',1000),('day_calls',100000),('rooms_min',1000),('rooms_day',10000),('rooms_all',1000000),('view_min',1000),('view_day',10000),('view_all',1000000),('cad_min',5),('cad_day',10),('cad_all',1000),('emb_min',30),('emb_person_day',8),('cust_all',100000),('repeat_sec',1800) on conflict (k) do update set v = excluded.v;
