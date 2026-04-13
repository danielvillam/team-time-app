from datetime import date, time

from app.domain.enums import RestrictionType, ServiceType, Weekday
from app.domain.models import Employee, InputDataset, Service, TimeRestriction
from app.services.scheduler import SchedulerEngine
from app.services.validator import ValidationEngine


def _active_staff_count(assignments: list, check_time: time, consider_absence: bool = False) -> int:
    active_count = 0
    for item in assignments:
        if not (item.start_time <= check_time < item.end_time):
            continue
        if consider_absence and item.absence_start and item.absence_end and item.absence_start <= check_time < item.absence_end:
            continue
        if item.lunch_start and item.lunch_end and item.lunch_start <= check_time < item.lunch_end:
            continue
        active_count += 1
    return active_count


def test_scheduler_excludes_nayeli_on_saturday() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="N1",
                name="Nayeli Diaz",
                restrictions=[
                    TimeRestriction(
                        day_of_week=None,
                        start_time=time(hour=0, minute=0),
                        end_time=time(hour=23, minute=59),
                        restriction_type=RestrictionType.NO_SATURDAY,
                    )
                ],
            ),
            Employee(identifier="A1", name="Ana Lopez"),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=1)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)

    saturday_assignments = [a for a in schedule.assignments if a.current_date.weekday() == 5]
    assert saturday_assignments
    assert all("NAYELI" not in a.employee_name.upper() for a in saturday_assignments)


def test_scheduler_applies_laura_mesa_tuesday_early_leave() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="L1",
                name="Laura Mesa",
                restrictions=[
                    TimeRestriction(
                        day_of_week=Weekday.TUESDAY,
                        start_time=time(hour=15, minute=30),
                        end_time=time(hour=23, minute=59),
                        restriction_type=RestrictionType.EARLY_LEAVE,
                    )
                ],
            )
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)

    tuesday_records = [a for a in schedule.assignments if a.current_date == date(2026, 3, 3)]
    assert tuesday_records
    assert all(a.end_time.strftime("%H:%M") == "15:30" for a in tuesday_records)


def test_scheduler_skips_holidays_and_sundays() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Ana Lopez")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays={date(2026, 3, 2)},
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)

    assigned_dates = {a.current_date for a in schedule.assignments}
    assert date(2026, 3, 1) not in assigned_dates
    assert date(2026, 3, 2) not in assigned_dates
    assert schedule.fairness_hours_by_employee


def test_scheduler_uses_zero_legal_hours_when_not_provided() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Ana Lopez")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays={date(2026, 1, 1), date(2026, 1, 12)},
    )

    schedule = SchedulerEngine().build(dataset, 2026, 1)
    assert schedule.legal_required_hours == 0


def test_scheduler_uses_manual_legal_required_hours_override() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Ana Lopez")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 1)
    assert schedule.legal_required_hours == 175


def test_scheduler_applies_saturday_minimum_employees_from_excel_override() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Ana 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Ana 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Ana 3", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A4", name="Ana 4", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A5", name="Ana 5", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=2)],
        vacations=[],
        holidays=set(),
        saturday_min_employees_override=3,
        saturday_max_employees_override=4,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    saturday = date(2026, 3, 7)
    saturday_assignments = [a for a in schedule.assignments if a.current_date == saturday]

    assert len(saturday_assignments) == 3
    assert all(a.current_date.weekday() == 5 for a in saturday_assignments)


def test_scheduler_reports_saturday_excess_when_service_base_exceeds_max() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Ana 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Ana 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Ana 3", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A4", name="Ana 4", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A5", name="Ana 5", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=5)],
        vacations=[],
        holidays=set(),
        saturday_min_employees_override=3,
        saturday_max_employees_override=4,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    saturday = date(2026, 3, 7)
    saturday_assignments = [a for a in schedule.assignments if a.current_date == saturday]

    assert len(saturday_assignments) == 4
    assert sum(1 for alert in schedule.alerts if alert.code == "SATURDAY_SERVICE_OVER_MAX") == 1

    alerts = ValidationEngine().validate(dataset, schedule)
    assert not any(alert.code == "SATURDAY_MAX_EMPLOYEES_EXCEEDED" for alert in alerts)
    assert not any(alert.current_date == saturday and alert.code == "SATURDAY_MAX_EMPLOYEES_EXCEEDED" for alert in alerts)


