from __future__ import annotations

from datetime import time

from app.domain.models import MonthlySchedule
from app.utils.dates import weekday_name_es


class ScheduleViewMapper:
    """Transforma datos de dominio a filas y filtros para la vista."""

    ALL_FILTER = "Todos"
    _ROW_DATE_IDX = 0
    _ROW_SERVICE_IDX = 3
    _LUNCH_SLOT_BY_RANGE = {
        "12:00-12:45": "1",
        "12:15-13:00": "2",
        "12:30-13:15": "3",
        "12:45-13:30": "4",
        "13:00-13:45": "5",
        "13:15-14:00": "6",
    }

    def build_schedule_rows(self, schedule: MonthlySchedule) -> list[tuple[str, ...]]:
        rows: list[tuple[str, ...]] = []
        for item in schedule.assignments:
            lunch = ""
            if item.lunch_start and item.lunch_end:
                lunch = f"{item.lunch_start.strftime('%H:%M')}-{item.lunch_end.strftime('%H:%M')}"
            absence = ""
            if item.absence_start and item.absence_end:
                absence = f"{item.absence_start.strftime('%H:%M')}-{item.absence_end.strftime('%H:%M')}"
            rows.append(
                (
                    item.current_date.isoformat(),
                    weekday_name_es(item.current_date),
                    item.employee_name,
                    item.service_name,
                    item.start_time.strftime("%H:%M"),
                    item.end_time.strftime("%H:%M"),
                    self._resolve_lunch_slot(item.lunch_start, item.lunch_end),
                    lunch,
                    absence,
                    item.source,
                )
            )
        return rows

    def filter_options(self, rows: list[tuple[str, ...]]) -> tuple[list[str], list[str]]:
        dates = sorted({row[self._ROW_DATE_IDX] for row in rows})
        services = sorted({row[self._ROW_SERVICE_IDX] for row in rows})
        return dates, services

    def filter_rows(
        self,
        rows: list[tuple[str, ...]],
        date_filter: str,
        service_filter: str,
    ) -> list[tuple[str, ...]]:
        active_date_filter = date_filter.strip() or self.ALL_FILTER
        active_service_filter = service_filter.strip() or self.ALL_FILTER

        visible = []
        for row in rows:
            if active_date_filter != self.ALL_FILTER and row[self._ROW_DATE_IDX] != active_date_filter:
                continue
            if active_service_filter != self.ALL_FILTER and row[self._ROW_SERVICE_IDX] != active_service_filter:
                continue
            visible.append(row)
        return visible

    @staticmethod
    def _resolve_lunch_slot(lunch_start: time | None, lunch_end: time | None) -> str:
        if lunch_start is None or lunch_end is None:
            return "-"
        key = f"{lunch_start.strftime('%H:%M')}-{lunch_end.strftime('%H:%M')}"
        return ScheduleViewMapper._LUNCH_SLOT_BY_RANGE.get(key, "-")
