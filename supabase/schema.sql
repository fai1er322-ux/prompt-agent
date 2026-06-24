-- Профили пользователей (расширение auth.users)
create table public.profiles (
  id uuid references auth.users on delete cascade primary key,
  username text unique,
  is_admin boolean default false,
  created_at timestamptz default now()
);

-- Библиотека промптов
create table public.prompts (
  id uuid default gen_random_uuid() primary key,
  user_id uuid references auth.users on delete cascade,
  title text not null,
  content text not null,
  category text default 'Общее',
  is_public boolean default false,
  likes integer default 0,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- Лайки промптов
create table public.prompt_likes (
  user_id uuid references auth.users on delete cascade,
  prompt_id uuid references public.prompts on delete cascade,
  primary key (user_id, prompt_id)
);

-- Сессии чата
create table public.sessions (
  id uuid default gen_random_uuid() primary key,
  user_id uuid references auth.users on delete cascade,
  anon_id text,
  created_at timestamptz default now()
);

-- Сообщения чата
create table public.messages (
  id uuid default gen_random_uuid() primary key,
  session_id uuid references public.sessions on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  created_at timestamptz default now()
);

-- RLS политики
alter table public.profiles enable row level security;
alter table public.prompts enable row level security;
alter table public.prompt_likes enable row level security;
alter table public.sessions enable row level security;
alter table public.messages enable row level security;

-- Profiles: читают все, редактируют только свой
create policy "profiles_select" on public.profiles for select using (true);
create policy "profiles_insert" on public.profiles for insert with check (auth.uid() = id);
create policy "profiles_update" on public.profiles for update using (auth.uid() = id);

-- Prompts: публичные видят все, личные — только владелец
create policy "prompts_select_public" on public.prompts for select using (is_public = true or auth.uid() = user_id);
create policy "prompts_insert" on public.prompts for insert with check (auth.uid() = user_id);
create policy "prompts_update" on public.prompts for update using (auth.uid() = user_id);
create policy "prompts_delete" on public.prompts for delete using (auth.uid() = user_id);

-- Likes
create policy "likes_select" on public.prompt_likes for select using (true);
create policy "likes_insert" on public.prompt_likes for insert with check (auth.uid() = user_id);
create policy "likes_delete" on public.prompt_likes for delete using (auth.uid() = user_id);

-- Sessions
create policy "sessions_all" on public.sessions using (auth.uid() = user_id or user_id is null);

-- Messages
create policy "messages_all" on public.messages using (
  session_id in (select id from public.sessions where auth.uid() = user_id or user_id is null)
);

-- Триггер: auto-create profile при регистрации
create or replace function public.handle_new_user()
returns trigger as $$
begin
  insert into public.profiles (id, username)
  values (new.id, split_part(new.email, '@', 1));
  return new;
end;
$$ language plpgsql security definer;

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- Функция обновления updated_at
create or replace function public.update_updated_at()
returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

create trigger prompts_updated_at
  before update on public.prompts
  for each row execute procedure public.update_updated_at();
