"""Estrategia de seleccion y cobertura de empleados."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from app.domain.enums import DayType, ServiceType
from app.utils.text import normalize_ascii_key

if TYPE_CHECKING:
    from app.domain.models import Employee, Service, ShiftAssignment
    from app.services.scheduler import SchedulerEngine


class EmployeeSelector:
    """Responsable de seleccionar empleados para servicios con criterios de equidad y cobertura."""

    def __init__(self, engine: SchedulerEngine) -> None:
        self.engine = engine

    def pick_employees_for_service(
        self,
        available_employees: list[Employee],
        unassigned_ids: set[str],
        service_name: ServiceType,
        required: int,
        workload_minutes: dict[str, int],
        current_date: date,
        required_month_minutes: int,
    ) -> list[Employee]:
        """Selecciona empleados para cubrir un servicio especifico."""
        valid_candidates = []
        restricted_candidates = []
        target_service = normalize_ascii_key(service_name)

        for emp in available_employees:
            if emp.identifier not in unassigned_ids:
                continue
            if emp.allowed_services:
                normalized_allowed = {
                    normalize_ascii_key(item) for item in emp.allowed_services
                }
                if target_service not in normalized_allowed:
                    continue
            if self.engine._has_hard_time_window_restriction(emp, current_date):
                restricted_candidates.append(emp)
            else:
                valid_candidates.append(emp)

        valid_candidates.sort(
            key=lambda emp: (
                self._target_priority_key(workload_minutes.get(emp.identifier, 0), required_month_minutes),
                self.engine._service_risk_score(emp, current_date, required),
                emp.name,
            )
        )
        restricted_candidates.sort(
            key=lambda emp: (
                self._target_priority_key(workload_minutes.get(emp.identifier, 0), required_month_minutes),
                self.engine._service_risk_score(emp, current_date, required),
                emp.name,
            )
        )

        picked = valid_candidates[:required]
        if len(picked) < required:
            remaining = required - len(picked)
            picked.extend(restricted_candidates[:remaining])

        for emp in picked:
            unassigned_ids.discard(emp.identifier)
        return picked

    def pick_best_service_for_extra(
        self,
        emp: Employee,
        services_by_preference: list[Service],
    ) -> Service | None:
        """Selecciona mejor servicio para asignacion extra."""
        if not services_by_preference:
            return None

        normalized_allowed = {normalize_ascii_key(item) for item in emp.allowed_services}
        for service in services_by_preference:
            if not normalized_allowed:
                return service
            if normalize_ascii_key(service.name) in normalized_allowed:
                return service
        return None

    def filter_remaining_for_saturday_bounds(
        self,
        unassigned_ids: set[str],
        workload_minutes: dict[str, int],
        required_month_minutes: int,
        current_assignments: list[ShiftAssignment],
        day_type: DayType,
        saturday_min_employees: int | None,
        saturday_max_employees: int | None,
    ) -> list[str]:
        """Filtra empleados restantes segun limites de sabado."""
        remaining_ids = sorted(
            unassigned_ids,
            key=lambda emp_id: (
                self._target_priority_key(workload_minutes.get(emp_id, 0), required_month_minutes),
                emp_id,
            ),
        )

        if day_type == DayType.SATURDAY and saturday_min_employees is not None:
            current_total = len(current_assignments)
            if current_total >= saturday_min_employees:
                return []
            allowed_extra_slots = None
            if saturday_max_employees is not None:
                allowed_extra_slots = max(saturday_max_employees - current_total, 0)
            needed_slots = saturday_min_employees - current_total
            target_extra_slots = needed_slots if allowed_extra_slots is None else min(needed_slots, allowed_extra_slots)
            remaining_ids = remaining_ids[:target_extra_slots]

        return remaining_ids

    def _target_priority_key(self, current_minutes: int, required_month_minutes: int) -> tuple[int, int]:
        """Clave de prioridad para ordenar empleados por carga de trabajo."""
        if required_month_minutes <= 0:
            return 0, current_minutes
        if current_minutes < required_month_minutes:
            return 0, current_minutes
        return 1, current_minutes - required_month_minutes
