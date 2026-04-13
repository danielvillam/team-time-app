from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Sequence

import pandas as pd
from openpyxl.styles import Font, PatternFill

from app.services.audit_log import ChangeEntry
from app.domain.models import MonthlySchedule
from app.utils.dates import weekday_name_es


class ExcelExporter:
    """Exporta resumen, turnos y alertas a Excel."""

    def export(
        self,
        schedule: MonthlySchedule,
        target_path: str | Path,
        audit_entries: Sequence[ChangeEntry] | None = None,
    ) -> None:
        target = Path(target_path)

        summary_df = self._build_summary_dataframe(schedule)
        turns_df = self._build_turns_dataframe(schedule)
        alerts_df = self._build_alerts_dataframe(schedule)
        audit_df = self._build_audit_dataframe(audit_entries or [])

        with pd.ExcelWriter(target, engine="openpyxl") as writer:
            summary_df.to_excel(writer, sheet_name="Resumen", index=False)
            turns_df.to_excel(writer, sheet_name="Turnos", index=False)
            alerts_df.to_excel(writer, sheet_name="Alertas", index=False)
            audit_df.to_excel(writer, sheet_name="Auditoria", index=False)

            wb = writer.book
            self._style_sheet(wb["Resumen"], header_color="1E3A8A")
            self._style_sheet(wb["Turnos"], header_color="0F766E")
            self._style_sheet(wb["Alertas"], header_color="9A3412")
            self._style_sheet(wb["Auditoria"], header_color="334155")
            self._highlight_alerts(wb["Alertas"])

    def _build_summary_dataframe(self, schedule: MonthlySchedule) -> pd.DataFrame:
        rows = [
            {"Metrica": "Año", "Valor": schedule.year},
            {"Metrica": "Mes", "Valor": schedule.month},
            {"Metrica": "Total asignaciones", "Valor": len(schedule.assignments)},
            {"Metrica": "Objetivo legal horas/empleado", "Valor": schedule.legal_required_hours},
            {"Metrica": "Alertas totales", "Valor": len(schedule.alerts)},
            {
                "Metrica": "Alertas criticas",
                "Valor": sum(1 for a in schedule.alerts if a.severity.value == "CRITICAL"),
            },
        ]

        names_by_id = {
            item.employee_id: item.employee_name
            for item in schedule.assignments
            if item.employee_name
        }

        for employee_id, hours in sorted(schedule.fairness_hours_by_employee.items()):
            employee_name = names_by_id.get(employee_id, employee_id)
            rows.append({"Metrica": f"Horas {employee_name}", "Valor": hours})

        return pd.DataFrame(rows)

    def _build_turns_dataframe(self, schedule: MonthlySchedule) -> pd.DataFrame:
        rows = []
        for item in schedule.assignments:
            lunch_text = ""
            if item.lunch_start and item.lunch_end:
                lunch_text = f"{item.lunch_start.strftime('%H:%M')} - {item.lunch_end.strftime('%H:%M')}"
            absence_text = ""
            if item.absence_start and item.absence_end:
                absence_text = f"{item.absence_start.strftime('%H:%M')} - {item.absence_end.strftime('%H:%M')}"
            rows.append(
                {
                    "Fecha": item.current_date.isoformat(),
                    "Dia": weekday_name_es(item.current_date),
                    "Empleado": item.employee_name,
                    "Servicio": item.service_name,
                    "Entrada": item.start_time.strftime("%H:%M"),
                    "Salida": item.end_time.strftime("%H:%M"),
                    "Almuerzo": lunch_text,
                    "Ausencia": absence_text,
                    "Origen": item.source,
                }
            )
        return pd.DataFrame(rows)

    def _build_alerts_dataframe(self, schedule: MonthlySchedule) -> pd.DataFrame:
        rows = []
        for alert in schedule.alerts:
            rows.append(
                {
                    "Severidad": alert.severity.value,
                    "Codigo": alert.code,
                    "Fecha": alert.current_date.isoformat() if alert.current_date else "",
                    "Empleado": alert.employee_id or "",
                    "Mensaje": alert.message,
                }
            )
        return pd.DataFrame(rows)

    def _build_audit_dataframe(self, entries: Sequence[ChangeEntry]) -> pd.DataFrame:
        rows = []
        for item in entries:
            parsed = self._parse_audit_description(item.description)
            rows.append(
                {
                    "Timestamp": self._format_timestamp(item.timestamp),
                    "Usuario": item.user,
                    "Empleado": parsed["employee"],
                    "Fecha_turno": parsed["shift_date"],
                    "Resumen": parsed["summary"],
                    "Antes": parsed["before"],
                    "Despues": parsed["after"],
                    "Descripcion_original": item.description,
                }
            )
        if not rows:
            rows.append(
                {
                    "Timestamp": "",
                    "Usuario": "",
                    "Empleado": "",
                    "Fecha_turno": "",
                    "Resumen": "Sin cambios manuales registrados.",
                    "Antes": "",
                    "Despues": "",
                    "Descripcion_original": "",
                }
            )
        return pd.DataFrame(rows)

    def _style_sheet(self, worksheet, header_color: str) -> None:
        fill = PatternFill(start_color=header_color, end_color=header_color, fill_type="solid")
        font = Font(color="FFFFFF", bold=True)

        for cell in worksheet[1]:
            cell.fill = fill
            cell.font = font

        for column in worksheet.columns:
            max_length = 0
            col_letter = column[0].column_letter
            for cell in column:
                value = "" if cell.value is None else str(cell.value)
                max_length = max(max_length, len(value))
            worksheet.column_dimensions[col_letter].width = min(max_length + 3, 60)

    def _highlight_alerts(self, worksheet) -> None:
        critical_fill = PatternFill(start_color="FECACA", end_color="FECACA", fill_type="solid")
        warning_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")

        for row in worksheet.iter_rows(min_row=2):
            severity = str(row[0].value or "").upper()
            fill = None
            if severity == "CRITICAL":
                fill = critical_fill
            elif severity == "WARNING":
                fill = warning_fill

            if fill:
                for cell in row:
                    cell.fill = fill

    def _format_timestamp(self, timestamp: datetime) -> str:
        if timestamp.tzinfo is None:
            return timestamp.isoformat(timespec="seconds")

        utc_value = timestamp.astimezone(timezone.utc)
        return utc_value.isoformat(timespec="seconds").replace("+00:00", "Z")

    def _parse_audit_description(self, description: str) -> dict[str, str]:
        parsed = {
            "employee": "",
            "shift_date": "",
            "summary": description,
            "before": "",
            "after": "",
        }

        head, sep, tail = description.partition(": ")
        if not sep or " -> " not in tail:
            return parsed

        before, _, after = tail.partition(" -> ")
        parsed["before"] = before.strip()
        parsed["after"] = after.strip()
        parsed["summary"] = "Se modifico una asignacion manual."

        match = re.match(r"^(?P<employee>.+?)\s+(?P<date>\d{4}-\d{2}-\d{2})$", head)
        if match:
            parsed["employee"] = match.group("employee").strip()
            parsed["shift_date"] = match.group("date")
        else:
            parsed["employee"] = head.strip()

        return parsed