def test_scheduler_matches_services_with_accents() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Ana Lopez", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Bea Gil", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Cami Ruiz", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    monday_eps = [a for a in schedule.assignments if a.current_date == monday and a.service_name == ServiceType.LINEA_EPS]
    assert len(monday_eps) == 3


def test_scheduler_assigns_all_available_employees_per_day() -> None:
    employees = [
        Employee(identifier=f"A{i}", name=f"Emp {i}", allowed_services={ServiceType.LINEA_EPS, ServiceType.WHATSAPP})
        for i in range(1, 10)
    ]
    dataset = InputDataset(
        employees=employees,
        services=[
            Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0),
            Service(name=ServiceType.WHATSAPP, min_weekday=2, min_saturday=0),
        ],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    monday_assignments = [a for a in schedule.assignments if a.current_date == monday]
    assert len(monday_assignments) == 9


def test_scheduler_staggers_lunch_for_four_people_service() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Emp 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Emp 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Emp 3", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A4", name="Emp 4", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=4, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    monday_assignments = [
        item for item in schedule.assignments if item.current_date == monday and item.service_name == ServiceType.LINEA_EPS
    ]

    check_time = time(hour=12, minute=30)
    active_at_1230 = 0
    for item in monday_assignments:
        if item.lunch_start and item.lunch_end and item.lunch_start <= check_time < item.lunch_end:
            continue
        if item.start_time <= check_time < item.end_time:
            active_at_1230 += 1

    assert active_at_1230 >= 1


