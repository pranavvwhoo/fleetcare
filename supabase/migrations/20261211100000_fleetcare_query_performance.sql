create extension if not exists pg_trgm;

create index if not exists vehicles_search_trgm_idx
    on public.vehicles using gin (
        vehicle_code gin_trgm_ops,
        registration_number gin_trgm_ops,
        make gin_trgm_ops,
        model gin_trgm_ops,
        vin gin_trgm_ops
    );

create index if not exists drivers_search_trgm_idx
    on public.drivers using gin (
        first_name gin_trgm_ops,
        last_name gin_trgm_ops,
        licence_number gin_trgm_ops,
        email gin_trgm_ops,
        phone gin_trgm_ops
    );

create index if not exists drivers_active_expiry_idx
    on public.drivers (is_active, licence_expiry);

create index if not exists profiles_search_trgm_idx
    on public.profiles using gin (
        email gin_trgm_ops,
        first_name gin_trgm_ops,
        last_name gin_trgm_ops
    );

create index if not exists profiles_active_mechanics_idx
    on public.profiles (id desc)
    where role = 'mechanic' and is_active;

create index if not exists profiles_role_active_created_idx
    on public.profiles (role, is_active, created_at desc);

create index if not exists maintenance_requests_search_trgm_idx
    on public.maintenance_requests using gin (title gin_trgm_ops, description gin_trgm_ops);

create index if not exists maintenance_requests_created_at_idx
    on public.maintenance_requests (created_at desc);

create index if not exists maintenance_requests_vehicle_status_created_idx
    on public.maintenance_requests (vehicle_id, status, created_at desc);

create index if not exists maintenance_records_search_trgm_idx
    on public.maintenance_records using gin (service_details gin_trgm_ops);

create index if not exists maintenance_records_completed_on_idx
    on public.maintenance_records (completed_on);

create index if not exists maintenance_records_currency_completed_idx
    on public.maintenance_records (currency, completed_on desc);

create index if not exists service_schedules_search_trgm_idx
    on public.service_schedules using gin (service_type gin_trgm_ops);

create index if not exists fuel_records_search_trgm_idx
    on public.fuel_records using gin (fuel_type gin_trgm_ops);

create index if not exists fuel_records_recorded_on_idx
    on public.fuel_records (recorded_on);

create index if not exists expenses_search_trgm_idx
    on public.expenses using gin (description gin_trgm_ops);

create index if not exists expenses_incurred_on_idx
    on public.expenses (incurred_on);

create index if not exists expenses_category_incurred_idx
    on public.expenses (category, incurred_on desc);

create index if not exists vehicle_assignments_started_at_idx
    on public.vehicle_assignments (started_at);

create index if not exists vehicle_assignments_ended_at_idx
    on public.vehicle_assignments (ended_at)
    where ended_at is not null;

create index if not exists vehicle_assignments_active_started_idx
    on public.vehicle_assignments (started_at desc)
    where ended_at is null;

create index if not exists audit_logs_search_trgm_idx
    on public.audit_logs using gin (action gin_trgm_ops, target_type gin_trgm_ops, target_id gin_trgm_ops);

create or replace function public.fleetcare_dashboard_summary()
returns jsonb
language sql
stable
security invoker
set search_path = ''
as $$
    with vehicle_totals as (
        select count(*) as total, count(*) filter (where status = 'active') as active
        from public.vehicles
    ),
    request_status_totals as (
        select status, count(*) as total
        from public.maintenance_requests
        group by status
    ),
    maintenance_totals as (
        select
            coalesce(sum(total) filter (
                where status not in ('completed', 'rejected', 'cancelled')
            ), 0) as open,
            coalesce(sum(total) filter (where status = 'in_progress'), 0) as in_progress
        from request_status_totals
    )
    select jsonb_build_object(
        'vehicles',
        (select jsonb_build_object('total', total, 'active', active) from vehicle_totals),
        'maintenance',
        (select jsonb_build_object('open', open, 'in_progress', in_progress) from maintenance_totals),
        'overdue_schedules',
        (
            select count(distinct schedule.id)
            from public.service_schedules as schedule
            join public.vehicles as vehicle on vehicle.id = schedule.vehicle_id
            where schedule.is_active
              and (
                  schedule.next_due_date < (now() at time zone 'Asia/Kolkata')::date
                  or schedule.next_due_km <= vehicle.odometer_km
              )
        )
    )
$$;

