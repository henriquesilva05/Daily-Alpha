-- Daily Alpha: tabelas e regras de segurança
-- Cola tudo isto no Supabase em SQL Editor > New query e carrega em Run.

-- 1. Portfólio de cada pessoa (transações, favoritos, alertas)
create table if not exists public.portfolios (
  user_id uuid primary key references auth.users(id) on delete cascade,
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.portfolios enable row level security;

drop policy if exists "Ver o próprio portfólio" on public.portfolios;
drop policy if exists "Criar o próprio portfólio" on public.portfolios;
drop policy if exists "Alterar o próprio portfólio" on public.portfolios;
drop policy if exists "Apagar o próprio portfólio" on public.portfolios;
create policy "Ver o próprio portfólio" on public.portfolios for select to authenticated using ((select auth.uid()) = user_id);
create policy "Criar o próprio portfólio" on public.portfolios for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "Alterar o próprio portfólio" on public.portfolios for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "Apagar o próprio portfólio" on public.portfolios for delete to authenticated using ((select auth.uid()) = user_id);
grant select, insert, update, delete on public.portfolios to authenticated;

-- 2. Contador diário de explicações com IA (só o servidor mexe aqui)
create table if not exists public.ai_usage (
  user_id uuid references auth.users(id) on delete cascade,
  day date not null default current_date,
  n int not null default 0,
  primary key (user_id, day)
);
alter table public.ai_usage enable row level security;

create or replace function public.bump_ai_usage(uid uuid, lim int)
returns boolean language plpgsql security definer set search_path = public as $$
declare c int;
begin
  insert into public.ai_usage(user_id, day, n) values (uid, current_date, 1)
  on conflict (user_id, day) do update set n = public.ai_usage.n + 1
  returning n into c;
  return c <= lim;
end $$;
revoke all on function public.bump_ai_usage(uuid, int) from public, anon, authenticated;
grant execute on function public.bump_ai_usage(uuid, int) to service_role;
grant select, insert, update, delete on public.ai_usage to service_role;

-- 3. Fotos de perfil (bucket "avatars"): cada pessoa só mexe na sua pasta (avatars/<id>/...)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('avatars', 'avatars', true, 1048576, array['image/jpeg','image/png','image/webp'])
on conflict (id) do update set public = excluded.public, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "Ver a própria foto" on storage.objects;
drop policy if exists "Enviar a própria foto" on storage.objects;
drop policy if exists "Trocar a própria foto" on storage.objects;
drop policy if exists "Apagar a própria foto" on storage.objects;
create policy "Ver a própria foto" on storage.objects for select to authenticated
  using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "Enviar a própria foto" on storage.objects for insert to authenticated
  with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "Trocar a própria foto" on storage.objects for update to authenticated
  using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy "Apagar a própria foto" on storage.objects for delete to authenticated
  using (bucket_id = 'avatars' and (storage.foldername(name))[1] = (select auth.uid())::text);

-- ============ Alertas de preço (dezembro de 2026) ============
-- Alertas de preço: cada pessoa só vê e mexe nos seus.
create table if not exists public.price_alerts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  symbol text not null check (char_length(symbol) between 1 and 20),
  name text check (char_length(name) <= 120),
  exchange text check (char_length(exchange) <= 60),
  currency text check (char_length(currency) <= 10),
  kind text not null check (kind in ('above','below','move')),
  target numeric not null check (target > 0),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  last_checked timestamptz,
  triggered_at timestamptz,
  triggered_price numeric,
  seen boolean not null default true
);
create index if not exists price_alerts_active_idx on public.price_alerts (active, last_checked);
create index if not exists price_alerts_user_idx on public.price_alerts (user_id);
alter table public.price_alerts enable row level security;
drop policy if exists "alertas: ver os meus" on public.price_alerts;
create policy "alertas: ver os meus" on public.price_alerts for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "alertas: criar os meus" on public.price_alerts;
create policy "alertas: criar os meus" on public.price_alerts for insert to authenticated
  with check (user_id = (select auth.uid()) and (select count(*) from public.price_alerts a where a.user_id = (select auth.uid()) and a.active) < 20);
drop policy if exists "alertas: mudar os meus" on public.price_alerts;
create policy "alertas: mudar os meus" on public.price_alerts for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists "alertas: apagar os meus" on public.price_alerts;
create policy "alertas: apagar os meus" on public.price_alerts for delete to authenticated using (user_id = (select auth.uid()));

-- Aparelhos onde a pessoa aceitou receber notificações.
create table if not exists public.push_subs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  endpoint text not null unique check (char_length(endpoint) <= 800),
  p256dh text not null check (char_length(p256dh) <= 200),
  auth text not null check (char_length(auth) <= 100),
  lang text default 'pt',
  created_at timestamptz not null default now()
);
create index if not exists push_subs_user_idx on public.push_subs (user_id);
alter table public.push_subs enable row level security;
drop policy if exists "push: ver os meus" on public.push_subs;
create policy "push: ver os meus" on public.push_subs for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "push: criar os meus" on public.push_subs;
create policy "push: criar os meus" on public.push_subs for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists "push: mudar os meus" on public.push_subs;
create policy "push: mudar os meus" on public.push_subs for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists "push: apagar os meus" on public.push_subs;
create policy "push: apagar os meus" on public.push_subs for delete to authenticated using (user_id = (select auth.uid()));

-- Controlo interno da verificação (só o servidor lá chega).
create table if not exists public.alert_runs (id int primary key, last_run timestamptz);
insert into public.alert_runs (id, last_run) values (1, null) on conflict (id) do nothing;
alter table public.alert_runs enable row level security;
drop index if exists push_subs_endpoint_key; alter table public.push_subs drop constraint if exists push_subs_endpoint_key;
create unique index if not exists push_subs_user_endpoint_idx on public.push_subs (user_id, endpoint);