def test_scheduler_two_people_service_has_no_lunch_coverage_gap() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="P1", name="Poliza 1", allowed_services={ServiceType.LINEA_POLIZAS}),
            Employee(identifier="P2", name="Poliza 2", allowed_services={ServiceType.LINEA_POLIZAS}),
        ],
        services=[Service(name=ServiceType.LINEA_POLIZAS, min_weekday=2, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    alerts = ValidationEngine().validate(dataset, schedule)
    monday = date(2026, 3, 2)

    monday_lunch_gaps = [
        item for item in alerts if item.code == "LUNCH_COVERAGE_GAP" and item.current_date == monday
    ]
    assert not monday_lunch_gaps


def test_scheduler_avoids_sofia_in_two_people_service_on_wednesday() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="S1",
                name="Sofia Perez",
                allowed_services={ServiceType.LINEA_POLIZAS, ServiceType.LINEA_EPS},
                restrictions=[
                    TimeRestriction(
                        day_of_week=Weekday.WEDNESDAY,
                        start_time=time(hour=11, minute=30),
                        end_time=time(hour=12, minute=30),
                        restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
                    )
                ],
            ),
            Employee(identifier="P1", name="Poliza 1", allowed_services={ServiceType.LINEA_POLIZAS}),
            Employee(identifier="P2", name="Poliza 2", allowed_services={ServiceType.LINEA_POLIZAS}),
            Employee(identifier="E1", name="EPS 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E2", name="EPS 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E3", name="EPS 3", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[
            Service(name=ServiceType.LINEA_POLIZAS, min_weekday=2, min_saturday=0),
            Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0),
        ],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    wednesday = date(2026, 3, 4)
    polizas_names = {
        item.employee_name
        for item in schedule.assignments
        if item.current_date == wednesday and item.service_name == ServiceType.LINEA_POLIZAS
    }
    assert "Sofia Perez" not in polizas_names


def test_scheduler_does_not_force_sofia_late_entry() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="S1", name="Sofia Perez", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E1", name="EPS 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E2", name="EPS 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E3", name="EPS 3", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=4, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    wednesday = date(2026, 3, 4)
    sofia_record = next(
        item for item in schedule.assignments if item.current_date == wednesday and item.employee_name == "Sofia Perez"
    )
    assert sofia_record.start_time.strftime("%H:%M") in {"07:00", "08:00"}


def test_scheduler_uses_distinct_lunch_slots_for_four_people_service() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Emp 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Emp 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Emp 3", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A4", name="Emp 4", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=4, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    lunches = [
        (item.lunch_start.strftime("%H:%M"), item.lunch_end.strftime("%H:%M"))
        for item in schedule.assignments
        if item.current_date == monday and item.service_name == ServiceType.LINEA_EPS and item.lunch_start and item.lunch_end
    ]
    assert len(lunches) == len(set(lunches))


def test_scheduler_applies_morning_block_restriction_as_late_entry() -> None:
    blocked = Employee(
        identifier="B1",
        name="Bloqueada",
        allowed_services={ServiceType.LINEA_EPS},
        restrictions=[
            TimeRestriction(
                day_of_week=Weekday.TUESDAY,
                start_time=time(hour=0, minute=30),
                end_time=time(hour=8, minute=30),
                restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
            )
        ],
    )
    dataset = InputDataset(
        employees=[
            blocked,
            Employee(identifier="A1", name="Ana", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Bea", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=2, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    tuesday = date(2026, 3, 3)
    blocked_records = [
        item
        for item in schedule.assignments
        if item.current_date == tuesday and item.service_name == ServiceType.LINEA_EPS and item.employee_name == "Bloqueada"
    ]
    if blocked_records:
        assert all(item.start_time >= time(hour=8, minute=30) for item in blocked_records)


def test_scheduler_uses_time_window_blocked_employee_as_last_resort() -> None:
    blocked = Employee(
        identifier="B1",
        name="Bloqueada",
        allowed_services={ServiceType.LINEA_EPS},
        restrictions=[
            TimeRestriction(
                day_of_week=Weekday.TUESDAY,
                start_time=time(hour=0, minute=30),
                end_time=time(hour=8, minute=30),
                restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
            )
        ],
    )
    dataset = InputDataset(
        employees=[
            blocked,
            Employee(identifier="A1", name="Ana", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=2, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    tuesday = date(2026, 3, 3)
    tuesday_names = {
        item.employee_name
        for item in schedule.assignments
        if item.current_date == tuesday and item.service_name == ServiceType.LINEA_EPS
    }
    assert "Bloqueada" in tuesday_names


def test_scheduler_preserves_midday_study_absence_and_resumes_afterward() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="E1",
                name="Estudio Emp",
                allowed_services={ServiceType.LINEA_EPS},
                restrictions=[
                    TimeRestriction(
                        day_of_week=Weekday.MONDAY,
                        start_time=time(hour=11, minute=30),
                        end_time=time(hour=14, minute=30),
                        restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
                    )
                ],
            )
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    record = next(
        item
        for item in schedule.assignments
        if item.current_date == monday and item.employee_name == "Estudio Emp"
    )

    assert record.start_time.strftime("%H:%M") in {"07:00", "08:00"}
    assert record.end_time.strftime("%H:%M") == "18:00"
    assert record.absence_start and record.absence_start.strftime("%H:%M") == "11:30"
    assert record.absence_end and record.absence_end.strftime("%H:%M") == "14:30"
    assert record.lunch_start is None and record.lunch_end is None

    alerts = ValidationEngine().validate(dataset, schedule)
    assert not any(alert.code == "RESTRICTION_VIOLATION" for alert in alerts)


def test_scheduler_avoids_lunch_gaps_with_three_people() -> None:
    """Verify that with 3+ people in service, no check_time has 0 active staff during lunch window."""
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Ana", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A2", name="Blanca", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="A3", name="Clara", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    check_times = [
        time(hour=12, minute=0),
        time(hour=12, minute=15),
        time(hour=12, minute=30),
        time(hour=12, minute=45),
    ]

    # Verify every weekday has no gaps at critical check times
    for day_of_month in range(2, 31):  # Skip Sundays
        current_date = date(2026, 3, day_of_month)
        if current_date.weekday() == 6:  # Sunday
            continue

        day_assignments = [a for a in schedule.assignments if a.current_date == current_date and a.service_name == ServiceType.LINEA_EPS]
        assert len(day_assignments) >= 3, f"March {day_of_month}: Expected 3+ assignments, got {len(day_assignments)}"

        for check_time in check_times:
            active_count = _active_staff_count(day_assignments, check_time)
            assert active_count > 0, f"March {day_of_month} at {check_time.strftime('%H:%M')}: No active staff (all in lunch)"


def test_scheduler_minimizes_single_coverage_when_one_employee_has_midday_absence() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="A1",
                name="Emp 1",
                allowed_services={ServiceType.LINEA_EPS},
            ),
            Employee(
                identifier="A2",
                name="Emp 2",
                allowed_services={ServiceType.LINEA_EPS},
            ),
            Employee(
                identifier="A3",
                name="Emp 3",
                allowed_services={ServiceType.LINEA_EPS},
            ),
            Employee(
                identifier="A4",
                name="Emp 4",
                allowed_services={ServiceType.LINEA_EPS},
                restrictions=[
                    TimeRestriction(
                        day_of_week=Weekday.MONDAY,
                        start_time=time(hour=12, minute=0),
                        end_time=time(hour=14, minute=0),
                        restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
                    )
                ],
            ),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=4, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    eps_assignments = [
        item
        for item in schedule.assignments
        if item.current_date == monday and item.service_name == ServiceType.LINEA_EPS
    ]
    assert len(eps_assignments) == 4

    check_times = [
        time(hour=12, minute=0),
        time(hour=12, minute=15),
        time(hour=12, minute=30),
        time(hour=12, minute=45),
        time(hour=13, minute=0),
        time(hour=13, minute=15),
        time(hour=13, minute=30),
        time(hour=13, minute=45),
    ]

    active_counts: list[int] = []
    for check_time in check_times:
        active_count = _active_staff_count(eps_assignments, check_time, consider_absence=True)
        active_counts.append(active_count)

    assert min(active_counts) == 1
    assert active_counts.count(1) == 1


def test_scheduler_assigns_extra_to_highest_minimum_service() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="A1", name="Emp 1", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="A2", name="Emp 2", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="A3", name="Emp 3", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="A4", name="Emp 4", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="A5", name="Emp 5", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="A6", name="Emp 6", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
        ],
        services=[
            Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0),
            Service(name=ServiceType.LINEA_POLIZAS, min_weekday=2, min_saturday=0),
        ],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    monday_assignments = [a for a in schedule.assignments if a.current_date == monday]

    eps_count = sum(1 for a in monday_assignments if a.service_name == ServiceType.LINEA_EPS)
    polizas_count = sum(1 for a in monday_assignments if a.service_name == ServiceType.LINEA_POLIZAS)

    assert eps_count == 4
    assert polizas_count == 2


def test_scheduler_applies_afternoon_block_as_early_exit_without_violation() -> None:
    sofia = Employee(
        identifier="S1",
        name="Sofia Martinez",
        allowed_services={ServiceType.LINEA_EPS},
        restrictions=[
            TimeRestriction(
                day_of_week=Weekday.TUESDAY,
                start_time=time(hour=15, minute=30),
                end_time=time(hour=23, minute=59),
                restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
            )
        ],
    )
    dataset = InputDataset(
        employees=[
            sofia,
            Employee(identifier="A1", name="Ana", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=2, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    alerts = ValidationEngine().validate(dataset, schedule)
    tuesday = date(2026, 3, 10)
    sofia_records = [
        item
        for item in schedule.assignments
        if item.current_date == tuesday and item.employee_name == "Sofia Martinez"
    ]
    assert sofia_records
    assert all(item.end_time <= time(hour=15, minute=30) for item in sofia_records)

    sofia_restriction_alerts = [
        item
        for item in alerts
        if item.code == "RESTRICTION_VIOLATION"
        and item.current_date == tuesday
        and item.employee_id == "S1"
    ]
    assert not sofia_restriction_alerts


def test_scheduler_respects_midday_time_window_block_and_skips_lunch() -> None:
    sofia = Employee(
        identifier="S1",
        name="Sofia Martinez",
        allowed_services={ServiceType.LINEA_EPS},
        restrictions=[
            TimeRestriction(
                day_of_week=Weekday.WEDNESDAY,
                start_time=time(hour=11, minute=30),
                end_time=time(hour=14, minute=30),
                restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
            )
        ],
    )
    dataset = InputDataset(
        employees=[sofia],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    alerts = ValidationEngine().validate(dataset, schedule)
    wednesday = date(2026, 3, 4)

    sofia_records = [
        item
        for item in schedule.assignments
        if item.current_date == wednesday and item.employee_id == "S1"
    ]
    assert sofia_records
    assert all(item.lunch_start is None and item.lunch_end is None for item in sofia_records)

    sofia_restriction_alerts = [
        item
        for item in alerts
        if item.code == "RESTRICTION_VIOLATION"
        and item.current_date == wednesday
        and item.employee_id == "S1"
    ]
    assert not sofia_restriction_alerts


def test_scheduler_extra_eps_lunch_avoids_gap_with_midday_restricted_employee() -> None:
    dataset = InputDataset(
        employees=[
            Employee(
                identifier="S1",
                name="Sofia Martinez",
                allowed_services={ServiceType.LINEA_EPS},
                restrictions=[
                    TimeRestriction(
                        day_of_week=Weekday.FRIDAY,
                        start_time=time(hour=11, minute=30),
                        end_time=time(hour=14, minute=30),
                        restriction_type=RestrictionType.TIME_WINDOW_BLOCK,
                    )
                ],
            ),
            Employee(identifier="E1", name="EPS 1", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="E2", name="EPS 2", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="E3", name="EPS 3", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="E4", name="EPS 4", allowed_services={ServiceType.LINEA_EPS, ServiceType.LINEA_POLIZAS}),
            Employee(identifier="P1", name="Pol 1", allowed_services={ServiceType.LINEA_POLIZAS}),
        ],
        services=[
            Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0),
            Service(name=ServiceType.LINEA_POLIZAS, min_weekday=2, min_saturday=0),
        ],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    alerts = ValidationEngine().validate(dataset, schedule)
    friday = date(2026, 3, 6)

    eps_assignments = [
        item for item in schedule.assignments if item.current_date == friday and item.service_name == ServiceType.LINEA_EPS
    ]
    assert len(eps_assignments) >= 4

    lunch_gap_alerts = [
        item
        for item in alerts
        if item.code == "LUNCH_COVERAGE_GAP"
        and item.current_date == friday
        and ServiceType.LINEA_EPS in item.message
    ]
    assert not lunch_gap_alerts


def test_scheduler_auto_extra_lunch_keeps_min_two_active_for_four_eps() -> None:
    dataset = InputDataset(
        employees=[
            Employee(identifier="E1", name="Emp 1", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E2", name="Emp 2", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E3", name="Emp 3", allowed_services={ServiceType.LINEA_EPS}),
            Employee(identifier="E4", name="Emp 4", allowed_services={ServiceType.LINEA_EPS}),
        ],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=3, min_saturday=0)],
        vacations=[],
        holidays=set(),
        legal_required_hours_override=175,
    )

    schedule = SchedulerEngine().build(dataset, 2026, 3)
    monday = date(2026, 3, 2)
    eps_assignments = [
        item
        for item in schedule.assignments
        if item.current_date == monday and item.service_name == ServiceType.LINEA_EPS
    ]

    assert len(eps_assignments) == 4
    assert any(item.source == "AUTO_EXTRA" for item in eps_assignments)

    check_times = [
        time(hour=12, minute=0),
        time(hour=12, minute=15),
        time(hour=12, minute=30),
        time(hour=12, minute=45),
        time(hour=13, minute=0),
        time(hour=13, minute=15),
        time(hour=13, minute=30),
        time(hour=13, minute=45),
    ]

    for check_time in check_times:
        active_count = _active_staff_count(eps_assignments, check_time)
        assert active_count >= 2, f"{check_time.strftime('%H:%M')}: cobertura insuficiente ({active_count})"



