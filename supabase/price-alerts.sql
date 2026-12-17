-- Butyfy price alerts: run once in Supabase > SQL Editor (docs/price-alerts.md).
-- Accounts are Supabase Auth users (email + password, hashed by Supabase). This table holds one row per alert.
create table if not exists public.price_alerts (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  product_id text not null check (char_length(product_id) between 1 and 200),
  region text not null check (region in ('US', 'CA', 'UK', 'DE', 'FR', 'ES', 'IT', 'NL', 'IE', 'EU')),
  lang text not null default 'en' check (lang in ('en', 'fr', 'es', 'de')),
  price_at numeric check (price_at is null or price_at >= 0),  -- lowest price the visitor saw when setting the alert
  last_price numeric,                                          -- price of the last email (the next email needs a lower price)
  last_sent date,
  created_at timestamptz not null default now(),
  unique (user_id, product_id, region)
);

alter table public.price_alerts enable row level security;

-- Each visitor sees and changes only their own alerts. The daily email job uses the service key (bypasses RLS).
drop policy if exists "own alerts: read" on public.price_alerts;
drop policy if exists "own alerts: add" on public.price_alerts;
drop policy if exists "own alerts: change" on public.price_alerts;
drop policy if exists "own alerts: delete" on public.price_alerts;
create policy "own alerts: read" on public.price_alerts for select to authenticated using (auth.uid() = user_id);
create policy "own alerts: add" on public.price_alerts for insert to authenticated with check (auth.uid() = user_id);
create policy "own alerts: change" on public.price_alerts for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own alerts: delete" on public.price_alerts for delete to authenticated using (auth.uid() = user_id);

-- At most 200 alerts per account (stops abuse of the free tier).
create or replace function public.price_alerts_limit() returns trigger language plpgsql as $$
begin
  if (select count(*) from public.price_alerts where user_id = new.user_id) >= 200 then
    raise exception 'Too many price alerts';
  end if;
  return new;
end $$;
drop trigger if exists price_alerts_limit on public.price_alerts;
create trigger price_alerts_limit before insert on public.price_alerts for each row execute function public.price_alerts_limit();

-- Needed when the project was made with "Grant API access to new tables automatically" off.
grant select, insert, update, delete on public.price_alerts to authenticated;
grant all on public.price_alerts to service_role;
