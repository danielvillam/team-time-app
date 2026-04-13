"""Utilidades para nombres de dias de la semana."""

from __future__ import annotations

from app.domain.enums import Weekday


__all__ = ("weekday_aliases", "parse_weekday_alias", "matches_weekday")


_WEEKDAY_ALIASES: dict[int, set[str]] = {
    0: {"LUNES", "MONDAY", "MON"},
    1: {"MARTES", "TUESDAY", "TUE"},
    2: {"MIERCOLES", "WEDNESDAY", "WED"},
    3: {"JUEVES", "THURSDAY", "THU"},
    4: {"VIERNES", "FRIDAY", "FRI"},
    5: {"SABADO", "SATURDAY", "SAT"},
    6: {"DOMINGO", "SUNDAY", "SUN"},
}


def _normalize_alias(value: str) -> str:
    return value.strip().upper()


def weekday_aliases(weekday: int) -> set[str]:
    """Retorna alias en ES/EN para un indice de dia (0=Lunes)."""
    aliases = _WEEKDAY_ALIASES.get(weekday)
    if aliases is None:
        return set()
    return set(aliases)


_ALIAS_TO_WEEKDAY: dict[str, Weekday] = {
    alias: Weekday(weekday)
    for weekday, aliases in _WEEKDAY_ALIASES.items()
    for alias in aliases
}


def parse_weekday_alias(value: str) -> Weekday | None:
    """Convierte alias de dia en enum Weekday; retorna None si viene vacio."""
    normalized = _normalize_alias(value)
    if not normalized:
        return None
    return _ALIAS_TO_WEEKDAY.get(normalized)


def matches_weekday(day_of_week: Weekday | str | None, weekday: int) -> bool:
    """Evalua si una restriccion aplica para el indice weekday (0=Lunes)."""
    if day_of_week is None:
        return True

    if isinstance(day_of_week, Weekday):
        return day_of_week.value == weekday

    normalized = _normalize_alias(str(day_of_week))
    if not normalized:
        return True

    aliases = weekday_aliases(weekday)
    return normalized in aliases
