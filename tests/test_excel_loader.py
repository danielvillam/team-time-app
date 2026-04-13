import pandas as pd
import pytest

from app.services.excel_loader import ExcelLoader
from app.utils.errors import InputValidationError


def _base_employees_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": "A1",
                "nombre": "Ana Lopez",
                "activo": "si",
                "servicios": "Linea EPS",
                "no_sabado": "no",
            }
        ]
    )


def _empty_restrictions_df() -> pd.DataFrame:
    return pd.DataFrame(
        columns=["empleado_id", "dia_semana", "hora_inicio", "hora_fin", "tipo", "motivo"]
    )


def _empty_vacations_df() -> pd.DataFrame:
    return pd.DataFrame(columns=["empleado_id", "fecha", "estado"])


def _write_input_workbook(
    file_path,
    employees_df: pd.DataFrame,
    restrictions_df: pd.DataFrame,
    vacations_df: pd.DataFrame,
    parametros_df: pd.DataFrame,
) -> None:
    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        employees_df.to_excel(writer, sheet_name="empleados", index=False)
        restrictions_df.to_excel(writer, sheet_name="restricciones", index=False)
        vacations_df.to_excel(writer, sheet_name="vacaciones", index=False)
        parametros_df.to_excel(writer, sheet_name="parametros", index=False)


def test_excel_loader_class_exists() -> None:
    loader = ExcelLoader()
    assert loader is not None


def test_excel_loader_reads_legal_hours_override_from_parametros(tmp_path) -> None:
    file_path = tmp_path / "entrada.xlsx"

    employees_df = _base_employees_df()
    restrictions_df = _empty_restrictions_df()
    vacations_df = _empty_vacations_df()
    parametros_df = pd.DataFrame(
        [{"clave": "horas_obligatorias_mes", "valor": 175}]
    )

    _write_input_workbook(file_path, employees_df, restrictions_df, vacations_df, parametros_df)

    dataset = ExcelLoader().load(file_path)
    assert dataset.legal_required_hours_override == 175


def test_excel_loader_reads_saturday_bounds_from_parametros(tmp_path) -> None:
    file_path = tmp_path / "entrada.xlsx"

    employees_df = _base_employees_df()
    restrictions_df = _empty_restrictions_df()
    vacations_df = _empty_vacations_df()
    parametros_df = pd.DataFrame(
        [
            {"clave": "horas_obligatorias_mes", "valor": 175},
            {"clave": "sabado_min_empleados", "valor": 3},
            {"clave": "sabado_max_empleados", "valor": 4},
        ]
    )

    _write_input_workbook(file_path, employees_df, restrictions_df, vacations_df, parametros_df)

    dataset = ExcelLoader().load(file_path)
    assert dataset.legal_required_hours_override == 175
    assert dataset.saturday_min_employees_override == 3
    assert dataset.saturday_max_employees_override == 4


def test_excel_loader_requires_legal_hours_parameter(tmp_path) -> None:
    file_path = tmp_path / "entrada.xlsx"

    employees_df = _base_employees_df()
    restrictions_df = _empty_restrictions_df()
    vacations_df = _empty_vacations_df()
    parametros_df = pd.DataFrame(
        [{"clave": "sabado_min_empleados", "valor": 3}]
    )

    _write_input_workbook(file_path, employees_df, restrictions_df, vacations_df, parametros_df)

    with pytest.raises(InputValidationError, match="horas_obligatorias_mes"):
        ExcelLoader().load(file_path)


def test_excel_loader_expands_availability_periods(tmp_path) -> None:
    """Valida que los períodos de disponibilidad se expanden a registros diarios."""
    from datetime import date
    
    file_path = tmp_path / "entrada.xlsx"

    employees_df = pd.DataFrame(
        [
            {
                "id": "A1",
                "nombre": "Ana Lopez",
                "activo": "si",
                "servicios": "Linea EPS",
                "no_sabado": "no",
            },
            {
                "id": "A2",
                "nombre": "Bob Smith",
                "activo": "si",
                "servicios": "WhatsApp",
                "no_sabado": "no",
            },
        ]
    )
    restrictions_df = pd.DataFrame(
        columns=["empleado_id", "dia_semana", "hora_inicio", "hora_fin", "tipo", "motivo"]
    )
    
    # Crear período de 5 días (5-9 de abril) y fecha única (10 de abril)
    vacations_df = pd.DataFrame(
        [
            {
                "empleado_id": "A1",
                "fecha_inicio": "2026-04-05",
                "fecha_fin": "2026-04-09",
                "estado": "V",
            },
            {
                "empleado_id": "A2",
                "fecha_inicio": "2026-04-10",
                "fecha_fin": "2026-04-10",
                "estado": "OFF",
            },
        ]
    )
    
    parametros_df = pd.DataFrame(
        [{"clave": "horas_obligatorias_mes", "valor": 175}]
    )

    _write_input_workbook(file_path, employees_df, restrictions_df, vacations_df, parametros_df)

    dataset = ExcelLoader().load(file_path)
    
    # Validar que el período de 5 días se expandió a 5 registros
    a1_vacations = [v for v in dataset.vacations if v.employee_id.upper() == "A1"]
    assert len(a1_vacations) == 5, f"Expected 5 vacation records for A1, got {len(a1_vacations)}"
    assert a1_vacations[0].current_date == date(2026, 4, 5)
    assert a1_vacations[4].current_date == date(2026, 4, 9)
    
    # Validar que el período de 1 día se expandió a 1 registro
    a2_vacations = [v for v in dataset.vacations if v.employee_id.upper() == "A2"]
    assert len(a2_vacations) == 1, f"Expected 1 vacation record for A2, got {len(a2_vacations)}"
    assert a2_vacations[0].current_date == date(2026, 4, 10)


def test_excel_loader_single_date_format_compatibility(tmp_path) -> None:
    """Valida que el formato antiguo (fecha única) sigue siendo compatible."""
    from datetime import date
    
    file_path = tmp_path / "entrada.xlsx"

    employees_df = pd.DataFrame(
        [
            {
                "id": "A1",
                "nombre": "Ana Lopez",
                "activo": "si",
                "servicios": "Linea EPS",
                "no_sabado": "no",
            }
        ]
    )
    restrictions_df = pd.DataFrame(
        columns=["empleado_id", "dia_semana", "hora_inicio", "hora_fin", "tipo", "motivo"]
    )
    
    # Usar formato antiguo: solo "fecha"
    vacations_df = pd.DataFrame(
        [
            {
                "empleado_id": "A1",
                "fecha": "2026-04-05",
                "estado": "V",
            }
        ]
    )
    
    parametros_df = pd.DataFrame(
        [{"clave": "horas_obligatorias_mes", "valor": 175}]
    )

    _write_input_workbook(file_path, employees_df, restrictions_df, vacations_df, parametros_df)

    dataset = ExcelLoader().load(file_path)
    
    # Validar que se creó un registro para la fecha única
    assert len(dataset.vacations) == 1
    assert dataset.vacations[0].current_date == date(2026, 4, 5)
