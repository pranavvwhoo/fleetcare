alter table public.maintenance_requests
    add column if not exists scheduled_at timestamptz;

create index if not exists maintenance_requests_scheduled_at_idx
    on public.maintenance_requests (scheduled_at)
    where scheduled_at is not null;

create or replace function public.schedule_fleetcare_maintenance(
    p_request_id bigint,
    p_scheduled_at timestamptz
)
returns public.maintenance_requests
language plpgsql
security definer
set search_path = ''
as $$
declare
    target public.maintenance_requests;
    updated_request public.maintenance_requests;
begin
    if not public.is_fleetcare_manager() then
        raise exception 'Only Admins and Fleet Managers may schedule maintenance'
            using errcode = '42501';
    end if;
    if p_scheduled_at is null or p_scheduled_at <= now() then
        raise exception 'Choose a future appointment time'
            using errcode = '23514';
    end if;

    select * into target
    from public.maintenance_requests
    where id = p_request_id
    for update;

    if target.id is null then
        raise exception 'Maintenance request not found'
            using errcode = 'P0002';
    end if;
    if target.status not in ('submitted', 'approved', 'assigned') then
        raise exception 'Only submitted, approved, or assigned requests can be scheduled'
            using errcode = '23514';
    end if;

    update public.maintenance_requests
    set scheduled_at = p_scheduled_at
    where id = p_request_id
    returning * into updated_request;

    return updated_request;
end;
$$;

revoke execute on function public.schedule_fleetcare_maintenance(bigint, timestamptz) from public, anon;
grant execute on function public.schedule_fleetcare_maintenance(bigint, timestamptz) to authenticated;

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
            (
                select count(*)
                from public.maintenance_requests as request
                where (p_start is null or (request.created_at at time zone 'Asia/Kolkata')::date >= p_start)
                  and (p_end is null or (request.created_at at time zone 'Asia/Kolkata')::date <= p_end)
            ),
            'by_status',
            coalesce(
                (
                    select jsonb_agg(
                        jsonb_build_object('status', totals.status, 'count', totals.count)
                        order by totals.status
                    )
                    from (
                        select request.status, count(*) as count
                        from public.maintenance_requests as request
                        where (p_start is null or (request.created_at at time zone 'Asia/Kolkata')::date >= p_start)
                          and (p_end is null or (request.created_at at time zone 'Asia/Kolkata')::date <= p_end)
                        group by request.status
                    ) as totals
                ),
                '[]'::jsonb
            ),
            'completed_costs',
            coalesce(
                (
                    select jsonb_agg(
                        jsonb_build_object('currency', totals.currency, 'total', totals.total)
                        order by totals.currency
                    )
                    from (
                        select record.currency, sum(record.cost_amount)::numeric as total
                        from public.maintenance_records as record
                        join public.maintenance_requests as request on request.id = record.request_id
                        where (p_start is null or record.completed_on >= p_start)
                          and (p_end is null or record.completed_on <= p_end)
                        group by record.currency
                    ) as totals
                ),
                '[]'::jsonb
            )
        ),
        'fleet',
        jsonb_build_object(
            'vehicles',
            jsonb_build_object(
                'total', (select count(*) from public.vehicles),
                'active', (select count(*) from public.vehicles where status = 'active'),
                'inactive', (select count(*) from public.vehicles where status = 'inactive'),
                'retired', (select count(*) from public.vehicles where status = 'retired')
            ),
            'assignments',
            jsonb_build_object(
                'total', (select count(*) from public.vehicle_assignments),
                'active', (
                    select count(*) from public.vehicle_assignments
                    where ended_at is null
                ),
                'started_in_period', (
                    select count(*) from public.vehicle_assignments as assignment
                    where (p_start is null or (assignment.started_at at time zone 'Asia/Kolkata')::date >= p_start)
                      and (p_end is null or (assignment.started_at at time zone 'Asia/Kolkata')::date <= p_end)
                ),
                'ended_in_period', (
                    select count(*) from public.vehicle_assignments as assignment
                    where assignment.ended_at is not null
                      and (p_start is null or (assignment.ended_at at time zone 'Asia/Kolkata')::date >= p_start)
                      and (p_end is null or (assignment.ended_at at time zone 'Asia/Kolkata')::date <= p_end)
                )
            )
        ),
        'fuel',
        coalesce(
            (
                select jsonb_agg(
                    jsonb_build_object(
                        'currency', totals.currency,
                        'fill_count', totals.fill_count,
                        'litres', totals.litres,
                        'total', totals.total
                    )
                    order by totals.currency
                )
                from (
                    select
                        fuel.currency,
                        count(*) as fill_count,
                        sum(fuel.quantity_litres)::numeric as litres,
                        sum(fuel.quantity_litres * fuel.unit_price)::numeric as total
                    from public.fuel_records as fuel
                    where (p_start is null or fuel.recorded_on >= p_start)
                      and (p_end is null or fuel.recorded_on <= p_end)
                    group by fuel.currency
                ) as totals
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
            ),
            'expired_documents',
            (
                select count(*)
                from public.vehicle_documents
                where expires_on < (now() at time zone 'Asia/Kolkata')::date
            ),
            'expiring_documents',
            (
                select count(*)
                from public.vehicle_documents
                where expires_on between
                    (now() at time zone 'Asia/Kolkata')::date
                    and (now() at time zone 'Asia/Kolkata')::date + 30
            )
        )
    )
$$;

revoke execute on function public.fleetcare_report_overview(date, date) from public, anon;
grant execute on function public.fleetcare_report_overview(date, date) to authenticated;
