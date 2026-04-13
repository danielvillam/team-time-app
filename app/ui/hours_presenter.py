"""Presenter para gestión de datos de horas en la vista."""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import MonthlySchedule, ShiftAssignment


class HoursPresenter:
    """Resuelve la preparación de datos de horas para la vista."""

    @staticmethod
    def prepare_hours_data(schedule: MonthlySchedule | None) -> HoursData | None:
        """Prepara los datos de horas de un programa para presentación.
        
        Args:
            schedule: Programa mensual o None
            
        Returns:
            HoursData con los datos formateados, o None si no hay programa
        """
        if schedule is None:
            return None
        
        return HoursData(
            fairness_hours=schedule.fairness_hours_by_employee,
            assignments=schedule.assignments,
            legal_required_hours=schedule.legal_required_hours,
            legal_required_hours_source=schedule.legal_required_hours_source,
        )


@dataclass
class HoursData:
    """Contenedor de datos de horas para presentación."""

    fairness_hours: dict[str, float]
    assignments: list[ShiftAssignment]
    legal_required_hours: float
    legal_required_hours_source: str
