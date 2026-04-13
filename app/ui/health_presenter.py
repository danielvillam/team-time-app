from __future__ import annotations


class HealthPresenter:
    """Resuelve estado, texto y estilo visual del indicador de salud."""

    STATE_STABLE = "ESTABLE"
    STATE_WARNING = "ADVERTENCIA"
    STATE_CRITICAL = "CRITICO"
    STATE_ERROR = "ERROR"

    _STYLE_STABLE = "HealthStable.TLabel"
    _STYLE_WARNING = "HealthWarning.TLabel"
    _STYLE_CRITICAL = "HealthCritical.TLabel"
    _STYLE_PENDING = "HealthPending.TLabel"

    _FAIRNESS_GAP_WARNING_THRESHOLD = 20.0

    def evaluate(self, critical_count: int, warning_count: int, fairness_gap: float) -> tuple[str, str]:
        if critical_count > 0:
            return self.STATE_CRITICAL, ""
        if warning_count > 0:
            return self.STATE_WARNING, f" ({warning_count} alertas de advertencia)"
        if fairness_gap > self._FAIRNESS_GAP_WARNING_THRESHOLD:
            return self.STATE_WARNING, f" (brecha de horas {fairness_gap})"
        return self.STATE_STABLE, ""

    @staticmethod
    def style_for_state(state_text: str) -> str:
        if state_text == HealthPresenter.STATE_STABLE:
            return HealthPresenter._STYLE_STABLE
        if state_text == HealthPresenter.STATE_WARNING:
            return HealthPresenter._STYLE_WARNING
        if state_text in {HealthPresenter.STATE_CRITICAL, HealthPresenter.STATE_ERROR}:
            return HealthPresenter._STYLE_CRITICAL
        return HealthPresenter._STYLE_PENDING

    @staticmethod
    def build_label_text(state_text: str, detail: str = "") -> str:
        return f"Estado: {state_text}{detail}"
