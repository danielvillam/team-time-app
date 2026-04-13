"""Estrategia de almuerzo para asignacion de turnos."""

from __future__ import annotations

from datetime import date, time
from typing import TYPE_CHECKING

from app.domain.enums import RestrictionType, ServiceType
from app.utils.time_utils import minutes_between
from app.utils.weekdays import matches_weekday

if TYPE_CHECKING:
    from app.domain.models import ShiftAssignment, Employee
    from app.services.scheduler import SchedulerEngine


class LunchScheduler:
    """Responsable de asignar almuerzos a empleados en turno."""

    LUNCH_REQUIRED_MINUTES = 420
    DEFAULT_SHIFT = (time(hour=7, minute=0), time(hour=18, minute=0))
    DEFAULT_LUNCH_OPTIONS = [
        (time(hour=12, minute=0), time(hour=12, minute=45)),
        (time(hour=12, minute=15), time(hour=13, minute=0)),
        (time(hour=12, minute=30), time(hour=13, minute=15)),
        (time(hour=12, minute=45), time(hour=13, minute=30)),
    ]

    def __init__(self, engine: SchedulerEngine) -> None:
        self.engine = engine

    def build_service_lunch_plan(
        self,
        picked: list[Employee],
        current_date: date,
        shift_plan: dict[str, tuple[time, time]],
    ) -> dict[str, tuple[time | None, time | None]]:
        """Construye plan de almuerzo para empleados asignados a un servicio."""
        if not picked:
            return {}

        plan: dict[str, tuple[time | None, time | None]] = {}
        ordered = sorted(picked, key=lambda emp: emp.name)
        eligible_employees: list[Employee] = []

        for emp in ordered:
            if self._has_midday_time_block(emp, current_date):
                plan[emp.identifier] = (None, None)
                continue

            start_time, end_time = shift_plan.get(emp.identifier, self.DEFAULT_SHIFT)
            if minutes_between(start_time, end_time) < self.LUNCH_REQUIRED_MINUTES:
                plan[emp.identifier] = (None, None)
                continue

            eligible_employees.append(emp)

        if not eligible_employees:
            return plan

        candidate_slots = self._get_candidate_lunch_slots(len(eligible_employees))

        for idx, emp in enumerate(eligible_employees):
            start_time, end_time = shift_plan.get(emp.identifier, self.DEFAULT_SHIFT)
            lunch_start, lunch_end = candidate_slots[idx % len(candidate_slots)]

            if lunch_start < start_time or lunch_end > end_time:
                plan[emp.identifier] = (None, None)
            else:
                plan[emp.identifier] = (lunch_start, lunch_end)

        return plan

    def pick_lunch_range(
        self,
        emp: Employee,
        current_date: date,
        index: int,
        start_time: time,
        end_time: time,
        service_name: ServiceType | None = None,
        current_assignments: list[ShiftAssignment] | None = None,
        extra_assignments: list[ShiftAssignment] | None = None,
    ) -> tuple[time | None, time | None]:
        """Selecciona rango de almuerzo para un empleado individual."""
        if self.engine._pick_planned_absence_range(emp, current_date, start_time, end_time) != (None, None):
            return None, None
        if self._has_midday_time_block(emp, current_date):
            return None, None
        if end_time <= time(hour=12, minute=0):
            return None, None
        if minutes_between(start_time, end_time) < self.LUNCH_REQUIRED_MINUTES:
            return None, None

        options = self.DEFAULT_LUNCH_OPTIONS

        if service_name is not None and current_assignments is not None and extra_assignments is not None:
            return self.engine._pick_lunch_range_for_extra(
                service_name=service_name,
                start_time=start_time,
                end_time=end_time,
                default_options=options,
                current_assignments=current_assignments,
                extra_assignments=extra_assignments,
            )

        lunch_start, lunch_end = options[index % len(options)]

        if lunch_start < start_time:
            return None, None
        if lunch_end > end_time:
            return None, None
        return lunch_start, lunch_end

    def _has_midday_time_block(self, emp: Employee, current_date: date) -> bool:
        """Verifica si un empleado tiene bloqueo en horario de almuerzo."""
        midday_start = time(hour=11, minute=30)
        midday_end = time(hour=13, minute=30)
        for restriction in emp.restrictions:
            if restriction.restriction_type != RestrictionType.TIME_WINDOW_BLOCK:
                continue
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.start_time < midday_end and midday_start < restriction.end_time:
                return True
        return False

    def _get_candidate_lunch_slots(self, count: int) -> list[tuple[time, time]]:
        """Retorna slots de almuerzo segun cantidad de elegibles."""
        if count == 2:
            return [
                (time(hour=12, minute=0), time(hour=12, minute=45)),
                (time(hour=12, minute=45), time(hour=13, minute=30)),
            ]
        elif count == 3:
            return [
                (time(hour=12, minute=0), time(hour=12, minute=45)),
                (time(hour=12, minute=45), time(hour=13, minute=30)),
                (time(hour=13, minute=15), time(hour=14, minute=0)),
            ]
        else:
            return [
                (time(hour=12, minute=0), time(hour=12, minute=45)),
                (time(hour=12, minute=30), time(hour=13, minute=15)),
                (time(hour=13, minute=0), time(hour=13, minute=45)),
                (time(hour=13, minute=30), time(hour=14, minute=15)),
                (time(hour=14, minute=0), time(hour=14, minute=45)),
            ]
