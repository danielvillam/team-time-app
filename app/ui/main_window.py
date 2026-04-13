from __future__ import annotations

import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk
from typing import cast

from app.config import DEFAULT_APP_RULES
from app.domain.models import Alert, AppState, MonthlySchedule
from app.services.audit_log import AuditLog
from app.services.excel_loader import ExcelLoader
from app.services.exporter import ExcelExporter
from app.services.schedule_orchestrator import ScheduleOrchestrator
from app.services.scheduler import SchedulerEngine
from app.services.table_sync import ScheduleTableSync, TableRow
from app.services.validator import ValidationEngine
from app.ui.alerts_presenter import AlertsPresenter
from app.ui.filters_presenter import FiltersPresenter
from app.ui.health_presenter import HealthPresenter
from app.ui.hours_presenter import HoursPresenter
from app.ui.layout_presenter import LayoutPresenter
from app.ui.pane_presenter import PanePresenter
from app.ui.status_presenter import StatusPresenter
from app.ui.theme import apply_theme
from app.ui.main_window_controller import MainWindowController
from app.ui.view_mapper import ScheduleViewMapper
from app.ui.widgets.alerts_panel import AlertsPanel
from app.ui.widgets.hours_panel import HoursPanel
from app.ui.widgets.rules_panel import RulesPanel
from app.ui.widgets.schedule_table import ScheduleTable


