from __future__ import annotations

import calendar
from tkinter import filedialog, messagebox
from typing import Any

from app.domain.models import Alert
from app.utils.errors import AppError


class MainWindowController:
    """Encapsula las acciones de alto nivel de la ventana principal."""

    _HEALTH_ERROR = "ERROR"
    _HEALTH_PENDING = "PENDIENTE"

    def __init__(self, view: Any) -> None:
        self.view = view

    def _set_health_error(self) -> None:
        self.view._set_health_state(self._HEALTH_ERROR)

    def _handle_exception(self, title: str, notify_message: str | None, exc: Exception) -> None:
        messagebox.showerror(title, str(exc))
        if notify_message is not None:
            self.view._notify(notify_message, "error")
        self._set_health_error()

    def load_excel(self) -> None:
        file_path = filedialog.askopenfilename(
            title="Selecciona el archivo Excel",
            filetypes=[("Excel", "*.xlsx *.xlsm *.xls")],
        )
        if not file_path:
            return

        try:
            dataset = self.view.loader.load(file_path)
            self.view.audit.clear()
            self.view.state_data.dataset = dataset
            self.view.file_var.set(file_path)
            self.view._notify(
                f"Archivo cargado: {len(dataset.employees)} empleados, {len(dataset.services)} servicios.",
                "info",
            )
            self.view.alerts_panel.set_alerts(["Archivo cargado correctamente."])
            self.view.hours_panel.clear()
            self.view._reset_filters()
            self.view._update_health_indicator(critical_count=0, warning_count=0, fairness_gap=0.0)
        except AppError as exc:
            self._handle_exception("Error de validacion", "Error al cargar archivo.", exc)
        except Exception as exc:
            self._handle_exception("Error inesperado", "Error inesperado al cargar archivo.", exc)

    def generate_schedule(self) -> None:
        if self.view.state_data.dataset is None:
            messagebox.showwarning("Falta informacion", "Primero debes cargar un archivo Excel.")
            return

        year = self.view.year_var.get()
        month = self.view.month_var.get()
        month_name = calendar.month_name[month]

        self.view.state_data.selected_year = year
        self.view.state_data.selected_month = month
        self.view.audit.clear()

        self.view.table.set_rows([])
        schedule = self.view.orchestrator.generate_schedule(
            dataset=self.view.state_data.dataset,
            year=year,
            month=month,
            service_overrides=self.view.rules_panel.get_service_overrides(),
        )
        alerts = schedule.alerts
        self.view.state_data.schedule = schedule

        rows = self.view.view_mapper.build_schedule_rows(schedule)
        self.view.full_rows = rows
        self.view._load_filter_values(rows)
        self.view._refresh_table_with_filters()

        self.view._refresh_alerts_panel(alerts)
        self.view._refresh_hours_panel(schedule)
        critical_count, warning_count, fairness_gap = self.view.orchestrator.health_metrics(schedule)
        self.view._notify(
            (
                f"Cuadro generado para {month_name} {year}. Asignaciones: {len(rows)} | "
                f"Criticas: {critical_count} | Brecha horas: {fairness_gap}"
            ),
            "info",
        )
        self.view._update_health_indicator(
            critical_count=critical_count,
            warning_count=warning_count,
            fairness_gap=fairness_gap,
        )

    def clear_view(self) -> None:
        self.view.audit.clear()
        self.view.table.clear()
        self.view.alerts_panel.clear()
        self.view.hours_panel.clear()
        self.view.full_rows = []
        self.view._reset_filters()
        self.view._notify("Vista limpiada. Puedes generar nuevamente.", "info")
        self.view._set_health_state(self._HEALTH_PENDING)

    def apply_changes(self) -> None:
        if self.view.state_data.schedule is None or self.view.state_data.dataset is None:
            messagebox.showwarning("Sin cuadro", "Primero debes generar un cuadro de turnos.")
            return

        try:
            self.view._sync_schedule_from_table()
            self.revalidate_current_schedule()
            critical_count, warning_count, fairness_gap = self.view.orchestrator.health_metrics(
                self.view.state_data.schedule
            )
            self.view._notify(
                f"Cambios aplicados. Brecha horas: {fairness_gap} | Criticas: {critical_count} | Warnings: {warning_count}",
                "info",
            )
            self.view._update_health_indicator(
                critical_count=critical_count,
                warning_count=warning_count,
                fairness_gap=fairness_gap,
            )
        except Exception as exc:
            self._handle_exception("Error al aplicar cambios", None, exc)

    def export_schedule(self) -> None:
        if self.view.state_data.schedule is None:
            messagebox.showwarning("Sin cuadro", "Primero debes generar un cuadro de turnos.")
            return

        file_path = filedialog.asksaveasfilename(
            title="Exportar cuadro de turnos",
            defaultextension=".xlsx",
            filetypes=[("Excel", "*.xlsx")],
        )
        if not file_path:
            return

        try:
            self.view._sync_schedule_from_table()
            if self.view.state_data.dataset is not None and self.view.state_data.schedule is not None:
                latest_alerts = self.revalidate_current_schedule()
                if not self.confirm_export_with_alerts(latest_alerts):
                    self.view._notify("Exportacion cancelada por conflictos criticos.", "warning")
                    return

            self.view.exporter.export(
                self.view.state_data.schedule,
                file_path,
                audit_entries=list(self.view.audit.entries),
            )
            self.view._notify(f"Exportado correctamente en: {file_path}", "info")
        except Exception as exc:
            self._handle_exception("Error al exportar", None, exc)

    def revalidate_current_schedule(self) -> list[Alert]:
        if self.view.state_data.schedule is None or self.view.state_data.dataset is None:
            return []

        latest_alerts = self.view.orchestrator.revalidate_schedule(
            schedule=self.view.state_data.schedule,
            dataset=self.view.state_data.dataset,
            service_overrides=self.view.rules_panel.get_service_overrides(),
        )
        self.view._refresh_hours_panel(self.view.state_data.schedule)
        self.view._refresh_alerts_panel(latest_alerts)
        return latest_alerts

    def confirm_export_with_alerts(self, alerts: list[Alert]) -> bool:
        self.view._refresh_alerts_panel(alerts)
        critical_count = self.view.orchestrator.count_alerts(alerts, "CRITICAL")
        if critical_count <= 0:
            return True

        return messagebox.askyesno(
            "Conflictos criticos detectados",
            (
                f"Se detectaron {critical_count} alertas criticas. "
                "Debes revisarlas antes de exportar.\n\n"
                "Deseas exportar de todas formas?"
            ),
        )
