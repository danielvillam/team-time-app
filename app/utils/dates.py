from __future__ import annotations

import calendar
from datetime import date

from app.domain.enums import DayType


WEEKDAY_NAMES_ES = {
    0: "Lunes",
    1: "Martes",
    2: "Miercoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sabado",
    6: "Domingo",
}

SATURDAY_WEEKDAY_INDEX = 5
SUNDAY_WEEKDAY_INDEX = 6


def month_dates(year: int, month: int) -> list[date]:
    _, total_days = calendar.monthrange(year, month)
    return [date(year, month, day) for day in range(1, total_days + 1)]


def classify_day(current_date: date, holidays: set[date] | None = None) -> DayType:
    holidays_set = holidays if holidays is not None else set()
    weekday_index = current_date.weekday()

    if current_date in holidays_set or weekday_index == SUNDAY_WEEKDAY_INDEX:
        return DayType.SUNDAY_OR_HOLIDAY
    if weekday_index == SATURDAY_WEEKDAY_INDEX:
        return DayType.SATURDAY
    return DayType.WEEKDAY


def weekday_name_es(current_date: date) -> str:
    return WEEKDAY_NAMES_ES.get(current_date.weekday(), "")
