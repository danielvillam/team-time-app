from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd

from app.config import DEFAULT_APP_RULES
from app.domain.enums import AvailabilityStatus, RestrictionType, ServiceType, Weekday
from app.domain.models import (
    Employee,
    AvailabilityPeriod,
    AvailabilityRecord,
    InputDataset,
    Service,
    TimeRestriction,
)
from app.utils.errors import InputValidationError
from app.utils.text import normalize_ascii_text
from app.utils.weekdays import parse_weekday_alias


REQUIRED_SHEETS: set[str] = {
    "empleados",
    "restricciones",
    "vacaciones",
    "parametros",
}

REQUIRED_COLUMNS_BY_SHEET: dict[str, set[str]] = {
    "empleados": {"id", "nombre", "activo", "servicios"},
    "restricciones": {
        "dia_semana",
        "hora_inicio",
        "hora_fin",
        "tipo",
        "motivo",
    },
    "vacaciones": {"estado"},
    "parametros": {"clave", "valor"},
}

REQUIRED_ANY_COLUMN_BY_SHEET: dict[str, set[str]] = {
    "restricciones": {"empleado_id", "auxiliar_id", "employee_id"},
    "vacaciones": {"empleado_id", "auxiliar_id", "employee_id"},
}

REQUIRED_ONE_OF_COLUMN_SETS_BY_SHEET: dict[str, tuple[set[str], ...]] = {
    "vacaciones": (
        {"fecha"},
        {"fecha_inicio", "fecha_fin"},
    ),
}

OPTIONAL_COLUMNS_BY_SHEET: dict[str, set[str]] = {
    "festivos": {"fecha"},
}


