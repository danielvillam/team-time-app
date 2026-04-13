from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time

from app.domain.enums import AlertSeverity, AvailabilityStatus, RestrictionType, ServiceType, Weekday


@dataclass(slots=True)
class Service:
    name: ServiceType
    min_weekday: int
    min_saturday: int
    can_be_empty_full_day: bool = False


@dataclass(slots=True)
class TimeRestriction:
    day_of_week: Weekday | None
    start_time: time
    end_time: time
    restriction_type: RestrictionType
    reason: str = ""


@dataclass(slots=True)
class Employee:
    identifier: str
    name: str
    active: bool = True
    allowed_services: set[ServiceType] = field(default_factory=set)
    restrictions: list[TimeRestriction] = field(default_factory=list)


@dataclass(slots=True)
class AvailabilityPeriod:
    employee_id: str
    start_date: date
    end_date: date
    status: AvailabilityStatus


@dataclass(slots=True)
class AvailabilityRecord:
    employee_id: str
    current_date: date
    status: AvailabilityStatus


@dataclass(slots=True)
class ShiftAssignment:
    current_date: date
    employee_id: str
    employee_name: str
    service_name: ServiceType
    start_time: time
    end_time: time
    lunch_start: time | None = None
    lunch_end: time | None = None
    absence_start: time | None = None
    absence_end: time | None = None
    source: str = "AUTO"


@dataclass(slots=True)
class Alert:
    severity: AlertSeverity
    code: str
    message: str
    current_date: date | None = None
    employee_id: str | None = None


@dataclass(slots=True)
class InputDataset:
    employees: list[Employee]
    services: list[Service]
    vacations: list[AvailabilityRecord]
    holidays: set[date]
    legal_required_hours_override: float | None = None
    saturday_min_employees_override: int | None = None
    saturday_max_employees_override: int | None = None
    raw_sheets: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class MonthlySchedule:
    year: int
    month: int
    assignments: list[ShiftAssignment] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)
    fairness_hours_by_employee: dict[str, float] = field(default_factory=dict)
    legal_required_hours: float = 0.0
    legal_required_hours_source: str = "EXCEL"


@dataclass(slots=True)
class AppState:
    dataset: InputDataset | None = None
    schedule: MonthlySchedule | None = None
    selected_year: int | None = None
    selected_month: int | None = None
