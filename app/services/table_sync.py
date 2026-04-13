from __future__ import annotations

from datetime import datetime, time
from typing import TypeAlias

from app.domain.enums import ServiceType
from app.domain.models import MonthlySchedule
from app.services.audit_log import AuditLog
from app.utils.text import normalize_ascii_text


TableRow: TypeAlias = tuple[str, str, str, str, str, str, str, str, str, str]


class ScheduleTableSync:
    """Sincroniza ediciones de la tabla UI hacia el modelo de horario."""

    def sync_schedule_from_rows(
        self,
        schedule: MonthlySchedule,
        table_rows: list[TableRow],
        audit_log: AuditLog,
        user: str = "LOCAL_USER",
    ) -> None:
        assignments = schedule.assignments
        index = {
            (item.current_date.isoformat(), item.employee_name): item
            for item in assignments
        }

        for row in table_rows:
            (
                current_date,
                _day,
                employee_name,
                service_name,
                start_str,
                end_str,
                _lunch_slot,
                lunch_str,
                absence_str,
                source,
            ) = row
            item = index.get((current_date, employee_name))
            if item is None:
                continue

            new_start = self._parse_time(start_str)
            new_end = self._parse_time(end_str)
            lunch_start, lunch_end = self._parse_range(lunch_str)
            new_service = self._parse_service_type(service_name)

            before = (
                item.service_name,
                item.start_time,
                item.end_time,
                item.lunch_start,
                item.lunch_end,
                item.absence_start,
                item.absence_end,
                item.source,
            )

            item.service_name = new_service
            item.start_time = new_start
            item.end_time = new_end
            item.lunch_start = lunch_start
            item.lunch_end = lunch_end
            absence_start, absence_end = self._parse_range(absence_str)
            item.absence_start = absence_start
            item.absence_end = absence_end
            item.source = source or "MANUAL"

            after = (
                item.service_name,
                item.start_time,
                item.end_time,
                item.lunch_start,
                item.lunch_end,
                item.absence_start,
                item.absence_end,
                item.source,
            )
            if before != after:
                audit_log.add(
                    user=user,
                    description=f"{employee_name} {current_date}: {before} -> {after}",
                )

    @staticmethod
    def _parse_time(value: str) -> time:
        return datetime.strptime(value.strip(), "%H:%M").time()

    @classmethod
    def _parse_range(cls, value: str) -> tuple[time | None, time | None]:
        text = value.strip()
        if not text or "-" not in text:
            return None, None
        left, right = [part.strip() for part in text.split("-", maxsplit=1)]
        return cls._parse_time(left), cls._parse_time(right)

    @staticmethod
    def _parse_service_type(value: str) -> ServiceType:
        normalized = normalize_ascii_text(value).strip().lower()
        lookup = {
            "linea eps": ServiceType.LINEA_EPS,
            "linea polizas": ServiceType.LINEA_POLIZAS,
            "whatsapp": ServiceType.WHATSAPP,
            "correo/listado/reubicaciones": ServiceType.CORREO_LISTADO_REUBICACIONES,
        }
        if normalized not in lookup:
            raise ValueError(
                "Servicio invalido en edicion de tabla. "
                "Use Linea EPS, Linea Polizas, WhatsApp o Correo/Listado/Reubicaciones."
            )
        return lookup[normalized]