class ExcelLoader:
    def load(self, file_path: str | Path) -> InputDataset:
        path = Path(file_path)
        if not path.exists():
            raise InputValidationError(f"No se encontro el archivo: {path}")

        xls = pd.ExcelFile(path)
        sheet_map = {self._normalize_name(name): str(name) for name in xls.sheet_names}

        self._validate_required_sheets(sheet_map)

        raw_sheets: dict[str, pd.DataFrame] = {}
        for normalized, original in sheet_map.items():
            raw_sheets[normalized] = pd.read_excel(path, sheet_name=original)

        self._validate_required_columns(raw_sheets)

        employees = self._parse_employees(raw_sheets["empleados"])
        emp_restrictions = self._parse_restrictions(raw_sheets["restricciones"])
        self._merge_restrictions(employees, emp_restrictions)
        vacations = self._parse_vacations(raw_sheets["vacaciones"])
        services = self._parse_services()
        holidays = self._parse_holidays(raw_sheets.get("festivos"))
        legal_required_hours_override = self._parse_legal_required_hours_override(
            raw_sheets["parametros"]
        )
        saturday_min_employees_override, saturday_max_employees_override = (
            self._parse_saturday_employees_bounds(raw_sheets["parametros"])
        )

        return InputDataset(
            employees=employees,
            services=services,
            vacations=vacations,
            holidays=holidays,
            legal_required_hours_override=legal_required_hours_override,
            saturday_min_employees_override=saturday_min_employees_override,
            saturday_max_employees_override=saturday_max_employees_override,
            raw_sheets={key: value.copy() for key, value in raw_sheets.items()},
        )

    def _validate_required_sheets(self, sheet_map: dict[str, str]) -> None:
        missing = [name for name in REQUIRED_SHEETS if name not in sheet_map]
        if missing:
            details = ", ".join(missing)
            raise InputValidationError(
                "El archivo Excel no contiene todas las hojas requeridas. "
                f"Faltan: {details}."
            )

    def _validate_required_columns(self, sheets: dict[str, pd.DataFrame]) -> None:
        for sheet_name, required_columns in REQUIRED_COLUMNS_BY_SHEET.items():
            df = sheets[sheet_name]
            normalized_columns = {self._normalize_name(col) for col in df.columns}
            missing_columns = sorted(required_columns - normalized_columns)
            if missing_columns:
                missing_text = ", ".join(missing_columns)
                raise InputValidationError(
                    f"La hoja '{sheet_name}' no tiene las columnas requeridas: {missing_text}."
                )

        for sheet_name, any_column in REQUIRED_ANY_COLUMN_BY_SHEET.items():
            normalized_columns = {self._normalize_name(col) for col in sheets[sheet_name].columns}
            if not (any_column & normalized_columns):
                options_text = ", ".join(sorted(any_column))
                raise InputValidationError(
                    f"La hoja '{sheet_name}' debe tener al menos una de estas columnas: {options_text}."
                )

        for sheet_name, options in REQUIRED_ONE_OF_COLUMN_SETS_BY_SHEET.items():
            normalized_columns = {self._normalize_name(col) for col in sheets[sheet_name].columns}
            if not any(option.issubset(normalized_columns) for option in options):
                raise InputValidationError(
                    "La hoja 'vacaciones' debe tener la columna 'fecha' "
                    "o el par 'fecha_inicio' y 'fecha_fin'."
                )

        for sheet_name, required_columns in OPTIONAL_COLUMNS_BY_SHEET.items():
            if sheet_name not in sheets:
                continue
            df = sheets[sheet_name]
            normalized_columns = {self._normalize_name(col) for col in df.columns}
            missing_columns = sorted(required_columns - normalized_columns)
            if missing_columns:
                missing_text = ", ".join(missing_columns)
                raise InputValidationError(
                    f"La hoja opcional '{sheet_name}' existe pero le faltan columnas: {missing_text}."
                )

    def _parse_employees(self, df: pd.DataFrame) -> list[Employee]:
        normalized = self._normalize_dataframe(df)
        result: list[Employee] = []

        for _, row in normalized.iterrows():
            name = self._clean_text(row.get("nombre"))
            if not name:
                continue

            emp_restrictions: list[TimeRestriction] = []
            if self._to_bool(row.get("no_sabado"), default=False):
                emp_restrictions.append(
                    TimeRestriction(
                        day_of_week=None,
                        start_time=time(hour=0, minute=0),
                        end_time=time(hour=23, minute=59),
                        restriction_type=RestrictionType.NO_SATURDAY,
                        reason="No trabaja sabados",
                    )
                )

            emp = Employee(
                identifier=self._clean_text(row.get("id")) or name.upper().replace(" ", "_"),
                name=name,
                active=self._to_bool(row.get("activo"), default=True),
                allowed_services=self._parse_services_set(row.get("servicios")),
                restrictions=emp_restrictions,
            )
            result.append(emp)

        if not result:
            raise InputValidationError(
                "No se encontraron empleados validos en la hoja 'empleados'."
            )

        return result

    def _parse_restrictions(self, df: pd.DataFrame) -> dict[str, list[TimeRestriction]]:
        normalized = self._normalize_dataframe(df)
        emp_restrictions_by_emp: dict[str, list[TimeRestriction]] = {}

        for _, row in normalized.iterrows():
            employee_id = self._first_non_empty(row, "empleado_id", "auxiliar_id", "employee_id")
            if not employee_id:
                continue

            type_text = self._clean_text(row.get("tipo")).upper()
            restriction_type = self._parse_restriction_type(type_text)

            day_of_week = self._normalize_weekday_text(row.get("dia_semana"))
            start_time = self._parse_time_value(row.get("hora_inicio"))
            end_time = self._parse_time_value(row.get("hora_fin"))

            if start_time >= end_time:
                raise InputValidationError(
                    "En 'restricciones' existe una fila con hora_inicio >= hora_fin "
                    f"para empleado '{employee_id}'."
                )

            restriction = TimeRestriction(
                day_of_week=day_of_week,
                start_time=start_time,
                end_time=end_time,
                restriction_type=restriction_type,
                reason=self._clean_text(row.get("motivo")),
            )
            emp_restrictions_by_emp.setdefault(employee_id, []).append(restriction)

        return emp_restrictions_by_emp

    def _merge_restrictions(
        self,
        employees: list[Employee],
        restrictions: dict[str, list[TimeRestriction]],
    ) -> None:
        by_id = {employee.identifier.upper(): employee for employee in employees}

        for employee_id, emp_restrictions in restrictions.items():
            key = employee_id.upper()
            if key not in by_id:
                continue
            by_id[key].restrictions.extend(emp_restrictions)

    def _parse_vacations(self, df: pd.DataFrame) -> list[AvailabilityRecord]:
        normalized = self._normalize_dataframe(df)

        # Detectar si hay columnas de período (start_date, end_date) o usar fecha única
        has_start_date = "fecha_inicio" in normalized.columns
        has_end_date = "fecha_fin" in normalized.columns
        has_single_date = "fecha" in normalized.columns

        periods: list[AvailabilityPeriod] = []

        for _, row in normalized.iterrows():
            employee_id = self._first_non_empty(row, "empleado_id", "auxiliar_id", "employee_id")
            if not employee_id:
                continue

            status_text = self._clean_text(row.get("estado")).upper()
            if status_text == "V":
                status = AvailabilityStatus.VACATION
            elif status_text in {"OFF", "NO", "LIBRE"}:
                status = AvailabilityStatus.OFF
            else:
                status = AvailabilityStatus.AVAILABLE

            # Parsear fechas de inicio/fin o usar fecha única
            if has_start_date and has_end_date:
                start_date = self._parse_date_value(row.get("fecha_inicio"))
                end_date = self._parse_date_value(row.get("fecha_fin"))
            elif has_single_date:
                current_date = self._parse_date_value(row.get("fecha"))
                start_date = current_date
                end_date = current_date
            else:
                raise InputValidationError(
                    "La hoja 'vacaciones' debe tener 'fecha' o 'fecha_inicio' + 'fecha_fin'."
                )

            if start_date > end_date:
                raise InputValidationError(
                    f"Periodo invalido para '{employee_id}': "
                    f"fecha_inicio ({start_date}) > fecha_fin ({end_date})."
                )

            period = AvailabilityPeriod(
                employee_id=employee_id,
                start_date=start_date,
                end_date=end_date,
                status=status,
            )
            periods.append(period)

        # Expandir períodos a registros diarios
        return self._expand_availability_periods(periods)

    def _expand_availability_periods(
        self, periods: list[AvailabilityPeriod]
    ) -> list[AvailabilityRecord]:
        """Expande períodos de disponibilidad a registros diarios individuales."""

        records: list[AvailabilityRecord] = []

        for period in periods:
            current = period.start_date
            while current <= period.end_date:
                records.append(
                    AvailabilityRecord(
                        employee_id=period.employee_id,
                        current_date=current,
                        status=period.status,
                    )
                )
                current += timedelta(days=1)

        return records

    def _parse_services(self) -> list[Service]:
        return [
            Service(
                name=self._parse_service_type(rule.service_name),
                min_weekday=rule.min_weekday,
                min_saturday=rule.min_saturday,
                can_be_empty_full_day=rule.can_be_empty_full_day,
            )
            for rule in DEFAULT_APP_RULES.default_services
        ]

    def _parse_holidays(self, df: pd.DataFrame | None) -> set[date]:
        if df is None:
            return set()

        normalized = self._normalize_dataframe(df)
        holidays: set[date] = set()

        for _, row in normalized.iterrows():
            if "fecha" not in normalized.columns:
                continue
            date_value = row.get("fecha")
            if pd.isna(date_value):
                continue
            holidays.add(self._parse_date_value(date_value))

        return holidays

    def _parse_legal_required_hours_override(self, df: pd.DataFrame) -> float:
        normalized = self._normalize_dataframe(df)
        if "clave" not in normalized.columns or "valor" not in normalized.columns:
            raise InputValidationError(
                "La hoja 'parametros' debe incluir las columnas 'clave' y 'valor'."
            )

        accepted_keys = {
            "horas_obligatorias_mes",
            "horas_legales_mes",
            "objetivo_horas_mes",
            "legal_required_hours",
        }

        for _, row in normalized.iterrows():
            key = self._normalize_name(row.get("clave"))
            if key not in accepted_keys:
                continue
            value = row.get("valor")
            if value is None or (isinstance(value, float) and pd.isna(value)):
                continue

            text = str(value).strip().replace(",", ".")
            try:
                parsed = float(text)
            except ValueError as exc:
                raise InputValidationError(
                    "El parametro de horas legales mensuales debe ser numerico."
                ) from exc

            if parsed <= 0:
                raise InputValidationError(
                    "El parametro de horas legales mensuales debe ser mayor a cero."
                )
            return round(parsed, 2)

        raise InputValidationError(
            "Falta el parametro obligatorio 'horas_obligatorias_mes' en la hoja 'parametros'."
        )

    def _parse_saturday_employees_bounds(self, df: pd.DataFrame | None) -> tuple[int | None, int | None]:
        if df is None:
            return None, None

        normalized = self._normalize_dataframe(df)
        if "clave" not in normalized.columns or "valor" not in normalized.columns:
            return None, None

        min_value: int | None = None
        max_value: int | None = None
        accepted_keys = {
            "sabado_min_empleados",
            "saturday_min_empleados",
            "min_empleados_sabado",
            "sabado_max_empleados",
            "saturday_max_empleados",
            "max_empleados_sabado",
        }

        for _, row in normalized.iterrows():
            key = self._normalize_name(row.get("clave"))
            if key not in accepted_keys:
                continue

            value = row.get("valor")
            if value is None or (isinstance(value, float) and pd.isna(value)):
                continue

            text = str(value).strip()
            if not text.isdigit():
                raise InputValidationError(
                    "Los parametros de sabado minimo/maximo deben ser numericos enteros."
                )

            parsed = int(text)
            if parsed < 0:
                raise InputValidationError(
                    "Los parametros de sabado minimo/maximo no pueden ser negativos."
                )

            if key in {"sabado_min_empleados", "saturday_min_empleados", "min_empleados_sabado"}:
                min_value = parsed
            else:
                max_value = parsed

        if min_value is not None and max_value is not None and min_value > max_value:
            raise InputValidationError(
                "El minimo de empleados de sabado no puede ser mayor que el maximo."
            )

        return min_value, max_value

    def _normalize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        copy_df = df.copy()
        copy_df.columns = [self._normalize_name(col) for col in copy_df.columns]
        return copy_df

    def _normalize_name(self, text: object) -> str:
        if text is None:
            return ""
        normalized = normalize_ascii_text(str(text)).strip().lower()
        for separator in ("/", "-"):
            normalized = normalized.replace(separator, " ")
        return "_".join(normalized.split())

    def _normalize_weekday_text(self, value: object) -> Weekday | None:
        raw = self._clean_text(value)
        if not raw:
            return None
        normalized = normalize_ascii_text(raw).strip().upper()
        parsed = parse_weekday_alias(normalized)
        if parsed is None:
            raise InputValidationError(
                "Dia de semana invalido en hoja 'restricciones'. "
                "Use Lunes..Domingo o alias en ingles."
            )
        return parsed

    def _clean_text(self, value: object) -> str:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return ""
        return str(value).strip()

    def _first_non_empty(self, row: pd.Series, *keys: str) -> str:
        for key in keys:
            text = self._clean_text(row.get(key))
            if text:
                return text
        return ""

    def _to_bool(self, value: object, default: bool = False) -> bool:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return default
        text = str(value).strip().lower()
        return text in {"1", "true", "si", "s", "yes", "y", "x"}

    def _parse_time_value(self, value: object) -> time:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            raise InputValidationError("Se encontro una hora vacia en restricciones.")

        if isinstance(value, datetime):
            return value.time()

        if isinstance(value, time):
            return value

        text = str(value).strip()
        for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p"):
            try:
                return datetime.strptime(text, fmt).time()
            except ValueError:
                continue

        raise InputValidationError(f"Hora invalida: '{value}'.")

    def _parse_date_value(self, value: object) -> date:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            raise InputValidationError("Se encontro una fecha vacia en vacaciones/festivos.")

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        text = str(value).strip()
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue

        raise InputValidationError(f"Fecha invalida: '{value}'.")

    def _parse_services_set(self, value: object) -> set[ServiceType]:
        text = self._clean_text(value)
        if not text:
            return set()

        separators = ["|", ",", ";"]
        normalized = text
        for separator in separators[1:]:
            normalized = normalized.replace(separator, separators[0])

        parts = [part.strip() for part in normalized.split(separators[0])]
        return {self._parse_service_type(part) for part in parts if part}

    def _parse_service_type(self, value: str) -> ServiceType:
        normalized = self._normalize_name(value)
        lookup = {
            "linea_eps": ServiceType.LINEA_EPS,
            "linea_polizas": ServiceType.LINEA_POLIZAS,
            "whatsapp": ServiceType.WHATSAPP,
            "correo_listado_reubicaciones": ServiceType.CORREO_LISTADO_REUBICACIONES,
        }
        if normalized not in lookup:
            raise InputValidationError(
                "Servicio invalido en hoja 'empleados' o configuracion. "
                "Use Linea EPS, Linea Polizas, WhatsApp o Correo/Listado/Reubicaciones."
            )
        return lookup[normalized]

    def _parse_restriction_type(self, value: str) -> RestrictionType:
        lookup = {
            "NO_SABADO": RestrictionType.NO_SATURDAY,
            "TIME_WINDOW_BLOCK": RestrictionType.TIME_WINDOW_BLOCK,
            "EARLY_LEAVE": RestrictionType.EARLY_LEAVE,
            "SALIDA_TEMPRANA": RestrictionType.EARLY_LEAVE,
            "BLOQUEO_FRANJA": RestrictionType.TIME_WINDOW_BLOCK,
        }
        if value not in lookup:
            raise InputValidationError(
                "Tipo de restriccion invalido en hoja 'restricciones'. "
                "Use NO_SABADO, TIME_WINDOW_BLOCK o EARLY_LEAVE."
            )

        return lookup[value]
