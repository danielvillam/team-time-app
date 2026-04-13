from __future__ import annotations

from app.ui.view_mapper import ScheduleViewMapper


class FiltersPresenter:
    """Resuelve valores y filtrado para los controles de filtros de la tabla."""

    def __init__(self, view_mapper: ScheduleViewMapper) -> None:
        self.view_mapper = view_mapper

    @staticmethod
    def default_filter_value() -> str:
        return ScheduleViewMapper.ALL_FILTER

    @classmethod
    def _prepend_default(cls, values: list[str]) -> list[str]:
        return [cls.default_filter_value(), *values]

    def combo_values(self, rows: list[tuple[str, ...]]) -> tuple[list[str], list[str]]:
        dates, services = self.view_mapper.filter_options(rows)
        return self._prepend_default(dates), self._prepend_default(services)

    def empty_combo_values(self) -> tuple[list[str], list[str]]:
        default_value = self.default_filter_value()
        return [default_value], [default_value]

    def filtered_rows(
        self,
        rows: list[tuple[str, ...]],
        date_filter: str,
        service_filter: str,
    ) -> list[tuple[str, ...]]:
        return self.view_mapper.filter_rows(rows, date_filter, service_filter)
