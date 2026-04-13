from __future__ import annotations

from datetime import date, time

import pytest

from app.domain.enums import ServiceType
from app.domain.models import MonthlySchedule, ShiftAssignment
from app.services.audit_log import AuditLog
from app.services.table_sync import ScheduleTableSync, TableRow


def _base_schedule() -> MonthlySchedule:
    return MonthlySchedule(
        year=2026,
        month=4,
        assignments=[
            ShiftAssignment(
                current_date=date(2026, 4, 10),
                employee_id="E1",
                employee_name="Ana Lopez",
                service_name=ServiceType.LINEA_EPS,
                start_time=time(8, 0),
                end_time=time(17, 0),
                source="AUTO",
            )
        ],
    )


def _build_row(
    *,
    service_name: str,
    lunch_range: str = "",
    absence_range: str = "",
    source: str = "MANUAL",
) -> TableRow:
    return (
        "2026-04-10",
        "Viernes",
        "Ana Lopez",
        service_name,
        "08:00",
        "17:00",
        "-",
        lunch_range,
        absence_range,
        source,
    )


def test_table_sync_updates_service_as_enum() -> None:
    schedule = _base_schedule()
    table_rows: list[TableRow] = [_build_row(service_name="WhatsApp")]

    sync = ScheduleTableSync()
    audit = AuditLog()
    sync.sync_schedule_from_rows(schedule=schedule, table_rows=table_rows, audit_log=audit, user="tester")

    updated = schedule.assignments[0]
    assert updated.service_name == ServiceType.WHATSAPP
    assert len(audit.entries) == 1


def test_table_sync_records_audit_when_only_absence_changes() -> None:
    schedule = _base_schedule()
    table_rows: list[TableRow] = [_build_row(service_name="Linea EPS", absence_range="11:30-12:30")]

    sync = ScheduleTableSync()
    audit = AuditLog()
    sync.sync_schedule_from_rows(schedule=schedule, table_rows=table_rows, audit_log=audit, user="tester")

    updated = schedule.assignments[0]
    assert updated.absence_start == time(11, 30)
    assert updated.absence_end == time(12, 30)
    assert len(audit.entries) == 1


def test_table_sync_rejects_invalid_service_name() -> None:
    schedule = _base_schedule()
    table_rows: list[TableRow] = [_build_row(service_name="Servicio Fantasma")]

    sync = ScheduleTableSync()
    audit = AuditLog()

    with pytest.raises(ValueError, match="Servicio invalido"):
        sync.sync_schedule_from_rows(schedule=schedule, table_rows=table_rows, audit_log=audit, user="tester")
