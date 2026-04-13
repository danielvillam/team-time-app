from __future__ import annotations

from datetime import date
from datetime import time
from typing import TYPE_CHECKING, cast

from app.domain.enums import DayType, ServiceType
from app.domain.models import Employee, Service, ShiftAssignment
from app.services.employee_selector import EmployeeSelector

if TYPE_CHECKING:
    from app.services.scheduler import SchedulerEngine


def _build_selector(engine: _FakeEngine) -> EmployeeSelector:
    return EmployeeSelector(cast("SchedulerEngine", engine))


class _FakeEngine:
    def _has_hard_time_window_restriction(self, _emp: Employee, _current_date: date) -> bool:
        return False

    def _service_risk_score(self, _emp: Employee, _current_date: date, _required: int) -> int:
        return 0


class _FakeEngineWithRestrictions(_FakeEngine):
    def __init__(self, restricted_ids: set[str]) -> None:
        self._restricted_ids = restricted_ids

    def _has_hard_time_window_restriction(self, emp: Employee, _current_date: date) -> bool:
        return emp.identifier in self._restricted_ids


def test_pick_employees_for_service_handles_missing_workload_keys_and_prioritizes_under_target() -> None:
    selector = _build_selector(_FakeEngine())
    emp_a = Employee(identifier="A", name="Ana", allowed_services={ServiceType.LINEA_EPS})
    emp_b = Employee(identifier="B", name="Beto", allowed_services={ServiceType.LINEA_EPS})

    unassigned = {"A", "B"}
    # "A" no aparece en el diccionario: debe tratarse como 0 minutos.
    workload_minutes = {"B": 180}

    picked = selector.pick_employees_for_service(
        available_employees=[emp_a, emp_b],
        unassigned_ids=unassigned,
        service_name=ServiceType.LINEA_EPS,
        required=1,
        workload_minutes=workload_minutes,
        current_date=date(2026, 4, 9),
        required_month_minutes=600,
    )

    assert [emp.identifier for emp in picked] == ["A"]
    assert "A" not in unassigned
    assert "B" in unassigned


def test_pick_best_service_for_extra_respects_allowed_services() -> None:
    selector = _build_selector(_FakeEngine())
    emp = Employee(
        identifier="A1",
        name="Ana",
        allowed_services={ServiceType.WHATSAPP},
    )

    services_by_preference = [
        Service(name=ServiceType.LINEA_EPS, min_weekday=1, min_saturday=0),
        Service(name=ServiceType.WHATSAPP, min_weekday=1, min_saturday=0),
    ]

    chosen = selector.pick_best_service_for_extra(emp, services_by_preference)

    assert chosen is not None
    assert chosen.name == ServiceType.WHATSAPP


def test_filter_remaining_for_saturday_bounds_uses_min_max_and_missing_workload_keys() -> None:
    selector = _build_selector(_FakeEngine())
    sample_assignment = ShiftAssignment(
        current_date=date(2026, 4, 5),
        employee_id="X",
        employee_name="Ximena",
        service_name=ServiceType.LINEA_EPS,
        start_time=time(hour=8, minute=0),
        end_time=time(hour=17, minute=0),
    )

    remaining_ids = selector.filter_remaining_for_saturday_bounds(
        unassigned_ids={"A", "B", "C"},
        workload_minutes={"B": 120},
        required_month_minutes=600,
        current_assignments=[sample_assignment],
        day_type=DayType.SATURDAY,
        saturday_min_employees=2,
        saturday_max_employees=2,
    )

    # Ya hay 1 asignado, solo se permite agregar 1 extra por min/max.
    assert len(remaining_ids) == 1
    # El primero debe ser uno de los que no aparecen en workload (0 minutos).
    assert remaining_ids[0] in {"A", "C"}


def test_pick_employees_for_service_uses_restricted_only_when_valid_are_insufficient() -> None:
    selector = _build_selector(_FakeEngineWithRestrictions(restricted_ids={"R1"}))
    valid = Employee(identifier="V1", name="Valeria", allowed_services={ServiceType.LINEA_EPS})
    restricted = Employee(identifier="R1", name="Ramon", allowed_services={ServiceType.LINEA_EPS})

    picked = selector.pick_employees_for_service(
        available_employees=[restricted, valid],
        unassigned_ids={"V1", "R1"},
        service_name=ServiceType.LINEA_EPS,
        required=2,
        workload_minutes={"V1": 60, "R1": 30},
        current_date=date(2026, 4, 9),
        required_month_minutes=600,
    )

    assert [emp.identifier for emp in picked] == ["V1", "R1"]
