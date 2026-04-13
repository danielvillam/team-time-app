from __future__ import annotations

from collections import defaultdict
from datetime import date, time
from statistics import median

from app.domain.enums import AlertSeverity, AvailabilityStatus, DayType, RestrictionType
from app.domain.models import Alert, InputDataset, MonthlySchedule, ShiftAssignment, Employee
from app.services.employee_selector import EmployeeSelector
from app.services.lunch_scheduler import LunchScheduler
from app.utils.dates import classify_day, month_dates
from app.utils.time_utils import minutes_between, times_overlap
from app.utils.weekdays import matches_weekday


class SchedulerEngine:
    """Generador automatico con prioridad de cobertura sobre equidad."""

    LUNCH_REQUIRED_MINUTES = 420

    def __init__(self) -> None:
        self._lunch_scheduler: LunchScheduler | None = None
        self._employee_selector: EmployeeSelector | None = None

    @property
    def lunch_scheduler(self) -> LunchScheduler:
        if self._lunch_scheduler is None:
            self._lunch_scheduler = LunchScheduler(self)
        return self._lunch_scheduler

    @property
    def employee_selector(self) -> EmployeeSelector:
        if self._employee_selector is None:
            self._employee_selector = EmployeeSelector(self)
        return self._employee_selector

    def build(self, dataset: InputDataset, year: int, month: int) -> MonthlySchedule:
        schedule = MonthlySchedule(year=year, month=month)
        workload_minutes: dict[str, int] = defaultdict(int)
        required_hours = dataset.legal_required_hours_override or 0.0
        required_month_minutes = int(required_hours * 60)
        schedule.legal_required_hours = required_hours
        schedule.legal_required_hours_source = "EXCEL"
        saturday_min_employees = dataset.saturday_min_employees_override
        saturday_max_employees = dataset.saturday_max_employees_override

        self._add_capacity_precheck_alert(
            dataset,
            schedule.alerts,
            saturday_min_employees=saturday_min_employees,
            saturday_max_employees=saturday_max_employees,
        )

        vacations = {
            (item.employee_id.upper(), item.current_date): item.status
            for item in dataset.vacations
        }

        for current_date in month_dates(year, month):
            day_type = classify_day(current_date, dataset.holidays)
            if day_type == DayType.SUNDAY_OR_HOLIDAY:
                continue

            day_assignments = self._build_day_assignments(
                dataset=dataset,
                current_date=current_date,
                day_type=day_type,
                vacations=vacations,
                workload_minutes=workload_minutes,
                alerts=schedule.alerts,
                required_month_minutes=required_month_minutes,
                saturday_min_employees=saturday_min_employees,
                saturday_max_employees=saturday_max_employees,
            )
            schedule.assignments.extend(day_assignments)

        active_employees = self._active_employees(dataset)
        active_employee_ids = sorted(employee.identifier for employee in active_employees)
        active_employee_names = {employee.identifier: employee.name for employee in active_employees}
        schedule.fairness_hours_by_employee = {
            emp_id: round(workload_minutes.get(emp_id, 0) / 60, 2)
            for emp_id in active_employee_ids
        }
        for emp_id, worked_hours in schedule.fairness_hours_by_employee.items():
            if worked_hours >= schedule.legal_required_hours:
                continue
            owed_hours = round(schedule.legal_required_hours - worked_hours, 2)
            schedule.alerts.append(
                Alert(
                    severity=AlertSeverity.WARNING,
                    code="LEGAL_HOURS_DEFICIT",
                    message=(
                        f"{active_employee_names.get(emp_id, emp_id)} ({emp_id}): "
                        f"horas programadas {worked_hours:.2f}, "
                        f"objetivo legal {schedule.legal_required_hours:.2f}, "
                        f"saldo pendiente {owed_hours:.2f}."
                    ),
                    employee_id=emp_id,
                )
            )
        return schedule

    def recalculate_fairness_hours(self, schedule: MonthlySchedule, dataset: InputDataset) -> None:
        """Recalcula fairness_hours_by_employee segun las asignaciones actuales.

        Actualiza schedule.fairness_hours_by_employee en el lugar.
        Es util cuando las asignaciones fueron editadas manualmente.
        """
        workload_minutes: dict[str, int] = defaultdict(int)

        for assignment in schedule.assignments:
            duration = minutes_between(assignment.start_time, assignment.end_time)
            lunch_minutes = (
                minutes_between(assignment.lunch_start, assignment.lunch_end)
                if assignment.lunch_start and assignment.lunch_end
                else 0
            )
            absence_minutes = (
                minutes_between(assignment.absence_start, assignment.absence_end)
                if assignment.absence_start and assignment.absence_end
                else 0
            )
            workload_minutes[assignment.employee_id] += max(duration - lunch_minutes - absence_minutes, 0)

        active_employees = self._active_employees(dataset)
        active_employee_ids = sorted(employee.identifier for employee in active_employees)
        schedule.fairness_hours_by_employee = {
            emp_id: round(workload_minutes.get(emp_id, 0) / 60, 2)
            for emp_id in active_employee_ids
        }

    def _add_capacity_precheck_alert(
        self,
        dataset: InputDataset,
        alerts: list[Alert],
        saturday_min_employees: int | None = None,
        saturday_max_employees: int | None = None,
    ) -> None:
        active_employees = [emp for emp in dataset.employees if emp.active]
        weekday_required = sum(
            service.min_weekday for service in dataset.services if not service.can_be_empty_full_day
        )
        saturday_required = sum(
            service.min_saturday for service in dataset.services if not service.can_be_empty_full_day
        )

        if weekday_required > len(active_employees):
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="BASE_CAPACITY_SHORTAGE_WEEKDAY",
                    message=(
                        "Capacidad base insuficiente L-V: la suma de minimos por servicio "
                        f"({weekday_required}) supera empleados activos ({len(active_employees)})."
                    ),
                )
            )

        saturday_pool = [emp for emp in active_employees if not self._is_blocked_on_saturday(emp)]
        if saturday_min_employees is not None and len(saturday_pool) < saturday_min_employees:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_MIN_EMPLOYEES_SHORTAGE",
                    message=(
                        "Sabados con dotacion insuficiente: el minimo configurado "
                        f"({saturday_min_employees}) supera empleados habilitados ({len(saturday_pool)})."
                    ),
                )
            )

        if saturday_max_employees is not None and saturday_required > saturday_max_employees:
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="SATURDAY_SERVICE_OVER_MAX",
                    message=(
                        "Sabados con exceso de cobertura base: la suma de minimos por servicio "
                        f"({saturday_required}) supera el maximo configurado ({saturday_max_employees})."
                    ),
                )
            )

        if saturday_required > len(saturday_pool):
            alerts.append(
                Alert(
                    severity=AlertSeverity.CRITICAL,
                    code="BASE_CAPACITY_SHORTAGE_SATURDAY",
                    message=(
                        "Capacidad base insuficiente sabado: la suma de minimos por servicio "
                        f"({saturday_required}) supera empleados habilitados ({len(saturday_pool)})."
                    ),
                )
            )

    def _build_day_assignments(
        self,
        dataset: InputDataset,
        current_date: date,
        day_type: DayType,
        vacations: dict[tuple[str, date], AvailabilityStatus],
        workload_minutes: dict[str, int],
        alerts: list[Alert],
        required_month_minutes: int,
        saturday_min_employees: int | None = None,
        saturday_max_employees: int | None = None,
    ) -> list[ShiftAssignment]:
        available_emp = []
        for emp in dataset.employees:
            if not emp.active:
                continue
            if day_type == DayType.SATURDAY and self._is_blocked_on_saturday(emp):
                continue
            status = vacations.get((emp.identifier.upper(), current_date), AvailabilityStatus.AVAILABLE)
            if status in {AvailabilityStatus.VACATION, AvailabilityStatus.OFF}:
                continue
            available_emp.append(emp)

        unassigned_ids = {emp.identifier for emp in available_emp}
        day_assignments: list[ShiftAssignment] = []
        saturday_total_limit = saturday_max_employees if day_type == DayType.SATURDAY else None
        saturday_total_assigned = 0

        services_to_assign = list(dataset.services)
        if day_type == DayType.SATURDAY and saturday_total_limit is not None:
            services_to_assign = sorted(
                services_to_assign,
                key=lambda service: (-service.min_saturday, service.name),
            )

        for service in services_to_assign:
            if saturday_total_limit is not None and saturday_total_assigned >= saturday_total_limit:
                break

            required = service.min_saturday if day_type == DayType.SATURDAY else service.min_weekday
            if required <= 0:
                continue

            if saturday_total_limit is not None and day_type == DayType.SATURDAY:
                required = min(required, saturday_total_limit - saturday_total_assigned)

            picked = self.employee_selector.pick_employees_for_service(
                available_employees=available_emp,
                unassigned_ids=unassigned_ids,
                service_name=service.name,
                required=required,
                workload_minutes=workload_minutes,
                current_date=current_date,
                required_month_minutes=required_month_minutes,
            )

            if len(picked) < required and not service.can_be_empty_full_day:
                alerts.append(
                    Alert(
                        severity=AlertSeverity.CRITICAL,
                        code="SERVICE_UNDERSTAFFED",
                        message=(
                            f"{current_date}: cobertura insuficiente en '{service.name}'. "
                            f"Requerido {required}, asignado {len(picked)}."
                        ),
                        current_date=current_date,
                    )
                )

            shift_plan = self._build_service_shift_plan(
                picked=picked,
                current_date=current_date,
                day_type=day_type,
                service_can_be_empty=service.can_be_empty_full_day,
                workload_minutes=workload_minutes,
            )
            lunch_plan = self.lunch_scheduler.build_service_lunch_plan(
                picked=picked,
                current_date=current_date,
                shift_plan=shift_plan,
            )

            for idx, emp in enumerate(picked):
                start_time, end_time = shift_plan.get(
                    emp.identifier,
                    self._pick_shift_range(day_type, idx),
                )
                lunch_start, lunch_end = lunch_plan.get(
                    emp.identifier,
                    self.lunch_scheduler.pick_lunch_range(emp, current_date, idx, start_time, end_time),
                )
                absence_start, absence_end = self._pick_planned_absence_range(
                    emp=emp,
                    current_date=current_date,
                    start_time=start_time,
                    end_time=end_time,
                )
                if absence_start and absence_end:
                    lunch_start, lunch_end = None, None
                assignment = ShiftAssignment(
                    current_date=current_date,
                    employee_id=emp.identifier,
                    employee_name=emp.name,
                    service_name=service.name,
                    start_time=start_time,
                    end_time=end_time,
                    lunch_start=lunch_start,
                    lunch_end=lunch_end,
                    absence_start=absence_start,
                    absence_end=absence_end,
                    source="AUTO",
                )
                day_assignments.append(assignment)
                duration = minutes_between(start_time, end_time)
                lunch_minutes = minutes_between(lunch_start, lunch_end) if lunch_start and lunch_end else 0
                absence_minutes = (
                    minutes_between(absence_start, absence_end)
                    if absence_start and absence_end
                    else 0
                )
                workload_minutes[emp.identifier] += max(duration - lunch_minutes - absence_minutes, 0)
                if saturday_total_limit is not None and day_type == DayType.SATURDAY:
                    saturday_total_assigned += 1

        extra_assignments = self._assign_remaining_employees(
            dataset=dataset,
            current_date=current_date,
            day_type=day_type,
            available_employees=available_emp,
            unassigned_ids=unassigned_ids,
            current_assignments=day_assignments,
            workload_minutes=workload_minutes,
            required_month_minutes=required_month_minutes,
            saturday_min_employees=saturday_min_employees,
            saturday_max_employees=saturday_max_employees,
        )
        day_assignments.extend(extra_assignments)

        return day_assignments

    def _assign_remaining_employees(
        self,
        dataset: InputDataset,
        current_date: date,
        day_type: DayType,
        available_employees: list[Employee],
        unassigned_ids: set[str],
        current_assignments: list[ShiftAssignment],
        workload_minutes: dict[str, int],
        required_month_minutes: int,
        saturday_min_employees: int | None = None,
        saturday_max_employees: int | None = None,
    ) -> list[ShiftAssignment]:
        if not unassigned_ids:
            return []

        by_service_count: dict[str, int] = defaultdict(int)
        for item in current_assignments:
            by_service_count[item.service_name] += 1

        services_by_preference = sorted(
            dataset.services,
            key=lambda service: (
                1 if service.can_be_empty_full_day else 0,
                -(service.min_weekday if day_type != DayType.SATURDAY else service.min_saturday),
                by_service_count.get(service.name, 0),
                service.name,
            ),
        )

        by_id = {emp.identifier: emp for emp in available_employees}
        remaining_ids = self.employee_selector.filter_remaining_for_saturday_bounds(
            unassigned_ids=unassigned_ids,
            workload_minutes=workload_minutes,
            required_month_minutes=required_month_minutes,
            current_assignments=current_assignments,
            day_type=day_type,
            saturday_min_employees=saturday_min_employees,
            saturday_max_employees=saturday_max_employees,
        )
        extra: list[ShiftAssignment] = []

        for idx, emp_id in enumerate(remaining_ids):
            emp = by_id.get(emp_id)
            if emp is None:
                continue
            if self._has_hard_time_window_restriction(emp, current_date):
                continue

            chosen_service = self.employee_selector.pick_best_service_for_extra(emp, services_by_preference)
            if chosen_service is None:
                continue

            start_time, end_time = self._pick_shift_range(day_type, idx)
            start_time, end_time = self._apply_emp_time_restrictions(
                emp=emp,
                current_date=current_date,
                start_time=start_time,
                end_time=end_time,
            )
            lunch_start, lunch_end = self.lunch_scheduler.pick_lunch_range(
                emp=emp,
                current_date=current_date,
                index=idx,
                start_time=start_time,
                end_time=end_time,
                service_name=chosen_service.name,
                current_assignments=current_assignments,
                extra_assignments=extra,
            )
            absence_start, absence_end = self._pick_planned_absence_range(
                emp=emp,
                current_date=current_date,
                start_time=start_time,
                end_time=end_time,
            )
            if absence_start and absence_end:
                lunch_start, lunch_end = None, None

            assignment = ShiftAssignment(
                current_date=current_date,
                employee_id=emp.identifier,
                employee_name=emp.name,
                service_name=chosen_service.name,
                start_time=start_time,
                end_time=end_time,
                lunch_start=lunch_start,
                lunch_end=lunch_end,
                absence_start=absence_start,
                absence_end=absence_end,
                source="AUTO_EXTRA",
            )
            extra.append(assignment)
            by_service_count[chosen_service.name] += 1
            duration = minutes_between(start_time, end_time)
            lunch_minutes = minutes_between(lunch_start, lunch_end) if lunch_start and lunch_end else 0
            absence_minutes = (
                minutes_between(absence_start, absence_end)
                if absence_start and absence_end
                else 0
            )
            workload_minutes[emp.identifier] += max(duration - lunch_minutes - absence_minutes, 0)

        return extra

    def _build_service_shift_plan(
        self,
        picked: list[Employee],
        current_date: date,
        day_type: DayType,
        service_can_be_empty: bool,
        workload_minutes: dict[str, int],
    ) -> dict[str, tuple[time, time]]:
        if not picked:
            return {}

        shift_plan: dict[str, tuple[time, time]] = {}
        if day_type == DayType.SATURDAY:
            for employee in picked:
                shift_plan[employee.identifier] = (time(hour=7, minute=0), time(hour=13, minute=0))
            return shift_plan

        workloads = [workload_minutes[employee.identifier] for employee in picked]
        pivot = median(workloads) if workloads else 0

        # Garantiza cierre de servicio con alguien que realmente pueda llegar al cierre.
        close_capable = [
            employee
            for employee in picked
            if self._is_available_at_time(employee, current_date, time(hour=18, minute=0))
            and self._can_cover_close_after_restrictions(employee, current_date)
        ]
        anchor_pool = close_capable if close_capable else picked
        anchor = min(anchor_pool, key=lambda employee: (workload_minutes[employee.identifier], employee.name))

        for employee in picked:
            if employee.identifier == anchor.identifier:
                start_time, end_time = time(hour=8, minute=0), time(hour=18, minute=0)
            else:
                current_load = workload_minutes[employee.identifier]
                if current_load <= pivot:
                    start_time, end_time = time(hour=7, minute=0), time(hour=18, minute=0)
                else:
                    start_time, end_time = time(hour=7, minute=0), time(hour=17, minute=0)

            start_time, end_time = self._apply_emp_time_restrictions(
                emp=employee,
                current_date=current_date,
                start_time=start_time,
                end_time=end_time,
            )

            # Evita cierre anticipado en servicios criticos.
            if (
                not service_can_be_empty
                and employee.identifier == anchor.identifier
                and end_time < time(hour=18, minute=0)
                and self._is_available_at_time(employee, current_date, time(hour=18, minute=0))
                and self._is_shift_range_allowed(
                    employee,
                    current_date,
                    start_time,
                    time(hour=18, minute=0),
                )
            ):
                end_time = time(hour=18, minute=0)

            shift_plan[employee.identifier] = (start_time, end_time)

        return shift_plan

    def _service_risk_score(self, emp: Employee, current_date: date, required: int) -> int:
        if required <= 2 and self._has_midday_time_block(emp, current_date):
            return 100
        return 0

    def _has_midday_time_block(self, emp: Employee, current_date: date) -> bool:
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

    def _has_hard_time_window_restriction(self, emp: Employee, current_date: date) -> bool:
        for restriction in emp.restrictions:
            if restriction.restriction_type != RestrictionType.TIME_WINDOW_BLOCK:
                continue
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.start_time <= time(hour=7, minute=0) and restriction.end_time >= time(hour=18, minute=0):
                return True
        return False

    def _is_available_at_time(self, emp: Employee, current_date: date, target_time: time) -> bool:
        for restriction in emp.restrictions:
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.restriction_type not in {RestrictionType.TIME_WINDOW_BLOCK, RestrictionType.EARLY_LEAVE}:
                continue
            if restriction.start_time <= target_time < restriction.end_time:
                return False
        return True

    def _apply_emp_time_restrictions(
        self,
        emp: Employee,
        current_date: date,
        start_time: time,
        end_time: time,
    ) -> tuple[time, time]:
        adjusted_start = start_time
        adjusted_end = end_time

        for restriction in emp.restrictions:
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.restriction_type not in {RestrictionType.TIME_WINDOW_BLOCK, RestrictionType.EARLY_LEAVE}:
                continue

            planned_absence = self._pick_planned_absence_range(
                emp=emp,
                current_date=current_date,
                start_time=adjusted_start,
                end_time=adjusted_end,
            )
            if (
                restriction.restriction_type == RestrictionType.TIME_WINDOW_BLOCK
                and planned_absence == (restriction.start_time, restriction.end_time)
            ):
                continue

            if restriction.start_time <= adjusted_start < restriction.end_time:
                adjusted_start = restriction.end_time

            if restriction.start_time < adjusted_end <= restriction.end_time:
                adjusted_end = restriction.start_time

            if adjusted_start < restriction.start_time < restriction.end_time < adjusted_end:
                left_minutes = minutes_between(adjusted_start, restriction.start_time)
                right_minutes = minutes_between(restriction.end_time, adjusted_end)
                if left_minutes >= right_minutes:
                    adjusted_end = restriction.start_time
                else:
                    adjusted_start = restriction.end_time

        if adjusted_end <= adjusted_start:
            return start_time, end_time
        return adjusted_start, adjusted_end

    def _pick_shift_range(
        self,
        day_type: DayType,
        index: int,
    ) -> tuple[time, time]:
        if day_type == DayType.SATURDAY:
            return time(hour=7, minute=0), time(hour=13, minute=0)

        if index % 2 == 0:
            return time(hour=7, minute=0), time(hour=17, minute=0)
        return time(hour=8, minute=0), time(hour=18, minute=0)

    def _pick_lunch_range_for_extra(
        self,
        service_name: str,
        start_time: time,
        end_time: time,
        default_options: list[tuple[time, time]],
        current_assignments: list[ShiftAssignment],
        extra_assignments: list[ShiftAssignment],
    ) -> tuple[time | None, time | None]:
        service_items = [
            item
            for item in [*current_assignments, *extra_assignments]
            if item.service_name == service_name
        ]

        candidate_options = [
            (time(hour=13, minute=15), time(hour=14, minute=0)),
            (time(hour=13, minute=0), time(hour=13, minute=45)),
            (time(hour=12, minute=45), time(hour=13, minute=30)),
            *default_options,
        ]

        valid_options = [
            (lunch_start, lunch_end)
            for lunch_start, lunch_end in candidate_options
            if lunch_start >= start_time and lunch_end <= end_time
        ]
        if not valid_options:
            return None, None

        check_times = [
            time(hour=12, minute=0),
            time(hour=12, minute=15),
            time(hour=12, minute=30),
            time(hour=12, minute=45),
            time(hour=13, minute=0),
            time(hour=13, minute=15),
            time(hour=13, minute=30),
            time(hour=13, minute=45),
        ]

        def active_count_with_candidate(check_time: time, candidate: tuple[time, time]) -> int:
            candidate_start, candidate_end = candidate
            active_count = 0

            for item in service_items:
                if item.absence_start and item.absence_end and item.absence_start <= check_time < item.absence_end:
                    continue
                if item.lunch_start and item.lunch_end and item.lunch_start <= check_time < item.lunch_end:
                    continue
                if item.start_time <= check_time < item.end_time:
                    active_count += 1

            if start_time <= check_time < end_time and not (candidate_start <= check_time < candidate_end):
                active_count += 1

            return active_count

        def candidate_score(candidate: tuple[time, time]) -> tuple[int, int, int]:
            counts = [active_count_with_candidate(check_time, candidate) for check_time in check_times]
            min_count = min(counts)
            min_count_occurrences = counts.count(min_count)
            # Maximize min coverage, then reduce duration at min coverage, then maximize total coverage.
            return (
                min_count,
                -min_count_occurrences,
                sum(counts),
            )

        best_candidate = max(valid_options, key=candidate_score)
        return best_candidate

    def _can_cover_close_after_restrictions(self, emp: Employee, current_date: date) -> bool:
        _, adjusted_end = self._apply_emp_time_restrictions(
            emp=emp,
            current_date=current_date,
            start_time=time(hour=8, minute=0),
            end_time=time(hour=18, minute=0),
        )
        return adjusted_end >= time(hour=18, minute=0)

    def _pick_planned_absence_range(
        self,
        emp: Employee,
        current_date: date,
        start_time: time,
        end_time: time,
    ) -> tuple[time | None, time | None]:
        for restriction in emp.restrictions:
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.restriction_type != RestrictionType.TIME_WINDOW_BLOCK:
                continue
            if restriction.start_time > start_time and restriction.end_time < end_time:
                return restriction.start_time, restriction.end_time
        return None, None

    def _is_blocked_on_saturday(self, emp: Employee) -> bool:
        return any(restriction.restriction_type == RestrictionType.NO_SATURDAY for restriction in emp.restrictions)

    def _active_employees(self, dataset: InputDataset) -> list[Employee]:
        return [employee for employee in dataset.employees if employee.active]

    def _is_shift_range_allowed(
        self,
        emp: Employee,
        current_date: date,
        start_time: time,
        end_time: time,
    ) -> bool:
        for restriction in emp.restrictions:
            if not matches_weekday(restriction.day_of_week, current_date.weekday()):
                continue
            if restriction.restriction_type not in {RestrictionType.TIME_WINDOW_BLOCK, RestrictionType.EARLY_LEAVE}:
                continue
            if times_overlap(start_time, end_time, restriction.start_time, restriction.end_time):
                return False
        return True
