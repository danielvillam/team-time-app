from __future__ import annotations

import re
import tkinter as tk
from tkinter import ttk
from typing import Callable


class ScheduleTable(ttk.Frame):
    COLUMNS = (
        "fecha",
        "dia",
        "empleado",
        "servicio",
        "entrada",
        "salida",
        "almuerzo_turno",
        "almuerzo_hora",
        "ausencia_hora",
        "origen",
    )

    _IDX_SERVICIO = COLUMNS.index("servicio")
    _IDX_ENTRADA = COLUMNS.index("entrada")
    _IDX_SALIDA = COLUMNS.index("salida")
    _IDX_ALMUERZO_HORA = COLUMNS.index("almuerzo_hora")
    _IDX_AUSENCIA_HORA = COLUMNS.index("ausencia_hora")
    _IDX_ORIGEN = COLUMNS.index("origen")

    _EDITABLE_COLUMNS = {
        _IDX_SERVICIO,
        _IDX_ENTRADA,
        _IDX_SALIDA,
        _IDX_ALMUERZO_HORA,
        _IDX_AUSENCIA_HORA,
        _IDX_ORIGEN,
    }
    _TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    _RANGE_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d\s*-\s*(?:[01]\d|2[0-3]):[0-5]\d$")

    def __init__(self, master: tk.Misc) -> None:
        super().__init__(master)
        self.tree = ttk.Treeview(self, columns=self.COLUMNS, show="headings", height=12)
        self._editor: tk.Entry | None = None
        self._status_callback: Callable[[str, str], None] | None = None

        headings = {
            "fecha": "Fecha",
            "dia": "D",
            "empleado": "Empleado",
            "servicio": "Servicio",
            "entrada": "Entrada",
            "salida": "Salida",
            "almuerzo_turno": "Alm",
            "almuerzo_hora": "Franja Alm",
            "ausencia_hora": "Ausencia/Ret",
            "origen": "Origen",
        }

        for key in self.COLUMNS:
            self.tree.heading(key, text=headings[key])
            self.tree.column(key, width=100, anchor="center")

        column_widths = {
            "empleado": 170,
            "servicio": 150,
            "entrada": 70,
            "salida": 70,
            "almuerzo_hora": 100,
            "ausencia_hora": 100,
            "origen": 80,
            "fecha": 100,
            "dia": 40,
            "almuerzo_turno": 50,
        }

        for col, width in column_widths.items():
            anchor = "w" if col in {"empleado", "servicio"} else "center"
            self.tree.column(col, width=width, anchor=anchor)

        self.tree.tag_configure("manual_edit", background="#FDF6E3")

        scroll_y = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        scroll_x = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<Double-1>", self._on_double_click)

        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def set_status_callback(self, callback: Callable[[str, str], None] | None) -> None:
        self._status_callback = callback

    def set_rows(self, rows: list[tuple[str, ...]]) -> None:
        self.clear()
        for row in rows:
            self.tree.insert("", "end", values=row)

    def clear(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

    def get_rows(self) -> list[tuple[str, ...]]:
        rows: list[tuple[str, ...]] = []
        for item_id in self.tree.get_children():
            values = self.tree.item(item_id, "values")
            rows.append(tuple(str(value) for value in values))
        return rows

    def _on_double_click(self, event: tk.Event) -> None:
        if self._editor is not None:
            self._editor.destroy()
            self._editor = None

        item_id = self.tree.identify_row(event.y)
        column_id = self.tree.identify_column(event.x)
        if not item_id or not column_id:
            return

        column_index = int(column_id.replace("#", "")) - 1
        if column_index < 0 or column_index not in self._EDITABLE_COLUMNS:
            self._emit_status("Esta columna no es editable.", "warning")
            return

        bbox = self.tree.bbox(item_id, column_id)
        if not bbox:
            return
        x, y, width, height = bbox
        current_values = list(self.tree.item(item_id, "values"))
        if column_index >= len(current_values):
            return

        self._editor = tk.Entry(self.tree)
        self._editor.insert(0, str(current_values[column_index]))
        self._editor.place(x=x, y=y, width=width, height=height)
        self._editor.focus_set()

        def save_edit(_: tk.Event | None = None) -> None:
            if self._editor is None:
                return
            new_value = self._editor.get().strip()
            if not self._validate_cell_value(column_index, new_value):
                self.bell()
                return
            current_values[column_index] = new_value
            self.tree.item(item_id, values=current_values)
            self.tree.item(item_id, tags=("manual_edit",))
            self._editor.destroy()
            self._editor = None
            self._emit_status("Cambio aplicado en la tabla. Usa 'Aplicar cambios' para recalcular.", "info")

        self._editor.bind("<Return>", save_edit)
        self._editor.bind("<FocusOut>", save_edit)

    def _validate_cell_value(self, column_index: int, value: str) -> bool:
        if column_index in {self._IDX_ENTRADA, self._IDX_SALIDA}:
            if not self._TIME_PATTERN.match(value):
                self._emit_status("Formato invalido. Usa HH:MM para Entrada/Salida.", "warning")
                return False
            return True

        if column_index in {self._IDX_ALMUERZO_HORA, self._IDX_AUSENCIA_HORA}:
            if not value:
                return True
            if not self._RANGE_PATTERN.match(value):
                self._emit_status("Formato invalido. Usa HH:MM-HH:MM para franjas.", "warning")
                return False
            left, right = [part.strip() for part in value.split("-", maxsplit=1)]
            if self._time_to_minutes(left) >= self._time_to_minutes(right):
                self._emit_status("La hora inicial debe ser menor que la final.", "warning")
                return False
            return True

        if column_index == self._IDX_ORIGEN:
            if not value:
                self._emit_status("El campo Origen no puede estar vacio.", "warning")
                return False
            return True

        return True

    @staticmethod
    def _time_to_minutes(value: str) -> int:
        hours, minutes = value.split(":", maxsplit=1)
        return int(hours) * 60 + int(minutes)

    def _emit_status(self, message: str, level: str) -> None:
        if self._status_callback is not None:
            self._status_callback(message, level)
