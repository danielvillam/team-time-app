from __future__ import annotations

from datetime import date, datetime, time, timezone

import pandas as pd

from app.domain.enums import AlertSeverity, ServiceType
from app.domain.models import Alert, MonthlySchedule, ShiftAssignment
from app.services.audit_log import ChangeEntry
from app.services.exporter import ExcelExporter


def _export_schedule(
    output_path,
    schedule: MonthlySchedule,
    audit_entries: list[ChangeEntry] | None = None,
) -> None:
    exporter = ExcelExporter()
    exporter.export(schedule=schedule, target_path=output_path, audit_entries=audit_entries or [])


def _read_sheet(path, sheet_name: str) -> pd.DataFrame:
    return pd.read_excel(path, sheet_name=sheet_name)


def test_exporter_generates_expected_sheets_and_employee_columns(tmp_path) -> None:
    output_path = tmp_path / "salida.xlsx"
    schedule = MonthlySchedule(
        year=2026,
        month=4,
        assignments=[
            ShiftAssignment(
                current_date=date(2026, 4, 9),
                employee_id="E1",
                employee_name="Ana Lopez",
                service_name=ServiceType.LINEA_EPS,
                start_time=time(8, 0),
                end_time=time(17, 0),
                lunch_start=time(12, 0),
                lunch_end=time(12, 45),
                source="AUTO",
            )
        ],
        alerts=[
            Alert(
                severity=AlertSeverity.WARNING,
                code="TEST_WARNING",
                message="Alerta de prueba",
                current_date=date(2026, 4, 9),
                employee_id="E1",
            )
        ],
        fairness_hours_by_employee={"E1": 8.0},
        legal_required_hours=175.0,
    )

    audit_entries = [
        ChangeEntry(
            timestamp=datetime(2026, 4, 9, 12, 30, tzinfo=timezone.utc),
            user="LOCAL_USER",
            description="Cambio manual de prueba",
        )
    ]

    _export_schedule(output_path=output_path, schedule=schedule, audit_entries=audit_entries)

    workbook = pd.ExcelFile(output_path)
    assert set(workbook.sheet_names) == {"Resumen", "Turnos", "Alertas", "Auditoria"}

    turns_df = _read_sheet(output_path, "Turnos")
    assert "Empleado" in turns_df.columns
    assert "Auxiliar" not in turns_df.columns

    alerts_df = _read_sheet(output_path, "Alertas")
    assert "Empleado" in alerts_df.columns
    assert "Auxiliar" not in alerts_df.columns

    audit_df = _read_sheet(output_path, "Auditoria")
    assert audit_df.loc[0, "Timestamp"] == "2026-04-09T12:30:00Z"
    assert pd.isna(audit_df.loc[0, "Empleado"])
    assert audit_df.loc[0, "Resumen"] == "Cambio manual de prueba"
    assert audit_df.loc[0, "Descripcion_original"] == "Cambio manual de prueba"


def test_exporter_writes_default_audit_message_when_no_entries(tmp_path) -> None:
    output_path = tmp_path / "salida_sin_auditoria.xlsx"
    schedule = MonthlySchedule(year=2026, month=4)

    _export_schedule(output_path=output_path, schedule=schedule, audit_entries=[])

    audit_df = _read_sheet(output_path, "Auditoria")
    assert audit_df.loc[0, "Resumen"] == "Sin cambios manuales registrados."


def test_exporter_parses_legacy_audit_description_to_readable_columns(tmp_path) -> None:
    output_path = tmp_path / "salida_auditoria_legado.xlsx"
    schedule = MonthlySchedule(year=2026, month=4)

    audit_entries = [
        ChangeEntry(
            timestamp=datetime(2026, 4, 9, 15, 0, tzinfo=timezone.utc),
            user="LOCAL_USER",
            description="Ana Lopez 2026-04-09: ('Linea EPS', datetime.time(8, 0), datetime.time(17, 0)) -> ('WhatsApp', datetime.time(9, 0), datetime.time(18, 0))",
        )
    ]

    _export_schedule(output_path=output_path, schedule=schedule, audit_entries=audit_entries)

    audit_df = _read_sheet(output_path, "Auditoria")
    assert audit_df.loc[0, "Empleado"] == "Ana Lopez"
    assert audit_df.loc[0, "Fecha_turno"] == "2026-04-09"
    assert audit_df.loc[0, "Resumen"] == "Se modifico una asignacion manual."
    assert "Linea EPS" in str(audit_df.loc[0, "Antes"])
    assert "WhatsApp" in str(audit_df.loc[0, "Despues"])
