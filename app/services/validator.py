from __future__ import annotations

from collections import defaultdict
from datetime import date, time

from app.domain.enums import AlertSeverity, AvailabilityStatus, DayType, RestrictionType
from app.domain.models import Alert, InputDataset, MonthlySchedule
from app.utils.dates import classify_day, month_dates
from app.utils.time_utils import minutes_between, times_overlap
from app.utils.weekdays import matches_weekday


class ValidationEngine:
    """Motor de validacion de cobertura y restricciones duras."""

    LUNCH_REQUIRED_MINUTES = 420
    LUNCH_CHECK_TIMES = (
        time(hour=12, minute=0),
        time(hour=12, minute=15),
        time(hour=12, minute=30),
        time(hour=12, minute=45),
        time(hour=13, minute=0),
        time(hour=13, minute=15),
        time(hour=13, minute=30),
        time(hour=13, minute=45),
    )
    SATURDAY_CLOSE_TIME = time(hour=13, minute=0)
    WEEKDAY_CLOSE_TIME = time(hour=18, minute=0)

    def validate(self, dataset: InputDataset, schedule: MonthlySchedule) -> list[Alert]:
        alerts = list(schedule.alerts)
        assignments_by_day = self._group_assignments_by_day(schedule.assignments)

        vacation_set = {
            (item.employee_id.upper(), item.current_date)
            for item in dataset.vacations
            if item.status == AvailabilityStatus.VACATION
        }

        for current_date in month_dates(schedule.year, schedule.month):
            day_type = classify_day(current_date, dataset.holidays)
            if day_type == DayType.SUNDAY_OR_HOLIDAY:
                continue

            assignments = assignments_by_day.get(current_date, [])
            self._validate_service_coverage(dataset, current_date, day_type, assignments, alerts)
            self._validate_lunch_coverage(dataset, current_date, assignments, alerts)
            self._validate_close_coverage(dataset, current_date, day_type, assignments, alerts)
            self._validate_saturday_total_bounds(dataset, current_date, day_type, assignments, alerts)

        self._validate_restrictions_and_vacations(dataset, schedule, vacation_set, alerts)
        return self._deduplicate_alerts(alerts)

    def _validate_service_coverage(self, dataset, current_date, day_type, assignments, alerts) -> None:
        has_saturday_bounds = (
            dataset.saturday_min_employees_override is not None
            or dataset.saturday_max_employees_override is not None
        )
        count_by_service = defaultdict(int)
        for item in assignments:
            count_by_service[item.service_name] += 1

        for service in dataset.services:
            required = service.min_saturday if day_type == DayType.SATURDAY else service.min_weekday
            covered = count_by_service.get(service.name, 0)

            if day_type == DayType.SATURDAY and has_saturday_bounds:
                continue

            if required > 0 and covered == 0 and not service.can_be_empty_full_day:
                alerts.append(
                    Alert(
                        severity=AlertSeverity.CRITICAL,
                        code="SERVICE_WITHOUT_COVERAGE",
                        message=f"{current_date}: el servicio '{service.name}' quedo sin cobertura.",
                        current_date=current_date,
                    )
                )

            elif covered < required and not service.can_be_empty_full_day:
                alerts.append(
                    Alert(
                        severity=AlertSeverity.CRITICAL,
                        code="SERVICE_BELOW_MIN",
                        message=(
                            f"{current_date}: '{service.name}' por debajo del minimo "
                            f"({covered}/{required})."
                        ),
                        current_date=current_date,
                    )
                )

        if day_type == DayType.SATURDAY and not has_saturday_bounds:
            self._validate_saturday_specific_coverage(dataset, current_date, count_by_service, alerts)

    def _validate_saturday_specific_coverage(
        self,
        dataset,
        current_date: date,
        count_by_service: dict[str, int],
        alerts,
    ) -> None:
        lines_coverage = sum(
            count_by_service.get(service.name, 0)
            for service in dataset.services
            if "EPS" in service.name.upper() or "POLIZ" in service.name.upper()
        )
        whatsapp_coverage = sum(
            count_by_service.get(service.name, 0)
            for service in dataset.services
            if "WHATSAPP" in service.name.upper()
        )

        if lines_coverage < 2:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_LINES_UNDERSTAFFED",
                    message=f"{current_date}: sabado con menos de 2 empleados en lineas.",
                    current_date=current_date,
                )
            )
        if whatsapp_coverage < 1:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_WHATSAPP_UNDERSTAFFED",
                    message=f"{current_date}: sabado sin dotacion minima en WhatsApp.",
                    current_date=current_date,
                )
            )

    def _validate_lunch_coverage(self, dataset, current_date: date, assignments, alerts) -> None:
        assignments_by_service = self._group_assignments_by_service(assignments)

        for service in dataset.services:
            service_assignments = assignments_by_service.get(service.name, [])
            if not service_assignments:
                continue

            for item in service_assignments:
                if self._shift_duration_minutes(item.start_time, item.end_time) < self.LUNCH_REQUIRED_MINUTES:
                    continue

                if item.lunch_start is None or item.lunch_end is None:
                    alerts.append(
                        Alert(
                            severity=AlertSeverity.CRITICAL,
                            code="MISSING_LUNCH",
                            message=(
                                f"{current_date}: {item.employee_name} no tiene almuerzo "
                                f"asignado en '{service.name}'."
                            ),
                            current_date=current_date,
                            employee_id=item.employee_id,
                        )
                    )
                    continue

            check_times = [
                *self.LUNCH_CHECK_TIMES,
            ]
            for check_time in check_times:
                service_is_open = any(
                    item.start_time <= check_time < item.end_time
                    for item in service_assignments
                )
                if not service_is_open:
                    continue

                active_count = 0
                for item in service_assignments:
                    if item.absence_start and item.absence_end and item.absence_start <= check_time < item.absence_end:
                        continue
                    if item.lunch_start and item.lunch_end and item.lunch_start <= check_time < item.lunch_end:
                        continue
                    if item.start_time <= check_time < item.end_time:
                        active_count += 1

                if active_count == 0 and not service.can_be_empty_full_day:
                    alerts.append(
                        Alert(
                            severity=AlertSeverity.CRITICAL,
                            code="LUNCH_COVERAGE_GAP",
                            message=(
                                f"{current_date}: '{service.name}' queda descubierto "
                                f"durante almuerzo ({check_time.strftime('%H:%M')})."
                            ),
                            current_date=current_date,
                        )
                    )
                    break

    def _validate_close_coverage(self, dataset, current_date, day_type, assignments, alerts) -> None:
        close_time = self.SATURDAY_CLOSE_TIME if day_type == DayType.SATURDAY else self.WEEKDAY_CLOSE_TIME
        assignments_by_service = self._group_assignments_by_service(assignments)

        for service in dataset.services:
            if service.can_be_empty_full_day:
                continue
            service_assignments = assignments_by_service.get(service.name, [])
            still_open = any(
                item.start_time <= close_time <= item.end_time
                and not (
                    item.absence_start
                    and item.absence_end
                    and item.absence_start <= close_time < item.absence_end
                )
                for item in service_assignments
            )
            if not still_open:
                alerts.append(
                    Alert(
                        severity=AlertSeverity.CRITICAL,
                        code="SERVICE_CLOSE_GAP",
                        message=(
                            f"{current_date}: '{service.name}' sin cobertura al cierre "
                            f"({close_time.strftime('%H:%M')})."
                        ),
                        current_date=current_date,
                    )
                )

    def _validate_saturday_total_bounds(self, dataset, current_date, day_type, assignments, alerts) -> None:
        if day_type != DayType.SATURDAY:
            return

        min_total = dataset.saturday_min_employees_override
        max_total = dataset.saturday_max_employees_override
        if min_total is None and max_total is None:
            return

        total_employees = len({item.employee_id.upper() for item in assignments})
        if min_total is not None and total_employees < min_total:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_MIN_EMPLOYEES_NOT_MET",
                    message=(
                        f"{current_date}: sabado con solo {total_employees} empleados; "
                        f"se requieren al menos {min_total}."
                    ),
                    current_date=current_date,
                )
            )
        if max_total is not None and total_employees > max_total:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_MAX_EMPLOYEES_EXCEEDED",
                    message=(
                        f"{current_date}: sabado con {total_employees} empleados; "
                        f"el maximo permitido es {max_total}."
                    ),
                    current_date=current_date,
                )
            )

    @staticmethod
    def _group_assignments_by_day(assignments) -> dict[date, list]:
        by_day = defaultdict(list)
        for assignment in assignments:
            by_day[assignment.current_date].append(assignment)
        return by_day

    @staticmethod
    def _group_assignments_by_service(assignments) -> dict[str, list]:
        by_service = defaultdict(list)
        for assignment in assignments:
            by_service[assignment.service_name].append(assignment)
        return by_service

    def _validate_restrictions_and_vacations(self, dataset, schedule, vacation_set, alerts) -> None:
        by_id = {emp.identifier.upper(): emp for emp in dataset.employees}

        for item in schedule.assignments:
            key = (item.employee_id.upper(), item.current_date)
            if key in vacation_set:
                alerts.append(
                    Alert(
                        severity=AlertSeverity.CRITICAL,
                        code="ASSIGNED_ON_VACATION",
                        message=(
                            f"{item.current_date}: {item.employee_name} fue asignado "
                            "estando en vacaciones."
                        ),
                        current_date=item.current_date,
                        employee_id=item.employee_id,
                    )
                )

            emp = by_id.get(item.employee_id.upper())
            if emp is None:
                continue

            for restriction in emp.restrictions:
                if not matches_weekday(restriction.day_of_week, item.current_date.weekday()):
                    continue

                if restriction.restriction_type == RestrictionType.NO_SATURDAY and item.current_date.weekday() == 5:
                    alerts.append(
                        Alert(
                            severity=AlertSeverity.CRITICAL,
                            code="NO_SATURDAY_VIOLATION",
                            message=f"{item.current_date}: {item.employee_name} no debe trabajar sabados.",
                            current_date=item.current_date,
                            employee_id=item.employee_id,
                        )
                    )

                if restriction.restriction_type in {RestrictionType.TIME_WINDOW_BLOCK, RestrictionType.EARLY_LEAVE}:
                    if (
                        restriction.restriction_type == RestrictionType.TIME_WINDOW_BLOCK
                        and item.absence_start == restriction.start_time
                        and item.absence_end == restriction.end_time
                    ):
                        continue

                    overlap = times_overlap(
                        item.start_time,
                        item.end_time,
                        restriction.start_time,
                        restriction.end_time,
                    )
                    if overlap:
                        alerts.append(
                            Alert(
                                severity=AlertSeverity.CRITICAL,
                                code="RESTRICTION_VIOLATION",
                                message=(
                                    f"{item.current_date}: {item.employee_name} asignado en franja restringida "
                                    f"{restriction.start_time.strftime('%H:%M')}-"
                                    f"{restriction.end_time.strftime('%H:%M')}."
                                ),
                                current_date=item.current_date,
                                employee_id=item.employee_id,
                            )
                        )

    def _shift_duration_minutes(self, start: time, end: time) -> int:
        return minutes_between(start, end)

    def _deduplicate_alerts(self, alerts: list[Alert]) -> list[Alert]:
        seen: set[tuple[str, str, str, str]] = set()
        unique: list[Alert] = []
        for alert in alerts:
            key = (
                alert.severity.value,
                alert.code,
                alert.current_date.isoformat() if alert.current_date else "",
                alert.message,
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(alert)
        return unique
