from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time


__all__ = ("CoverageRule", "AppRules", "DEFAULT_APP_RULES")


@dataclass(slots=True)
class CoverageRule:
    service_name: str
    min_weekday: int
    min_saturday: int
    can_be_empty_full_day: bool = False


def _default_services() -> list[CoverageRule]:
    return [
        CoverageRule("Linea EPS", min_weekday=3, min_saturday=1),
        CoverageRule("Linea Polizas", min_weekday=2, min_saturday=1),
        CoverageRule("WhatsApp", min_weekday=2, min_saturday=1),
        CoverageRule(
            "Correo/Listado/Reubicaciones",
            min_weekday=1,
            min_saturday=1,
            can_be_empty_full_day=True,
        ),
    ]


@dataclass(slots=True)
class AppRules:
    lunch_duration_minutes: int = 45
    lunch_window_start: time = time(hour=12, minute=0)
    lunch_window_end: time = time(hour=14, minute=0)
    saturday_start: time = time(hour=7, minute=0)
    saturday_end: time = time(hour=13, minute=0)
    default_services: list[CoverageRule] = field(default_factory=_default_services)


DEFAULT_APP_RULES = AppRules()
