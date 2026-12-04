-- OFTLY on Supabase: schema, Row Level Security and private photo storage.
-- STATUS: written for Supabase Postgres but NEVER RUN against a real project (no project access here). Review it, then apply with the Supabase CLI
-- (`supabase db push`) or paste into the SQL editor of a NON-production project first. tests/test_supabase_policies.py lints it statically.
-- Rules: every table has RLS on; every policy is limited to `authenticated` and compares user_id with auth.uid(); nothing is open to `anon`;
-- the secret (service-role) key is never used by the app, only by a trusted server for admin work (account deletion).

create table if not exists public.profiles (
  id          uuid primary key references auth.users(id) on delete cascade,
  first_name  text not null check (length(btrim(first_name)) between 1 and 60 and first_name !~ '[[:cntrl:]]'),   -- mandatory first name
  age_band    text check (age_band in ('13_17', '18_plus')),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create table if not exists public.garments (
  id               bigint generated always as identity primary key,
  user_id          uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name             text not null check (length(btrim(name)) between 1 and 120),
  category         text not null,
  subcategory      text not null default '',
  primary_color    text not null default '',
  secondary_colors text[] not null default '{}',
  pattern          text not null default 'solid',
  brand            text not null default '',
  product_url      text not null default '',
  notes            text not null default '',
  formality        smallint check (formality between 1 and 5),
  occasions        text[] not null default '{}',
  seasons          text[] not null default '{}',
  status           text not null default 'available' check (status in ('available', 'laundry', 'retired')),
  image_path       text check (image_path is null or image_path like (user_id::text || '/%')),   -- a garment can only point at a file inside its owner's folder
  source_photo_id  uuid,
  extraction_confidence real check (extraction_confidence is null or extraction_confidence between 0 and 1),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index if not exists garments_user_idx on public.garments(user_id);
create index if not exists garments_user_category_idx on public.garments(user_id, category);

create table if not exists public.outfits (
  id          bigint generated always as identity primary key,
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name        text not null default '',
  occasion    text not null default '',
  reason      text not null default '',
  source      text not null default 'manual' check (source in ('manual', 'generated', 'photo')),   -- 'photo' = a complete outfit saved from one picture
  created_at  timestamptz not null default now()
);
create index if not exists outfits_user_idx on public.outfits(user_id);

-- Which garments make up an outfit. The parent outfit and each garment must belong to the same person (enforced twice: constraint + policy).
create table if not exists public.outfit_items (
  outfit_id   bigint not null references public.outfits(id) on delete cascade,
  garment_id  bigint not null references public.garments(id) on delete cascade,
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  position    smallint not null default 0,
  primary key (outfit_id, garment_id)
);
create index if not exists outfit_items_user_idx on public.outfit_items(user_id);
create index if not exists outfit_items_garment_idx on public.outfit_items(garment_id);

create table if not exists public.preferences (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  key     text not null check (length(key) between 1 and 60),
  value   jsonb not null,
  primary key (user_id, key)
);

create table if not exists public.feedback (
  id         bigint generated always as identity primary key,
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  outfit_signature text not null,
  action     text not null check (action in ('like', 'dislike', 'reject', 'wear', 'save')),
  created_at timestamptz not null default now()
);
create index if not exists feedback_user_idx on public.feedback(user_id);

-- ---------------------------------------------------------------- Row Level Security
alter table public.profiles     enable row level security;
alter table public.garments     enable row level security;
alter table public.outfits      enable row level security;
alter table public.outfit_items enable row level security;
alter table public.preferences  enable row level security;
alter table public.feedback     enable row level security;

create policy profiles_select on public.profiles for select to authenticated using (id = (select auth.uid()));
create policy profiles_insert on public.profiles for insert to authenticated with check (id = (select auth.uid()));
create policy profiles_update on public.profiles for update to authenticated using (id = (select auth.uid())) with check (id = (select auth.uid()));
-- no delete policy: a profile is removed only when the account is (cascade), via the trusted server

create policy garments_select on public.garments for select to authenticated using (user_id = (select auth.uid()));
create policy garments_insert on public.garments for insert to authenticated with check (user_id = (select auth.uid()));
create policy garments_update on public.garments for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy garments_delete on public.garments for delete to authenticated using (user_id = (select auth.uid()));

create policy outfits_select on public.outfits for select to authenticated using (user_id = (select auth.uid()));
create policy outfits_insert on public.outfits for insert to authenticated with check (user_id = (select auth.uid()));
create policy outfits_update on public.outfits for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy outfits_delete on public.outfits for delete to authenticated using (user_id = (select auth.uid()));

create policy outfit_items_select on public.outfit_items for select to authenticated using (user_id = (select auth.uid()));
create policy outfit_items_insert on public.outfit_items for insert to authenticated with check (
  user_id = (select auth.uid())
  and exists (select 1 from public.outfits  o where o.id = outfit_id  and o.user_id = (select auth.uid()))
  and exists (select 1 from public.garments g where g.id = garment_id and g.user_id = (select auth.uid())));
create policy outfit_items_delete on public.outfit_items for delete to authenticated using (user_id = (select auth.uid()));

create policy preferences_select on public.preferences for select to authenticated using (user_id = (select auth.uid()));
create policy preferences_insert on public.preferences for insert to authenticated with check (user_id = (select auth.uid()));
create policy preferences_update on public.preferences for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create policy preferences_delete on public.preferences for delete to authenticated using (user_id = (select auth.uid()));

create policy feedback_select on public.feedback for select to authenticated using (user_id = (select auth.uid()));
create policy feedback_insert on public.feedback for insert to authenticated with check (user_id = (select auth.uid()));

-- keep updated_at honest
create or replace function public.touch_updated_at() returns trigger language plpgsql set search_path = '' as $$
begin new.updated_at = now(); return new; end $$;
create trigger garments_touch before update on public.garments for each row execute function public.touch_updated_at();
create trigger profiles_touch before update on public.profiles for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------- Storage: one PRIVATE bucket, one folder per person (<user id>/<file>)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('wardrobe-photos', 'wardrobe-photos', false, 10485760, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do update set public = false, file_size_limit = excluded.file_size_limit, allowed_mime_types = excluded.allowed_mime_types;

create policy wardrobe_photos_select on storage.objects for select to authenticated
  using (bucket_id = 'wardrobe-photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy wardrobe_photos_insert on storage.objects for insert to authenticated
  with check (bucket_id = 'wardrobe-photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy wardrobe_photos_update on storage.objects for update to authenticated
  using (bucket_id = 'wardrobe-photos' and (storage.foldername(name))[1] = (select auth.uid())::text)
  with check (bucket_id = 'wardrobe-photos' and (storage.foldername(name))[1] = (select auth.uid())::text);
create policy wardrobe_photos_delete on storage.objects for delete to authenticated
  using (bucket_id = 'wardrobe-photos' and (storage.foldername(name))[1] = (select auth.uid())::text);

-- ---------------------------------------------------------------- Account deletion
-- Deleting a person is done by a TRUSTED SERVER with the secret key: first remove their folder in the bucket (rows do not cascade into storage),
-- then auth.admin.deleteUser(id); every table above cascades from auth.users. See docs/SUPABASE.md.
