from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RulesPanelState:
    visible: bool
    toggle_text: str
    notice: str


@dataclass(frozen=True)
class CompactLayoutState:
    compact: bool
    file_label_width: int
    generate_text: str
    apply_text: str
    export_text: str


class LayoutPresenter:
    """Calcula estados de layout para paneles y modo compacto."""

    COMPACT_BREAKPOINT = 1120
    _FILE_LABEL_WIDTH_COMPACT = 14
    _FILE_LABEL_WIDTH_REGULAR = 26
    _GENERATE_TEXT_COMPACT = "Generar"
    _GENERATE_TEXT_REGULAR = "Generar cuadro"
    _APPLY_TEXT_COMPACT = "Aplicar"
    _APPLY_TEXT_REGULAR = "Aplicar cambios"
    _EXPORT_TEXT_COMPACT = "Exportar"
    _EXPORT_TEXT_REGULAR = "Exportar a Excel"
    _RULES_TOGGLE_SHOW = "Mostrar reglas"
    _RULES_TOGGLE_HIDE = "Ocultar reglas"
    _RULES_NOTICE_HIDDEN = "Reglas ocultas para priorizar espacio de alertas."
    _RULES_NOTICE_VISIBLE = "Reglas visibles nuevamente."

    @staticmethod
    def toggle_rules_state(current_visible: bool) -> RulesPanelState:
        if current_visible:
            return RulesPanelState(
                visible=False,
                toggle_text=LayoutPresenter._RULES_TOGGLE_SHOW,
                notice=LayoutPresenter._RULES_NOTICE_HIDDEN,
            )
        return RulesPanelState(
            visible=True,
            toggle_text=LayoutPresenter._RULES_TOGGLE_HIDE,
            notice=LayoutPresenter._RULES_NOTICE_VISIBLE,
        )

    def compact_layout_state(self, width: int) -> CompactLayoutState:
        compact = width < self.COMPACT_BREAKPOINT
        if compact:
            return CompactLayoutState(
                compact=True,
                file_label_width=self._FILE_LABEL_WIDTH_COMPACT,
                generate_text=self._GENERATE_TEXT_COMPACT,
                apply_text=self._APPLY_TEXT_COMPACT,
                export_text=self._EXPORT_TEXT_COMPACT,
            )
        return CompactLayoutState(
            compact=False,
            file_label_width=self._FILE_LABEL_WIDTH_REGULAR,
            generate_text=self._GENERATE_TEXT_REGULAR,
            apply_text=self._APPLY_TEXT_REGULAR,
            export_text=self._EXPORT_TEXT_REGULAR,
        )
