from __future__ import annotations

import copy

from app.domain.enums import AlertSeverity
from app.domain.models import InputDataset, MonthlySchedule
from app.services.scheduler import SchedulerEngine
from app.services.validator import ValidationEngine


ServiceOverride = tuple[int, int, bool]


class ScheduleOrchestrator:
    """Orquesta la logica de negocio para generar y revalidar horarios."""

    def __init__(self, scheduler: SchedulerEngine, validator: ValidationEngine) -> None:
        self.scheduler = scheduler
        self.validator = validator

    def generate_schedule(
        self,
        dataset: InputDataset,
        year: int,
        month: int,
        service_overrides: dict[str, ServiceOverride],
    ) -> MonthlySchedule:
        generation_dataset = self.build_generation_dataset(dataset, service_overrides)
        schedule = self.scheduler.build(generation_dataset, year, month)
        schedule.alerts = self.validator.validate(generation_dataset, schedule)
        return schedule

    def revalidate_schedule(
        self,
        schedule: MonthlySchedule,
        dataset: InputDataset,
        service_overrides: dict[str, ServiceOverride],
    ) -> list:
        validation_dataset = self.build_generation_dataset(dataset, service_overrides)
        self.scheduler.recalculate_fairness_hours(schedule, dataset)
        latest_alerts = self.validator.validate(validation_dataset, schedule)
        schedule.alerts = latest_alerts
        return latest_alerts

    def build_generation_dataset(
        self,
        dataset: InputDataset,
        service_overrides: dict[str, ServiceOverride],
    ) -> InputDataset:
        generation_dataset = copy.deepcopy(dataset)
        for service in generation_dataset.services:
            if service.name not in service_overrides:
                continue
            min_weekday, min_saturday, can_be_empty = service_overrides[service.name]
            service.min_weekday = min_weekday
            service.min_saturday = min_saturday
            service.can_be_empty_full_day = can_be_empty
        return generation_dataset

    def health_metrics(self, schedule: MonthlySchedule) -> tuple[int, int, float]:
        alerts = schedule.alerts
        critical_count = self.count_alerts(alerts, AlertSeverity.CRITICAL)
        warning_count = self.count_alerts(alerts, AlertSeverity.WARNING)
        fairness_gap = self.calculate_fairness_gap(schedule)
        return critical_count, warning_count, fairness_gap

    @staticmethod
    def count_alerts(alerts, severity: AlertSeverity) -> int:
        return sum(1 for alert in alerts if alert.severity == severity)

    @staticmethod
    def calculate_fairness_gap(schedule: MonthlySchedule) -> float:
        fairness_values = list(schedule.fairness_hours_by_employee.values())
        if not fairness_values:
            return 0.0
        return round(max(fairness_values) - min(fairness_values), 2)
