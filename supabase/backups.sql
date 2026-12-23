-- Cópias de segurança automáticas (aplicado a 23/12/2026).
-- Guarda contas, portfólios, alertas e notificações em backup.snapshots (schema fechado à API).
create schema if not exists backup;
revoke all on schema backup from public, anon, authenticated;

create table if not exists backup.snapshots(
  id bigserial primary key,
  taken_at timestamptz not null default now(),
  kind text not null check (kind in ('diario','semanal','manual')),
  n_users int, n_portfolios int, n_alerts int,
  data jsonb not null
);
revoke all on backup.snapshots from public, anon, authenticated;

create or replace function backup.take_snapshot(p_kind text default 'diario')
returns bigint language plpgsql security definer set search_path = '' as $$
declare v_id bigint; v jsonb;
begin
  v := jsonb_build_object(
    'users', coalesce((select jsonb_agg(jsonb_build_object('id',u.id,'email',u.email,'meta',u.raw_user_meta_data,'created_at',u.created_at)) from auth.users u),'[]'),
    'portfolios', coalesce((select jsonb_agg(to_jsonb(p)) from public.portfolios p),'[]'),
    'price_alerts', coalesce((select jsonb_agg(to_jsonb(a)) from public.price_alerts a),'[]'),
    'push_subs', coalesce((select jsonb_agg(to_jsonb(s)) from public.push_subs s),'[]'));
  insert into backup.snapshots(kind,n_users,n_portfolios,n_alerts,data)
  values (p_kind, jsonb_array_length(v->'users'), jsonb_array_length(v->'portfolios'), jsonb_array_length(v->'price_alerts'), v)
  returning id into v_id;
  delete from backup.snapshots where kind='diario' and id not in (select id from backup.snapshots where kind='diario' order by taken_at desc limit 14);
  delete from backup.snapshots where kind='semanal' and id not in (select id from backup.snapshots where kind='semanal' order by taken_at desc limit 12);
  return v_id;
end $$;

create or replace function backup.restore_portfolio(p_snapshot bigint, p_user uuid)
returns boolean language plpgsql security definer set search_path = '' as $$
declare r jsonb;
begin
  select e into r from backup.snapshots s, jsonb_array_elements(s.data->'portfolios') e
   where s.id=p_snapshot and (e->>'user_id')::uuid=p_user;
  if r is null then return false; end if;
  perform backup.take_snapshot('manual');
  insert into public.portfolios(user_id,data,updated_at) values (p_user, r->'data', now())
  on conflict (user_id) do update set data=excluded.data, updated_at=now();
  return true;
end $$;

revoke all on function backup.take_snapshot(text) from public, anon, authenticated;
revoke all on function backup.restore_portfolio(bigint,uuid) from public, anon, authenticated;

select cron.schedule('daily-alpha-backup-diario','30 3 * * 1-6',$$select backup.take_snapshot('diario')$$);
select cron.schedule('daily-alpha-backup-semanal','30 3 * * 0',$$select backup.take_snapshot('semanal')$$);
