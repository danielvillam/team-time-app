from __future__ import annotations

from collections import Counter
import tkinter as tk
from tkinter import ttk

from app.domain.models import ShiftAssignment


class HoursPanel(ttk.LabelFrame):
    _DEFAULT_TARGET_TEXT = "Objetivo: 0.0"
    _DEFAULT_RANGE_TEXT = "Min: 0.0 | Max: 0.0 | Brecha: 0.0"
    _WARNING_DELTA_THRESHOLD = -7.0

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master, text="Horas por empleado")

        summary_frame = ttk.Frame(self)
        summary_frame.pack(fill="x", padx=6, pady=(6, 4))

        self.target_var = tk.StringVar(value=self._DEFAULT_TARGET_TEXT)
        self.range_var = tk.StringVar(value=self._DEFAULT_RANGE_TEXT)

        ttk.Label(summary_frame, textvariable=self.target_var, style="Highlight.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Label(summary_frame, textvariable=self.range_var, style="Help.TLabel").pack(side="left")

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        columns = ("empleado", "horas", "asignaciones", "delta", "estado")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
        headings = {
            "empleado": "Empleado",
            "horas": "Horas",
            "asignaciones": "Turnos",
            "delta": "Vs objetivo",
            "estado": "Estado",
        }
        widths = {
            "empleado": 140,
            "horas": 72,
            "asignaciones": 58,
            "delta": 84,
            "estado": 72,
        }
        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(column, width=widths[column], anchor="center")

        self.tree.tag_configure("ok", foreground="#166534")
        self.tree.tag_configure("warning", foreground="#B45309")
        self.tree.tag_configure("high", foreground="#B91C1C")

        scroll_y = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

    def set_data(
        self,
        fairness_hours: dict[str, float],
        assignments: list[ShiftAssignment],
        legal_required_hours: float | None = None,
        legal_required_hours_source: str = "EXCEL",
    ) -> None:
        self.clear()

        if not fairness_hours:
            self.target_var.set(self._DEFAULT_TARGET_TEXT)
            self.range_var.set(self._DEFAULT_RANGE_TEXT)
            return

        _ = legal_required_hours_source

        by_id = {item.employee_id: item.employee_name for item in assignments}
        assignment_counts = Counter(item.employee_id for item in assignments)

        values = list(fairness_hours.values())
        raw_maximum = max(values)
        raw_minimum = min(values)
        maximum = round(raw_maximum, 2)
        minimum = round(raw_minimum, 2)
        fairness_gap = round(raw_maximum - raw_minimum, 2)

        target_hours = round(legal_required_hours if legal_required_hours is not None else 0.0, 2)
        self.target_var.set(f"Objetivo: {target_hours}h")
        self.range_var.set(f"Min: {minimum} | Max: {maximum} | Brecha: {fairness_gap}")

        rows = sorted(fairness_hours.items(), key=lambda item: (-item[1], item[0]))
        for employee_id, hours in rows:
            name = by_id.get(employee_id, employee_id)
            count = assignment_counts.get(employee_id, 0)
            delta = round(hours - target_hours, 2)
            if delta >= 0:
                tag = "ok"
                state = "OK"
            elif delta >= self._WARNING_DELTA_THRESHOLD:
                tag = "warning"
                state = "MEDIA"
            else:
                tag = "high"
                state = "ALTA"

            self.tree.insert(
                "",
                "end",
                values=(name, f"{hours:.2f}", str(count), f"{delta:+.2f}", state),
                tags=(tag,),
            )

    def clear(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.target_var.set(self._DEFAULT_TARGET_TEXT)
        self.range_var.set(self._DEFAULT_RANGE_TEXT)