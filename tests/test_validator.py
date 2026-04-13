from datetime import date, time

from app.domain.enums import AlertSeverity, AvailabilityStatus, ServiceType
from app.domain.models import (
    Alert,
    Employee,
    AvailabilityRecord,
    InputDataset,
    MonthlySchedule,
    Service,
    ShiftAssignment,
)
from app.services.validator import ValidationEngine


def _build_minimal_dataset() -> InputDataset:
    services = [
        Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=1, can_be_empty_full_day=False),
        Service(name=ServiceType.WHATSAPP, min_weekday=1, min_saturday=1, can_be_empty_full_day=False),
    ]
    employees = [
        Employee(identifier="A1", name="Ana"),
        Employee(identifier="A2", name="Bea"),
    ]
    return InputDataset(
        employees=employees,
        services=services,
        vacations=[],
        holidays=set(),
    )


def _append_assignment(
    schedule: MonthlySchedule,
    *,
    current_date: date,
    employee_id: str,
    employee_name: str,
    service_name: ServiceType,
    start_time_value: time,
    end_time_value: time,
    lunch_start: time | None,
    lunch_end: time | None,
) -> None:
    schedule.assignments.append(
        ShiftAssignment(
            current_date=current_date,
            employee_id=employee_id,
            employee_name=employee_name,
            service_name=service_name,
            start_time=start_time_value,
            end_time=end_time_value,
            lunch_start=lunch_start,
            lunch_end=lunch_end,
        )
    )


def test_validator_detects_service_without_coverage() -> None:
    dataset = _build_minimal_dataset()
    schedule = MonthlySchedule(year=2026, month=3)

    # Solo se cubre un servicio en un dia habil.
    _append_assignment(
        schedule,
        current_date=date(2026, 3, 2),
        employee_id="A1",
        employee_name="Ana",
        service_name=ServiceType.LINEA_EPS,
        start_time_value=time(hour=8, minute=0),
        end_time_value=time(hour=18, minute=0),
        lunch_start=time(hour=12, minute=0),
        lunch_end=time(hour=12, minute=45),
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    assert any(a.code == "SERVICE_WITHOUT_COVERAGE" for a in alerts)
    assert any(a.severity == AlertSeverity.CRITICAL for a in alerts)


def test_validator_flags_assignment_on_vacation() -> None:
    dataset = _build_minimal_dataset()
    dataset.vacations.append(
        AvailabilityRecord(
            employee_id="A1",
            current_date=date(2026, 3, 3),
            status=AvailabilityStatus.VACATION,
        )
    )

    schedule = MonthlySchedule(year=2026, month=3)
    _append_assignment(
        schedule,
        current_date=date(2026, 3, 3),
        employee_id="A1",
        employee_name="Ana",
        service_name=ServiceType.LINEA_EPS,
        start_time_value=time(hour=8, minute=0),
        end_time_value=time(hour=18, minute=0),
        lunch_start=time(hour=12, minute=0),
        lunch_end=time(hour=12, minute=45),
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    assert any(a.code == "ASSIGNED_ON_VACATION" for a in alerts)


def test_validator_deduplicates_alerts() -> None:
    dataset = _build_minimal_dataset()
    schedule = MonthlySchedule(year=2026, month=3)
    schedule.alerts.extend(
        [
            Alert(
                severity=AlertSeverity.CRITICAL,
                code="X",
                message="Duplicada",
                current_date=date(2026, 3, 4),
            ),
            Alert(
                severity=AlertSeverity.CRITICAL,
                code="X",
                message="Duplicada",
                current_date=date(2026, 3, 4),
            ),
        ]
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    duplicated = [a for a in alerts if a.code == "X" and a.message == "Duplicada"]
    assert len(duplicated) == 1


def test_validator_does_not_require_lunch_for_short_saturday_shift() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Ana")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=0, min_saturday=1, can_be_empty_full_day=False)],
        vacations=[],
        holidays=set(),
    )
    schedule = MonthlySchedule(year=2026, month=3)
    _append_assignment(
        schedule,
        current_date=date(2026, 3, 7),
        employee_id="A1",
        employee_name="Ana",
        service_name=ServiceType.LINEA_EPS,
        start_time_value=time(hour=7, minute=0),
        end_time_value=time(hour=13, minute=0),
        lunch_start=None,
        lunch_end=None,
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    codes = {item.code for item in alerts}
    assert "MISSING_LUNCH" not in codes
    assert "LUNCH_COVERAGE_GAP" not in codes


def test_validator_does_not_flag_lunch_outside_legacy_window() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Elizabeth Hurtado")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0, can_be_empty_full_day=False)],
        vacations=[],
        holidays=set(),
    )
    schedule = MonthlySchedule(year=2026, month=3)
    _append_assignment(
        schedule,
        current_date=date(2026, 3, 2),
        employee_id="A1",
        employee_name="Elizabeth Hurtado",
        service_name=ServiceType.LINEA_EPS,
        start_time_value=time(hour=8, minute=0),
        end_time_value=time(hour=18, minute=0),
        lunch_start=time(hour=13, minute=30),
        lunch_end=time(hour=14, minute=15),
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    codes = {item.code for item in alerts}
    assert "LUNCH_OUTSIDE_WINDOW" not in codes


def test_validator_detects_lunch_gap_in_extended_window() -> None:
    dataset = InputDataset(
        employees=[Employee(identifier="A1", name="Ana")],
        services=[Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0, can_be_empty_full_day=False)],
        vacations=[],
        holidays=set(),
    )
    schedule = MonthlySchedule(year=2026, month=3)
    _append_assignment(
        schedule,
        current_date=date(2026, 3, 2),
        employee_id="A1",
        employee_name="Ana",
        service_name=ServiceType.LINEA_EPS,
        start_time_value=time(hour=8, minute=0),
        end_time_value=time(hour=18, minute=0),
        lunch_start=time(hour=13, minute=30),
        lunch_end=time(hour=14, minute=15),
    )

    alerts = ValidationEngine().validate(dataset, schedule)
    assert any(
        item.code == "LUNCH_COVERAGE_GAP" and "13:30" in item.message
        for item in alerts
    )
