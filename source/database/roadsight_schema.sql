-- RoadSight dedicated project, optional server-only staging schema.
-- Run once in the NEW RoadSight project, never in an unrelated project.
begin;
create table public.roadsight_reports (
 id uuid primary key,
 created_at timestamptz not null default now(),
 detected_at timestamptz not null,
 source text not null check (source in ('image','video','live')),
 detection_count integer not null check (detection_count between 1 and 1000000),
 max_confidence double precision check (max_confidence between 0 and 1),
 latitude double precision not null check (latitude between -90 and 90),
 longitude double precision not null check (longitude between -180 and 180),
 location_source text not null check (location_source in ('device','manual')),
 accuracy_m double precision check (accuracy_m between 0 and 50000000),
 location_captured_at timestamptz,
 notes text not null default '' check (char_length(notes)<=500),
 status text not null default 'pending' check (status in ('pending','reviewed','repair_reported')),
 evidence_b64 text check (char_length(evidence_b64)<=136536),
 has_evidence boolean generated always as (evidence_b64 is not null) stored,
 check ((source='video' and evidence_b64 is null) or (source in ('image','live') and evidence_b64 is not null)),
 check ((location_source='device' and accuracy_m is not null and location_captured_at is not null) or (location_source='manual' and accuracy_m is null and location_captured_at is null))
);
alter table public.roadsight_reports enable row level security;
revoke all on public.roadsight_reports from public, anon, authenticated;
grant select, insert, update, delete on public.roadsight_reports to service_role;
create index roadsight_reports_status_date on public.roadsight_reports(status, created_at desc);
create index roadsight_reports_date on public.roadsight_reports(created_at desc);
-- Serialize inserts to enforce a small staging budget, allowing idempotent retry.
create function public.roadsight_limit_reports() returns trigger language plpgsql
security invoker set search_path = '' as $$
begin
 perform pg_catalog.pg_advisory_xact_lock(812340192);
 if not exists(select 1 from public.roadsight_reports where id=new.id)
    and (select count(*) from public.roadsight_reports)>=1000 then
   raise exception 'RoadSight staging report limit reached';
 end if;
 return new;
end;
$$;
revoke all on function public.roadsight_limit_reports() from public, anon, authenticated;
grant execute on function public.roadsight_limit_reports() to service_role;
create trigger roadsight_report_limit before insert on public.roadsight_reports
for each row execute function public.roadsight_limit_reports();
commit;
