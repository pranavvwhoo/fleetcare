alter table public.vehicles
    add column vehicle_code text;

alter table public.vehicles disable trigger audit_vehicles;

update public.vehicles
set vehicle_code = 'FC-' || pg_catalog.upper(
    pg_catalog.replace(pg_catalog.gen_random_uuid()::text, '-', '')
);

alter table public.vehicles enable trigger audit_vehicles;

alter table public.vehicles
    alter column vehicle_code set default (
        'FC-' || pg_catalog.upper(
            pg_catalog.replace(pg_catalog.gen_random_uuid()::text, '-', '')
        )
    ),
    alter column vehicle_code set not null;

create unique index vehicles_vehicle_code_unique
    on public.vehicles (vehicle_code);

create or replace function public.generate_fleetcare_vehicle_code()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    if tg_op = 'INSERT' then
        new.vehicle_code := 'FC-' || pg_catalog.upper(
            pg_catalog.replace(pg_catalog.gen_random_uuid()::text, '-', '')
        );
    elsif new.vehicle_code is distinct from old.vehicle_code then
        raise exception 'Vehicle tracking codes cannot be changed'
            using errcode = '23514';
    end if;
    return new;
end;
$$;

create trigger vehicle_tracking_code_guard
before insert or update of vehicle_code on public.vehicles
for each row execute function public.generate_fleetcare_vehicle_code();
