-- 🥕 김당근 미식 (kimdanggeun.github.io) — 영구 댓글 + 방문자 통계
-- 대상: Supabase 프로젝트 kimpree-platform (mujwhyxeianqjhxlzbhy)
-- 원칙: 기존 kimpree-platform 객체(테이블·RPC·시드)는 건드리지 않는다. 새 객체는 전부 danggeun_ 접두사.
-- 적용: 2026-12-02, Management API(/v1/projects/{ref}/database/query)로 실행.

create extension if not exists pgcrypto with schema extensions;

-- ── 1. 댓글 ────────────────────────────────────────────────────────────────
create table if not exists public.danggeun_comments (
  id          bigint generated always as identity primary key,
  place_id    text not null,
  place_name  text not null default '',
  nickname    text not null default '익명',
  content     text not null,
  device      text not null default '',
  created_at  timestamptz not null default now(),
  constraint danggeun_comments_place_len   check (char_length(place_id) between 1 and 200),
  constraint danggeun_comments_place_name  check (char_length(place_name) <= 120),
  constraint danggeun_comments_nick_len    check (char_length(btrim(nickname)) between 1 and 20),
  constraint danggeun_comments_content_len check (char_length(btrim(content)) between 1 and 200),
  constraint danggeun_comments_no_tags     check (content !~ '[<>]' and nickname !~ '[<>]'),
  constraint danggeun_comments_device_fmt  check (device ~ '^[A-Za-z0-9_-]{8,64}$')
);
create index if not exists danggeun_comments_place_idx   on public.danggeun_comments (place_id, created_at desc);
create index if not exists danggeun_comments_created_idx on public.danggeun_comments (created_at desc);

alter table public.danggeun_comments enable row level security;

drop policy if exists danggeun_comments_read on public.danggeun_comments;
create policy danggeun_comments_read on public.danggeun_comments
  for select to anon, authenticated using (true);

drop policy if exists danggeun_comments_write on public.danggeun_comments;
create policy danggeun_comments_write on public.danggeun_comments
  for insert to anon, authenticated
  with check (
    char_length(btrim(content)) between 1 and 200
    and char_length(btrim(nickname)) between 1 and 20
    and content !~ '[<>]' and nickname !~ '[<>]'
    and device ~ '^[A-Za-z0-9_-]{8,64}$'
  );

grant select, insert on public.danggeun_comments to anon, authenticated;
grant usage, select on sequence public.danggeun_comments_id_seq to anon, authenticated;

-- 스팸 가드: 한 기기(device)가 10분에 10건, 하루 60건을 넘기지 못한다.
create or replace function public.danggeun_comment_guard()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  if (select count(*) from danggeun_comments
       where device = new.device and created_at > now() - interval '10 minutes') >= 10
     or (select count(*) from danggeun_comments
       where device = new.device and created_at > now() - interval '1 day') >= 60 then
    raise exception '너무 많이 남겼어요. 잠시 뒤에 다시 써 주세요.' using errcode = 'PT429';
  end if;
  new.created_at := now();
  return new;
end $$;
revoke all on function public.danggeun_comment_guard() from public, anon, authenticated;

drop trigger if exists danggeun_comments_guard on public.danggeun_comments;
create trigger danggeun_comments_guard before insert on public.danggeun_comments
  for each row execute function public.danggeun_comment_guard();

-- 자기 댓글 지우기: 그 기기 토큰이 일치하는 행만 지운다(남의 댓글은 못 지운다).
create or replace function public.delete_danggeun_comment(p_id bigint, p_device text)
returns int
language plpgsql
security definer
set search_path = public
as $$
declare n int;
begin
  if p_device is null or p_device !~ '^[A-Za-z0-9_-]{8,64}$' then return 0; end if;
  delete from danggeun_comments where id = p_id and device = p_device;
  get diagnostics n = row_count;
  return n;
end $$;
grant execute on function public.delete_danggeun_comment(bigint, text) to anon, authenticated;

-- ── 2. 방문자 ──────────────────────────────────────────────────────────────
-- 하루·방문자 1행. 방문자는 브라우저가 만든 임의 토큰(vid)의 해시로만 구분한다(개인정보 없음).
create table if not exists public.danggeun_visits (
  day        date not null,
  vid        text not null,
  views      int  not null default 1,
  first_seen timestamptz not null default now(),
  last_seen  timestamptz not null default now(),
  primary key (day, vid),
  constraint danggeun_visits_vid_fmt check (vid ~ '^[A-Za-z0-9_-]{8,64}$')
);
alter table public.danggeun_visits enable row level security;
-- 정책 없음 = anon 은 직접 읽지도 쓰지도 못한다. 오직 아래 RPC 두 개로만.

