from __future__ import annotations


class StatusPresenter:
    """Resuelve estilos de estado para mensajes de la barra inferior."""

    _STYLE_BY_LEVEL = {
        "warning": "StatusWarning.TLabel",
        "error": "StatusError.TLabel",
    }
    _DEFAULT_STYLE = "StatusInfo.TLabel"

    @staticmethod
    def style_for_level(level: str) -> str:
        return StatusPresenter._STYLE_BY_LEVEL.get(level, StatusPresenter._DEFAULT_STYLE)
