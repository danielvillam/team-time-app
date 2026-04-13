"""Utilidades centralizadas para operaciones con tiempo."""

from __future__ import annotations

from datetime import time


__all__ = ("minutes_between", "times_overlap")


def _to_minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def minutes_between(start: time, end: time) -> int:
    """Calcula los minutos entre dos horas.
    
    Args:
        start: Hora de inicio
        end: Hora de fin
        
    Returns:
        Cantidad de minutos (negativo si end < start)
        
    Example:
        >>> minutes_between(time(9, 0), time(10, 30))
        90
    """
    return _to_minutes(end) - _to_minutes(start)


def times_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """Verifica si dos rangos de tiempo se superponen.
    
    Args:
        start_a, end_a: Primer rango
        start_b, end_b: Segundo rango
        
    Returns:
        True si hay solapamiento
        
    Example:
        >>> times_overlap(time(9, 0), time(10, 0), time(9, 30), time(11, 0))
        True
    """
    return start_a < end_b and start_b < end_a