create or replace function public.record_danggeun_visit(p_vid text)
returns void
language plpgsql
security definer
set search_path = public, extensions
as $$
declare d date := (now() at time zone 'Asia/Seoul')::date;
begin
  if p_vid is null or p_vid !~ '^[A-Za-z0-9_-]{8,64}$' then return; end if;
  insert into danggeun_visits (day, vid, views, first_seen, last_seen)
  values (d, encode(digest(p_vid, 'sha256'), 'hex'), 1, now(), now())
  on conflict (day, vid) do update
    set views = danggeun_visits.views + 1, last_seen = now();
end $$;
grant execute on function public.record_danggeun_visit(text) to anon, authenticated;

-- ── 3. 관리자 키(해시만 저장, 아무도 직접 못 읽음) ─────────────────────────
create table if not exists public.danggeun_admin_secret (
  id         int primary key default 1,
  key_hash   text not null,
  updated_at timestamptz not null default now(),
  constraint danggeun_admin_secret_one check (id = 1)
);
alter table public.danggeun_admin_secret enable row level security;
revoke all on public.danggeun_admin_secret from anon, authenticated;

create table if not exists public.danggeun_admin_attempt (
  id   bigint generated always as identity primary key,
  at   timestamptz not null default now(),
  ok   boolean not null
);
alter table public.danggeun_admin_attempt enable row level security;
revoke all on public.danggeun_admin_attempt from anon, authenticated;

-- 통계: 관리자 키가 맞아야만 값이 나온다. 틀리면 예외(권한 없음).
create or replace function public.get_danggeun_visit_stats(p_key text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  d       date := (now() at time zone 'Asia/Seoul')::date;
  h       text;
  fails   int;
  given   text := encode(digest(coalesce(p_key, ''), 'sha256'), 'hex');
begin
  select count(*) into fails from danggeun_admin_attempt
   where not ok and at > now() - interval '15 minutes';
  if fails >= 30 then
    raise exception '시도가 너무 많습니다. 15분 뒤에 다시 시도하세요.' using errcode = 'PT429';
  end if;

  select key_hash into h from danggeun_admin_secret where id = 1;
  if h is null or given <> h then
    insert into danggeun_admin_attempt (ok) values (false);
    raise exception '비밀번호가 맞지 않습니다.' using errcode = '28000';
  end if;
  insert into danggeun_admin_attempt (ok) values (true);

  return jsonb_build_object(
    'today',       (select count(*) from danggeun_visits where day = d),
    'today_views', (select coalesce(sum(views), 0) from danggeun_visits where day = d),
    'yesterday',   (select count(*) from danggeun_visits where day = d - 1),
    'last7',       (select count(*) from danggeun_visits where day > d - 7),
    'last7_views', (select coalesce(sum(views), 0) from danggeun_visits where day > d - 7),
    'total',       (select count(*) from danggeun_visits),
    'total_views', (select coalesce(sum(views), 0) from danggeun_visits),
    'comments_total', (select count(*) from danggeun_comments),
    'comments_today', (select count(*) from danggeun_comments
                        where (created_at at time zone 'Asia/Seoul')::date = d),
    'daily', (
      select coalesce(jsonb_agg(jsonb_build_object('day', day, 'visitors', v, 'views', w) order by day desc), '[]'::jsonb)
      from (select day, count(*) v, sum(views) w from danggeun_visits
             where day > d - 14 group by day) s),
    'popular', (
      select coalesce(jsonb_agg(jsonb_build_object('place_id', place_id, 'place_name', place_name,
                                                   'count', cnt) order by cnt desc), '[]'::jsonb)
      from (select place_id, max(place_name) place_name, count(*) cnt
              from danggeun_comments group by place_id order by count(*) desc limit 10) t),
    'recent', (
      select coalesce(jsonb_agg(jsonb_build_object('place_name', place_name, 'nickname', nickname,
                                                   'content', content, 'created_at', created_at)
                                order by created_at desc), '[]'::jsonb)
      from (select * from danggeun_comments order by created_at desc limit 12) r)
  );
end $$;
grant execute on function public.get_danggeun_visit_stats(text) to anon, authenticated;

-- 관리자 키 설정(해시만 저장). 실제 값은 배포 시 Management API로 넣고 이 파일에는 남기지 않는다.
--   insert into public.danggeun_admin_secret (id, key_hash)
--   values (1, encode(digest('<PASSCODE>', 'sha256'), 'hex'))
--   on conflict (id) do update set key_hash = excluded.key_hash, updated_at = now();
