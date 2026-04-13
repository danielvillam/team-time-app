from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from app.domain.models import MonthlySchedule
from app.services.audit_log import AuditLog
from app.ui.main_window_controller import MainWindowController


@dataclass
class _Var:
    value: int

    def get(self) -> int:
        return self.value


class _Table:
    def set_rows(self, _rows: list[tuple[str, ...]]) -> None:
        return None


class _RulesPanel:
    @staticmethod
    def get_service_overrides() -> dict[str, object]:
        return {}


class _ViewMapper:
    @staticmethod
    def build_schedule_rows(_schedule: MonthlySchedule) -> list[tuple[str, ...]]:
        return []


class _Orchestrator:
    @staticmethod
    def generate_schedule(**_kwargs) -> MonthlySchedule:
        return MonthlySchedule(year=2026, month=4)

    @staticmethod
    def health_metrics(_schedule: MonthlySchedule) -> tuple[int, int, float]:
        return 0, 0, 0.0


class _Exporter:
    def __init__(self) -> None:
        self.last_audit_entries: list[Any] | None = None

    def export(self, _schedule: MonthlySchedule, _file_path: str, audit_entries=None) -> None:
        self.last_audit_entries = audit_entries


class _View:
    def __init__(self) -> None:
        self.audit = AuditLog()
        self.state_data = SimpleNamespace(
            dataset=object(),
            schedule=None,
            selected_year=None,
            selected_month=None,
        )
        self.year_var = _Var(2026)
        self.month_var = _Var(4)
        self.table = _Table()
        self.orchestrator = _Orchestrator()
        self.rules_panel = _RulesPanel()
        self.view_mapper = _ViewMapper()
        self.full_rows: list[tuple[str, ...]] = []
        self.exporter = _Exporter()

    def _load_filter_values(self, _rows: list[tuple[str, ...]]) -> None:
        return None

    def _refresh_table_with_filters(self) -> None:
        return None

    def _refresh_alerts_panel(self, _alerts: list[Any]) -> None:
        return None

    def _refresh_hours_panel(self, _schedule: MonthlySchedule) -> None:
        return None

    def _notify(self, _message: str, _level: str) -> None:
        return None

    def _update_health_indicator(self, **_kwargs: Any) -> None:
        return None

    def _sync_schedule_from_table(self) -> None:
        return None


def test_audit_log_clear_removes_entries() -> None:
    log = AuditLog()
    log.add("tester", "Cambio 1")
    log.add("tester", "Cambio 2")

    assert len(log.entries) == 2

    log.clear()

    assert log.entries == ()


def test_generate_schedule_resets_audit_and_export_does_not_carry_old_entries(monkeypatch) -> None:
    view = _View()
    controller = MainWindowController(view)

    # Simula cambios de una corrida previa.
    view.audit.add("tester", "Cambio previo")
    assert len(view.audit.entries) == 1

    # Al generar un nuevo cuadro, la auditoria debe reiniciarse.
    controller.generate_schedule()
    assert view.audit.entries == ()

    monkeypatch.setattr(
        "app.ui.main_window_controller.filedialog.asksaveasfilename",
        lambda **_kwargs: "salida.xlsx",
    )

    # Evita dependencias de revalidacion/diálogos en este test.
    controller.revalidate_current_schedule = lambda: []
    controller.confirm_export_with_alerts = lambda alerts: True

    controller.export_schedule()

    assert view.exporter.last_audit_entries == []