-- ============================================================
-- Notificação diária "As notícias de hoje estão prontas" (sem conta)
-- Só a função /api/alerts (com a service role) lê e escreve nesta tabela.
-- ============================================================
create table if not exists public.news_subs (
  id bigint generated always as identity primary key,
  endpoint text not null unique,
  p256dh text not null,
  auth text not null,
  lang text not null default 'pt',
  created_at timestamptz not null default now()
);
alter table public.news_subs enable row level security;
grant select, insert, update, delete on public.news_subs to service_role;
alter table public.alert_runs add column if not exists news_last_day date;

-- Envio: de 10 em 10 minutos entre as 8h e as 11h59 UTC; a função só envia uma vez por dia,
-- depois das 9h25 de Lisboa e quando as notícias de hoje já estão guardadas.
grant select on public.site_content to service_role;
select cron.schedule('daily-alpha-noticias-push', '*/10 8-11 * * *',
  $$select net.http_get('https://www.dailyalpha.pt/api/alerts?action=news-send')$$);

-- ============================================================
-- Avisos do Supabase (dez. 2026)
-- pg_net no esquema extensions (as funções continuam em net.*)
-- e política explícita a negar acesso do site às tabelas só do servidor.
-- ============================================================
drop extension if exists pg_net;
create extension pg_net schema extensions;
create policy "so_servidor" on public.ai_usage for all to anon, authenticated using (false) with check (false);
create policy "so_servidor" on public.alert_runs for all to anon, authenticated using (false) with check (false);
create policy "so_servidor" on public.news_subs for all to anon, authenticated using (false) with check (false);

-- Limites de segurança (dez. 2026)
alter table public.portfolios add constraint portfolios_data_size check (pg_column_size(data) <= 1048576);
create or replace function public.limite_alertas() returns trigger language plpgsql security definer set search_path=public as $$
begin
  if (select count(*) from public.price_alerts where user_id=new.user_id) >= 200 then
    raise exception 'limite de alertas atingido' using errcode='P0001';
  end if;
  return new;
end $$;
create trigger limite_alertas before insert on public.price_alerts for each row execute function public.limite_alertas();
create or replace function public.limite_push() returns trigger language plpgsql security definer set search_path=public as $$
begin
  delete from public.push_subs where id in (select id from public.push_subs where user_id=new.user_id order by id desc offset 9);
  return new;
end $$;
create trigger limite_push before insert on public.push_subs for each row execute function public.limite_push();
revoke all on function public.limite_alertas() from public, anon, authenticated;
revoke all on function public.limite_push() from public, anon, authenticated;
alter table public.news_subs add column if not exists ip_hash text;
alter table public.news_subs add constraint news_subs_sizes check (char_length(endpoint)<=800 and char_length(p256dh)<=200 and char_length(auth)<=100 and lang in ('pt','en'));
create index if not exists news_subs_ip_recent on public.news_subs (ip_hash, created_at);
create or replace function public.limite_news_subs() returns trigger language plpgsql security definer set search_path=public as $$
begin
  if new.ip_hash is null then return new; end if;
  perform pg_advisory_xact_lock(hashtext('news_subs:'||new.ip_hash));
  if (select count(*) from public.news_subs where ip_hash=new.ip_hash and created_at > now()-interval '1 hour' and endpoint<>new.endpoint) >= 5 then
    raise exception 'limite de subscrições' using errcode='P0001';
  end if;
  return new;
end $$;
create trigger limite_news_subs before insert on public.news_subs for each row execute function public.limite_news_subs();
revoke all on function public.limite_news_subs() from public, anon, authenticated;

-- Cache dos históricos de preços (só o servidor usa): 1 pedido à Twelve Data por ativo a cada 12 h
create table if not exists public.market_cache (key text primary key, data jsonb not null, updated_at timestamptz not null default now());
alter table public.market_cache enable row level security;
create policy "so_servidor" on public.market_cache for all to anon, authenticated using (false) with check (false);
grant select, insert, update, delete on public.market_cache to service_role;

-- Publicação automática no Instagram (api/ig.js): estado de cada dia
create table if not exists public.ig_posts (
  day date primary key,
  containers jsonb not null default '{}'::jsonb,
  published jsonb not null default '{}'::jsonb,
  errors jsonb not null default '{}'::jsonb,
  done boolean not null default false,
  updated_at timestamptz not null default now()
);
alter table public.ig_posts enable row level security;
revoke all on public.ig_posts from anon, authenticated;
grant all on public.ig_posts to service_role;
-- select cron.schedule('daily-alpha-instagram', '*/5 8-11 * * *', $$select net.http_get('https://www.dailyalpha.pt/api/ig?action=run', timeout_milliseconds := 60000)$$);

-- Aviso na véspera da data ex-dividendo (api/alerts.js?action=div-check)
alter table public.alert_runs add column if not exists div_last_day text;
create table if not exists public.div_alerts_sent (
  user_id uuid not null references auth.users(id) on delete cascade,
  symbol text not null,
  ex_date date not null,
  sent_at timestamptz not null default now(),
  primary key (user_id, symbol, ex_date)
);
alter table public.div_alerts_sent enable row level security;
revoke all on public.div_alerts_sent from anon, authenticated;
grant all on public.div_alerts_sent to service_role;
-- select cron.schedule('daily-alpha-dividendos', '5 16,17 * * *', $$select net.http_get('https://www.dailyalpha.pt/api/alerts?action=div-check', timeout_milliseconds := 60000)$$);
