from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk

from app.config import AppRules


@dataclass
class _RuleRow:
    service_name: str
    weekday_var: tk.StringVar
    saturday_var: tk.StringVar
    empty_var: tk.BooleanVar


def _parse_non_negative_int(raw: str) -> int:
    try:
        value = int(raw.strip())
    except ValueError:
        return 0
    return value if value >= 0 else 0


class RulesPanel(ttk.LabelFrame):
    def __init__(self, master: tk.Misc, rules: AppRules) -> None:
        super().__init__(master, text="Reglas de cobertura")
        self.rules = rules
        self._rows: list[_RuleRow] = []
        self._build_ui()

    def _short_name(self, name: str) -> str:
        mapping = {
            "Correo/Listado/Reubicaciones": "Correo/Listado",
        }
        return mapping.get(name, name)

    def _build_ui(self) -> None:
        header_frame = ttk.Frame(self)
        header_frame.grid(row=0, column=0, columnspan=4, sticky="ew", padx=6, pady=(4, 2))

        ttk.Label(header_frame, text="Servicio", style="SectionTitle.TLabel").pack(side="left", fill="x", expand=True, padx=2)
        ttk.Label(header_frame, text="L-V", style="SectionTitle.TLabel").pack(side="left", padx=2)
        ttk.Label(header_frame, text="S", style="SectionTitle.TLabel").pack(side="left", padx=2)
        ttk.Label(header_frame, text="V", style="SectionTitle.TLabel").pack(side="left", padx=2)

        row = 1
        for service in self.rules.default_services:
            weekday_var = tk.StringVar(value=str(service.min_weekday))
            saturday_var = tk.StringVar(value=str(service.min_saturday))
            empty_var = tk.BooleanVar(value=service.can_be_empty_full_day)

            service_label = ttk.Label(self, text=self._short_name(service.service_name), style="Help.TLabel")
            service_label.grid(row=row, column=0, sticky="w", padx=6, pady=2)

            weekday_entry = ttk.Entry(self, textvariable=weekday_var, width=4)
            weekday_entry.grid(row=row, column=1, sticky="ew", padx=(2, 1), pady=2)

            saturday_entry = ttk.Entry(self, textvariable=saturday_var, width=4)
            saturday_entry.grid(row=row, column=2, sticky="ew", padx=1, pady=2)

            checkbox = ttk.Checkbutton(self, variable=empty_var)
            checkbox.grid(row=row, column=3, sticky="w", padx=(1, 6), pady=2)

            self._rows.append(
                _RuleRow(
                    service_name=service.service_name,
                    weekday_var=weekday_var,
                    saturday_var=saturday_var,
                    empty_var=empty_var,
                )
            )
            row += 1

        self.columnconfigure(0, weight=1)

    def get_service_overrides(self) -> dict[str, tuple[int, int, bool]]:
        overrides: dict[str, tuple[int, int, bool]] = {}
        for row in self._rows:
            service_name = row.service_name
            empty_value = bool(row.empty_var.get())

            min_weekday = _parse_non_negative_int(row.weekday_var.get())
            min_saturday = _parse_non_negative_int(row.saturday_var.get())
            overrides[service_name] = (min_weekday, min_saturday, empty_value)
        return overrides
