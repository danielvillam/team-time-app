from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk


class AlertsPanel(ttk.Frame):
    FILTER_ALL = "Todas"
    SEVERITY_CRITICAL = "CRITICAL"
    SEVERITY_WARNING = "WARNING"
    SEVERITY_INFO = "INFO"
    _ALERT_PREFIX_PATTERN = re.compile(r"^\[(CRITICAL|WARNING|INFO)\]\s*(.*)$", re.IGNORECASE)

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)

        self._all_alerts: list[tuple[str, str]] = []
        self.filter_var = tk.StringVar(value=self.FILTER_ALL)

        header = ttk.Frame(self)
        header.pack(fill="x", padx=6, pady=(4, 2))

        ttk.Label(header, text="Alertas y validaciones", style="SectionTitle.TLabel").pack(side="left")

        ttk.Label(header, text="Filtro", style="Muted.TLabel").pack(side="left", padx=(10, 4))
        self.filter_combo = ttk.Combobox(
            header,
            state="readonly",
            width=12,
            textvariable=self.filter_var,
            values=[self.FILTER_ALL, self.SEVERITY_CRITICAL, self.SEVERITY_WARNING, self.SEVERITY_INFO],
        )
        self.filter_combo.pack(side="left")
        self.filter_combo.bind("<<ComboboxSelected>>", self._on_filter_change)

        self.summary_var = tk.StringVar(value="Criticas: 0 | Advertencias: 0")
        ttk.Label(self, textvariable=self.summary_var, style="Muted.TLabel").pack(anchor="w", padx=6, pady=(0, 4))

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        columns = ("severity", "message")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        self.tree.heading("severity", text="Sev")
        self.tree.heading("message", text="Detalle")
        self.tree.column("severity", width=80, anchor="center")
        self.tree.column("message", width=700, anchor="w")

        self.tree.tag_configure("critical", foreground="#991B1B")
        self.tree.tag_configure("warning", foreground="#92400E")
        self.tree.tag_configure("info", foreground="#1F2937")

        scroll_y = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

    def set_alerts(self, alerts: list[str]) -> None:
        self._all_alerts = []
        critical = 0
        warning = 0

        for alert in alerts:
            severity, cleaned_message = self._parse_alert(alert)

            if severity == self.SEVERITY_CRITICAL:
                critical += 1
            elif severity == self.SEVERITY_WARNING:
                warning += 1
            
            self._all_alerts.append((severity, cleaned_message))

        self.filter_var.set(self.FILTER_ALL)
        self.summary_var.set(f"Criticas: {critical} | Advertencias: {warning}")
        self._render_rows()

    def clear(self) -> None:
        self._all_alerts = []
        self.filter_var.set(self.FILTER_ALL)
        self._clear_rows()
        self.summary_var.set("Criticas: 0 | Advertencias: 0")

    def _on_filter_change(self, _: tk.Event | None = None) -> None:
        self._render_rows()

    def _clear_rows(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _render_rows(self) -> None:
        selected = self.filter_var.get().strip() or self.FILTER_ALL
        self._clear_rows()

        for severity, message in self._all_alerts:
            if selected != self.FILTER_ALL and severity != selected:
                continue

            self.tree.insert("", "end", values=(severity, message), tags=(self._tag_for_severity(severity),))

    def _parse_alert(self, alert: str) -> tuple[str, str]:
        text = alert.strip()
        upper = text.upper()

        match = self._ALERT_PREFIX_PATTERN.match(text)
        if match is not None:
            parsed_severity = match.group(1).upper()
            message = match.group(2).strip()
            return parsed_severity, message

        severity = self.SEVERITY_INFO
        if "[CRITICAL]" in upper:
            severity = self.SEVERITY_CRITICAL
        elif "[WARNING]" in upper:
            severity = self.SEVERITY_WARNING

        message = text
        if text.startswith("[") and "]" in text:
            message = text.split("]", maxsplit=1)[1].strip()

        return severity, message

    def _tag_for_severity(self, severity: str) -> str:
        if severity == self.SEVERITY_CRITICAL:
            return "critical"
        if severity == self.SEVERITY_WARNING:
            return "warning"
        return "info"