create or replace function public.fleetcare_report_overview(
    p_start date default null,
    p_end date default null
)
returns jsonb
language sql
stable
security invoker
set search_path = ''
as $$
    with request_status as (
        select request.status, count(*) as total
        from public.maintenance_requests as request
        where (p_start is null or request.created_at >= (p_start::timestamp at time zone 'Asia/Kolkata'))
          and (p_end is null or request.created_at < ((p_end + 1)::timestamp at time zone 'Asia/Kolkata'))
        group by request.status
    ),
    request_summary as (
        select
            coalesce(sum(total), 0) as total_requests,
            coalesce(
                jsonb_agg(
                    jsonb_build_object('status', status, 'count', total)
                    order by status
                ),
                '[]'::jsonb
            ) as by_status
        from request_status
    ),
    maintenance_costs as (
        select record.currency, sum(record.cost_amount)::numeric as total
        from public.maintenance_records as record
        where (p_start is null or record.completed_on >= p_start)
          and (p_end is null or record.completed_on <= p_end)
        group by record.currency
    ),
    vehicle_totals as (
        select
            count(*) as total,
            count(*) filter (where status = 'active') as active,
            count(*) filter (where status = 'inactive') as inactive,
            count(*) filter (where status = 'retired') as retired
        from public.vehicles
    ),
    assignment_totals as (
        select
            count(*) as total,
            count(*) filter (where ended_at is null) as active,
            count(*) filter (
                where (p_start is null or started_at >= (p_start::timestamp at time zone 'Asia/Kolkata'))
                  and (p_end is null or started_at < ((p_end + 1)::timestamp at time zone 'Asia/Kolkata'))
            ) as started_in_period,
            count(*) filter (
                where ended_at is not null
                  and (p_start is null or ended_at >= (p_start::timestamp at time zone 'Asia/Kolkata'))
                  and (p_end is null or ended_at < ((p_end + 1)::timestamp at time zone 'Asia/Kolkata'))
            ) as ended_in_period
        from public.vehicle_assignments
    ),
    fuel_totals as (
        select
            fuel.currency,
            count(*) as fill_count,
            sum(fuel.quantity_litres)::numeric as litres,
            sum(fuel.quantity_litres * fuel.unit_price)::numeric as total
        from public.fuel_records as fuel
        where (p_start is null or fuel.recorded_on >= p_start)
          and (p_end is null or fuel.recorded_on <= p_end)
        group by fuel.currency
    )
    select jsonb_build_object(
        'costs',
        coalesce(
            (
                select jsonb_agg(
                    jsonb_build_object('currency', report.currency, 'total', report.total)
                    order by report.currency
                )
                from public.fleetcare_cost_report(null, p_start, p_end) as report
            ),
            '[]'::jsonb
        ),
        'maintenance',
        jsonb_build_object(
            'total_requests',
            (select total_requests from request_summary),
            'by_status',
            (select by_status from request_summary),
            'completed_costs',
            coalesce(
                (
                    select jsonb_agg(
                        jsonb_build_object('currency', currency, 'total', total)
                        order by currency
                    )
                    from maintenance_costs
                ),
                '[]'::jsonb
            )
        ),
        'fleet',
        jsonb_build_object(
            'vehicles',
            (select jsonb_build_object(
                'total', total,
                'active', active,
                'inactive', inactive,
                'retired', retired
            ) from vehicle_totals),
            'assignments',
            (select jsonb_build_object(
                'total', total,
                'active', active,
                'started_in_period', started_in_period,
                'ended_in_period', ended_in_period
            ) from assignment_totals)
        ),
        'fuel',
        coalesce(
            (
                select jsonb_agg(
                    jsonb_build_object(
                        'currency', currency,
                        'fill_count', fill_count,
                        'litres', litres,
                        'total', total
                    )
                    order by currency
                )
                from fuel_totals
            ),
            '[]'::jsonb
        ),
        'compliance',
        jsonb_build_object(
            'overdue_schedules',
            (
                select count(distinct schedule.id)
                from public.service_schedules as schedule
                join public.vehicles as vehicle on vehicle.id = schedule.vehicle_id
                where schedule.is_active
                  and (
                      schedule.next_due_date < (now() at time zone 'Asia/Kolkata')::date
                      or schedule.next_due_km <= vehicle.odometer_km
                  )
            ),
            'due_soon_schedules',
            (
                select count(*)
                from public.service_schedules as schedule
                where schedule.is_active
                  and schedule.next_due_date between
                      (now() at time zone 'Asia/Kolkata')::date
                      and (now() at time zone 'Asia/Kolkata')::date + 30
            )
        )
    )
$$;

revoke execute on function public.fleetcare_dashboard_summary() from public, anon;
revoke execute on function public.fleetcare_report_overview(date, date) from public, anon;
grant execute on function public.fleetcare_dashboard_summary() to authenticated;
grant execute on function public.fleetcare_report_overview(date, date) to authenticated;
