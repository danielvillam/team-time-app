from __future__ import annotations

from enum import Enum, IntEnum, StrEnum


class DayType(str, Enum):
    WEEKDAY = "WEEKDAY"
    SATURDAY = "SATURDAY"
    SUNDAY_OR_HOLIDAY = "SUNDAY_OR_HOLIDAY"


class RestrictionType(str, Enum):
    NO_SATURDAY = "NO_SATURDAY"
    TIME_WINDOW_BLOCK = "TIME_WINDOW_BLOCK"
    EARLY_LEAVE = "EARLY_LEAVE"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    VACATION = "VACATION"
    OFF = "OFF"


class AlertSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class ServiceType(StrEnum):
    LINEA_EPS = "Linea EPS"
    LINEA_POLIZAS = "Linea Polizas"
    WHATSAPP = "WhatsApp"
    CORREO_LISTADO_REUBICACIONES = "Correo/Listado/Reubicaciones"


class Weekday(IntEnum):
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6