class MainWindow(tk.Tk):
    _LOCAL_USER = "LOCAL_USER"

    def __init__(self) -> None:
        super().__init__()

        self.title("Team time App - Generador de cuadros de turnos")
        apply_theme(self)
        self._configure_initial_window()
        self._configure_services()
        self._configure_view_state()
        self.controller = MainWindowController(self)

        self._build_layout()
        self.bind("<Configure>", self._on_window_resize)
        self.after(0, lambda: self._apply_compact_mode(self.winfo_width()))

    def _configure_services(self) -> None:
        self.state_data = AppState()
        self.loader = ExcelLoader()
        self.scheduler = SchedulerEngine()
        self.validator = ValidationEngine()
        self.orchestrator = ScheduleOrchestrator(self.scheduler, self.validator)
        self.table_sync = ScheduleTableSync()
        self.view_mapper = ScheduleViewMapper()
        self.filters_presenter = FiltersPresenter(self.view_mapper)
        self.health_presenter = HealthPresenter()
        self.alerts_presenter = AlertsPresenter()
        self.hours_presenter = HoursPresenter()
        self.layout_presenter = LayoutPresenter()
        self.pane_presenter = PanePresenter()
        self.status_presenter = StatusPresenter()
        self.exporter = ExcelExporter()
        self.audit = AuditLog()

    def _configure_view_state(self) -> None:
        default_filter_value = self.filters_presenter.default_filter_value()
        self.month_var = tk.IntVar(value=datetime.now().month)
        self.year_var = tk.IntVar(value=datetime.now().year)
        self.file_var = tk.StringVar(value="Sin archivo")
        self.health_var = tk.StringVar(value="Estado: PENDIENTE")
        self.filter_date_var = tk.StringVar(value=default_filter_value)
        self.filter_service_var = tk.StringVar(value=default_filter_value)
        self.full_rows: list[tuple[str, ...]] = []
        self.rules_visible = True
        self.rules_toggle_var = tk.StringVar(value="Ocultar reglas")
        self.compact_mode = False
        self._resize_job: str | None = None

    def _configure_initial_window(self) -> None:
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        width = min(1100, max(900, screen_width - 100))
        height = min(700, max(560, screen_height - 140))
        self.geometry(f"{width}x{height}")
        self.minsize(860, 520)

    def _build_layout(self) -> None:
        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=8)

        top_controls = ttk.Frame(top)
        top_controls.pack(fill="x")
        self._build_data_controls(top_controls)
        self._build_period_controls(top_controls)
        self._build_flow_controls(top_controls)
        self._build_health_row(top)

        self._build_content_pane()
        self._build_status_bar()

    def _build_data_controls(self, parent: ttk.Frame) -> None:
        self.data_group = ttk.LabelFrame(parent, text="Datos")
        self.data_group.pack(side="left", padx=(0, 8))
        self.load_button = ttk.Button(self.data_group, text="Cargar Excel", command=self._on_load_excel)
        self.load_button.pack(side="left", padx=8, pady=6)
        self.file_label = ttk.Label(self.data_group, textvariable=self.file_var, style="Muted.TLabel", width=26)
        self.file_label.pack(side="left", padx=(0, 8), pady=6)

    def _build_period_controls(self, parent: ttk.Frame) -> None:
        self.period_group = ttk.LabelFrame(parent, text="Periodo")
        self.period_group.pack(side="left", padx=(0, 8))

        ttk.Label(self.period_group, text="Mes").pack(side="left", padx=(8, 4), pady=6)
        month_combo = ttk.Combobox(
            self.period_group,
            state="readonly",
            values=cast(tuple[str, ...], tuple(range(1, 13))),
            width=5,
            textvariable=self.month_var,
        )
        month_combo.pack(side="left", pady=6)

        ttk.Label(self.period_group, text="Año").pack(side="left", padx=(12, 4), pady=6)
        year_combo = ttk.Combobox(
            self.period_group,
            state="readonly",
            values=cast(
                tuple[str, ...],
                tuple(range(datetime.now().year - 2, datetime.now().year + 5)),
            ),
            width=7,
            textvariable=self.year_var,
        )
        year_combo.pack(side="left", padx=(0, 8), pady=6)

    def _build_flow_controls(self, parent: ttk.Frame) -> None:
        self.action_group = ttk.LabelFrame(parent, text="Flujo")
        self.action_group.pack(side="left", padx=(0, 8))
        self.generate_button = ttk.Button(
            self.action_group,
            text="Generar cuadro",
            style="Primary.TButton",
            command=self._on_generate,
        )
        self.generate_button.pack(side="left", padx=(8, 6), pady=6)
        self.clear_button = ttk.Button(self.action_group, text="Limpiar", command=self._on_clear)
        self.clear_button.pack(side="left", padx=6, pady=6)
        self.apply_button = ttk.Button(self.action_group, text="Aplicar cambios", command=self._on_apply_changes)
        self.apply_button.pack(side="left", padx=6, pady=6)
        self.export_button = ttk.Button(self.action_group, text="Exportar a Excel", command=self._on_export)
        self.export_button.pack(side="left", padx=(6, 8), pady=6)

    def _build_health_row(self, parent: ttk.Frame) -> None:
        top_meta = ttk.Frame(parent)
        top_meta.pack(fill="x", pady=(4, 0))
        self.health_label = ttk.Label(top_meta, textvariable=self.health_var, style="HealthPending.TLabel")
        self.health_label.pack(side="left")

    def _build_content_pane(self) -> None:

        self.content_pane = ttk.Panedwindow(self, orient="horizontal")
        self.content_pane.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        left = ttk.Frame(self.content_pane)
        right = ttk.Frame(self.content_pane)
        self.content_pane.add(left, weight=4)
        self.content_pane.add(right, weight=3)
        self.after(120, self._set_initial_content_split)

        self._build_filter_bar(left)

        self.table = ScheduleTable(left)
        self.table.set_status_callback(self._notify)
        self.table.pack(fill="both", expand=True)

        self.rules_panel = RulesPanel(right, DEFAULT_APP_RULES)
        self.rules_panel.pack(fill="x", pady=(0, 6), expand=False)

        self.rules_toggle_button = ttk.Button(
            right,
            textvariable=self.rules_toggle_var,
            command=self._toggle_rules_panel,
        )
        self.rules_toggle_button.pack(fill="x", pady=(0, 6), expand=False)

        self.lunch_info_button = ttk.Button(
            right,
            text="Ver turnos de almuerzo",
            command=self._show_lunch_slots_info,
        )
        self.lunch_info_button.pack(fill="x", pady=(0, 6), expand=False)

        self.hours_panel = HoursPanel(right)
        self.hours_panel.pack(fill="x", pady=(0, 6), expand=False)

        self.alerts_panel = AlertsPanel(right)
        self.alerts_panel.pack(fill="both", expand=True, pady=(0, 0))

    def _build_status_bar(self) -> None:
        self.status_var = tk.StringVar(value="Listo.")
        self.status_label = ttk.Label(self, textvariable=self.status_var, anchor="w", style="StatusInfo.TLabel")
        self.status_label.pack(fill="x", padx=10, pady=(0, 6))

    def _on_load_excel(self) -> None:
        self.controller.load_excel()

    def _on_generate(self) -> None:
        self.controller.generate_schedule()

    def _on_clear(self) -> None:
        self.controller.clear_view()

    def _on_apply_changes(self) -> None:
        self.controller.apply_changes()

    def _on_export(self) -> None:
        self.controller.export_schedule()

    def _revalidate_current_schedule(self) -> list[Alert]:
        return self.controller.revalidate_current_schedule()

    def _confirm_export_with_alerts(self, alerts: list[Alert]) -> bool:
        return self.controller.confirm_export_with_alerts(alerts)

    def _refresh_alerts_panel(self, alerts: list[Alert]) -> None:
        formatted = self.alerts_presenter.format_alert_list(alerts)
        self.alerts_panel.set_alerts(formatted)

    def _refresh_hours_panel(self, schedule: MonthlySchedule | None) -> None:
        hours_data = self.hours_presenter.prepare_hours_data(schedule)
        if hours_data is None:
            self.hours_panel.clear()
            return
        self.hours_panel.set_data(
            hours_data.fairness_hours,
            hours_data.assignments,
            hours_data.legal_required_hours,
            hours_data.legal_required_hours_source,
        )

    def _sync_schedule_from_table(self) -> None:
        if self.state_data.schedule is None:
            return
        self.table_sync.sync_schedule_from_rows(
            schedule=self.state_data.schedule,
            table_rows=cast(list[TableRow], self.table.get_rows()),
            audit_log=self.audit,
            user=self._LOCAL_USER,
        )

    def _update_health_indicator(self, critical_count: int, warning_count: int, fairness_gap: float) -> None:
        state_text, detail = self.health_presenter.evaluate(
            critical_count=critical_count,
            warning_count=warning_count,
            fairness_gap=fairness_gap,
        )
        self._set_health_state(state_text, detail)

    def _set_health_state(self, state_text: str, detail: str = "") -> None:
        self.health_var.set(self.health_presenter.build_label_text(state_text, detail))
        self.health_label.configure(style=self.health_presenter.style_for_state(state_text))

    def _show_lunch_slots_info(self) -> None:
        messagebox.showinfo(
            "Turnos de almuerzo",
            (
                "1: 12:00 - 12:45\n"
                "2: 12:15 - 13:00\n"
                "3: 12:30 - 13:15\n"
                "4: 12:45 - 13:30\n"
                "5: 13:00 - 13:45\n"
                "6: 13:15 - 14:00\n"
                "-: Sin almuerzo (turno corto o bloque de restriccion)"
            ),
        )

    def _build_filter_bar(self, parent: ttk.Frame) -> None:
        default_filter_value = self.filters_presenter.default_filter_value()
        filter_frame = ttk.Frame(parent)
        filter_frame.pack(fill="x", pady=(0, 6))

        ttk.Label(filter_frame, text="Fecha").pack(side="left", padx=(0, 4))
        self.date_filter_combo = ttk.Combobox(
            filter_frame,
            state="readonly",
            width=14,
            textvariable=self.filter_date_var,
            values=[default_filter_value],
        )
        self.date_filter_combo.pack(side="left", padx=(0, 10))
        self.date_filter_combo.bind("<<ComboboxSelected>>", lambda _: self._refresh_table_with_filters())

        ttk.Label(filter_frame, text="Servicio").pack(side="left", padx=(0, 4))
        self.service_filter_combo = ttk.Combobox(
            filter_frame,
            state="readonly",
            width=28,
            textvariable=self.filter_service_var,
            values=[default_filter_value],
        )
        self.service_filter_combo.pack(side="left", padx=(0, 10))
        self.service_filter_combo.bind("<<ComboboxSelected>>", lambda _: self._refresh_table_with_filters())

        ttk.Button(filter_frame, text="Limpiar filtros", command=self._reset_filters).pack(side="left", padx=4)

    def _load_filter_values(self, rows: list[tuple[str, ...]]) -> None:
        date_values, service_values = self.filters_presenter.combo_values(rows)
        self.date_filter_combo.configure(values=date_values)
        self.service_filter_combo.configure(values=service_values)
        default_value = self.filters_presenter.default_filter_value()
        self.filter_date_var.set(default_value)
        self.filter_service_var.set(default_value)

    def _refresh_table_with_filters(self) -> None:
        visible = self.filters_presenter.filtered_rows(
            rows=self.full_rows,
            date_filter=self.filter_date_var.get(),
            service_filter=self.filter_service_var.get(),
        )

        self.table.set_rows(visible)
        self._notify(f"Mostrando {len(visible)} filas filtradas de {len(self.full_rows)}.", "info")

    def _reset_filters(self) -> None:
        default_value = self.filters_presenter.default_filter_value()
        self.filter_date_var.set(default_value)
        self.filter_service_var.set(default_value)
        if hasattr(self, "date_filter_combo") and hasattr(self, "service_filter_combo"):
            if self.full_rows:
                date_values, service_values = self.filters_presenter.combo_values(self.full_rows)
                self.date_filter_combo.configure(values=date_values)
                self.service_filter_combo.configure(values=service_values)
                self._refresh_table_with_filters()
                return
            date_values, service_values = self.filters_presenter.empty_combo_values()
            self.date_filter_combo.configure(values=date_values)
            self.service_filter_combo.configure(values=service_values)

    def _notify(self, message: str, level: str = "info") -> None:
        self.status_var.set(message)
        self.status_label.configure(style=self.status_presenter.style_for_level(level))

    def _toggle_rules_panel(self) -> None:
        next_state = self.layout_presenter.toggle_rules_state(self.rules_visible)
        if not next_state.visible:
            self.rules_panel.pack_forget()
        else:
            self.rules_panel.pack(fill="x", pady=(0, 6), expand=False, before=self.rules_toggle_button)
        self.rules_toggle_var.set(next_state.toggle_text)
        self.rules_visible = next_state.visible
        self._notify(next_state.notice, "info")

    def _set_initial_content_split(self) -> None:
        if not hasattr(self, "content_pane"):
            return

        target = self.pane_presenter.initial_split_target(
            content_width=self.content_pane.winfo_width(),
            window_width=self.winfo_width(),
        )
        if target is None:
            return

        try:
            self.content_pane.sashpos(0, target)
        except tk.TclError:
            return

    def _on_window_resize(self, event: tk.Event) -> None:
        if not self.pane_presenter.should_handle_resize(event.widget is self):
            return
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(
            self.pane_presenter.resize_debounce_ms(),
            lambda: self._apply_compact_mode(event.width),
        )

    def _apply_compact_mode(self, width: int) -> None:
        layout_state = self.layout_presenter.compact_layout_state(width)
        if layout_state.compact == self.compact_mode:
            return

        self.compact_mode = layout_state.compact
        self.file_label.configure(width=layout_state.file_label_width)
        self.generate_button.configure(text=layout_state.generate_text)
        self.apply_button.configure(text=layout_state.apply_text)
        self.export_button.configure(text=layout_state.export_text)
