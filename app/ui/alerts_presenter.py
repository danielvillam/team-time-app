"""Presenter para gestión de alertas en la vista."""

from __future__ import annotations

from app.domain.models import Alert


class AlertsPresenter:
    """Resuelve el formato y presentación de alertas."""

    _NO_ALERTS_MESSAGE = "Sin alertas. Cobertura base generada."

    @staticmethod
    def format_alert_list(alerts: list[Alert]) -> list[str]:
        """Formatea una lista de alertas para mostrar en el panel.
        
        Args:
            alerts: Lista de alertas de dominio
            
        Returns:
            Lista de strings formateados como "[SEVERITY] message"
        """
        if not alerts:
            return [AlertsPresenter.no_alerts_message()]
        
        return [f"[{item.severity.value}] {item.message}" for item in alerts]

    @staticmethod
    def no_alerts_message() -> str:
        """Devuelve el mensaje cuando no hay alertas."""
        return AlertsPresenter._NO_ALERTS_MESSAGE
