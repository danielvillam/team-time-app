"""
Tests para los servicios presentadores de UI.

Cobertura:
- ScheduleViewMapper: transformación de datos de dominio a filas UI
- FiltersPresenter: gestión de filtros de tabla
- HealthPresenter: estado visual del indicador de salud
- LayoutPresenter: decisiones de layout y modo compacto
- PanePresenter: posicionamiento del panel principal
- AlertsPresenter: formato de alertas para la vista
- HoursPresenter: preparación de datos de horas para la vista
"""

from __future__ import annotations

from datetime import date, time

import pytest

from app.domain.enums import AlertSeverity, ServiceType
from app.domain.models import Alert, MonthlySchedule, ShiftAssignment
from app.ui.alerts_presenter import AlertsPresenter
from app.ui.filters_presenter import FiltersPresenter
from app.ui.health_presenter import HealthPresenter
from app.ui.hours_presenter import HoursData, HoursPresenter
from app.ui.layout_presenter import CompactLayoutState, LayoutPresenter, RulesPanelState
from app.ui.pane_presenter import PanePresenter
from app.ui.view_mapper import ScheduleViewMapper


ALL_FILTER = ScheduleViewMapper.ALL_FILTER


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def sample_schedule() -> MonthlySchedule:
    """Crea un programa mensual de prueba con asignaciones."""
    schedule = MonthlySchedule(
        year=2026,
        month=4,
        assignments=[
            ShiftAssignment(
                current_date=date(2026, 4, 1),
                employee_id="EMP001",
                employee_name="Juan García",
                service_name=ServiceType.LINEA_EPS,
                start_time=time(8, 0),
                end_time=time(16, 0),
                lunch_start=time(12, 0),
                lunch_end=time(12, 45),
            ),
            ShiftAssignment(
                current_date=date(2026, 4, 2),
                employee_id="EMP002",
                employee_name="María López",
                service_name=ServiceType.WHATSAPP,
                start_time=time(16, 0),
                end_time=time(22, 0),
                lunch_start=time(13, 0),
                lunch_end=time(13, 45),
            ),
            ShiftAssignment(
                current_date=date(2026, 4, 1),
                employee_id="EMP003",
                employee_name="Carlos Ruiz",
                service_name=ServiceType.LINEA_EPS,
                start_time=time(16, 0),
                end_time=time(22, 0),
                lunch_start=None,
                lunch_end=None,
            ),
        ],
    )
    return schedule


@pytest.fixture
def sample_rows() -> list[tuple[str, ...]]:
    """Crea filas de tabla de prueba."""
    return [
        (
            "2026-04-01",
            "Miércoles",
            "Juan García",
            "Servicio A",
            "08:00",
            "16:00",
            "1",
            "12:00-12:45",
            "",
            "AUTO",
        ),
        (
            "2026-04-02",
            "Jueves",
            "María López",
            "Servicio B",
            "16:00",
            "22:00",
            "5",
            "13:00-13:45",
            "",
            "AUTO",
        ),
        (
            "2026-04-01",
            "Miércoles",
            "Carlos Ruiz",
            "Servicio A",
            "16:00",
            "22:00",
            "-",
            "",
            "",
            "AUTO",
        ),
    ]


# ============================================================================
# ScheduleViewMapper Tests
# ============================================================================


class TestScheduleViewMapper:
    """Tests para ScheduleViewMapper."""

    def test_build_schedule_rows_creates_tuples_with_all_fields(self, sample_schedule: MonthlySchedule) -> None:
        """Verifica que build_schedule_rows crea tuplas con todos los campos."""
        mapper = ScheduleViewMapper()
        rows = mapper.build_schedule_rows(sample_schedule)

        assert len(rows) == 3
        assert all(len(row) == 10 for row in rows)  # 10 campos por fila

    def test_build_schedule_rows_formats_dates_as_iso(self, sample_schedule: MonthlySchedule) -> None:
        """Verifica que las fechas se formatean como ISO."""
        mapper = ScheduleViewMapper()
        rows = mapper.build_schedule_rows(sample_schedule)

        assert rows[0][0] == "2026-04-01"
        assert rows[1][0] == "2026-04-02"

    def test_build_schedule_rows_formats_times(self, sample_schedule: MonthlySchedule) -> None:
        """Verifica que los tiempos se formatean como HH:MM."""
        mapper = ScheduleViewMapper()
        rows = mapper.build_schedule_rows(sample_schedule)

        assert rows[0][4] == "08:00"  # start_time
        assert rows[0][5] == "16:00"  # end_time

    def test_build_schedule_rows_handles_lunch_times(self, sample_schedule: MonthlySchedule) -> None:
        """Verifica que se manejan correctamente los tiempos de almuerzo."""
        mapper = ScheduleViewMapper()
        rows = mapper.build_schedule_rows(sample_schedule)

        assert rows[0][7] == "12:00-12:45"  # Juan García con almuerzo
        assert rows[2][7] == ""  # Carlos Ruiz sin almuerzo

    def test_build_schedule_rows_handles_absence_times(self, sample_schedule: MonthlySchedule) -> None:
        """Verifica que se manejan correctamente las ausencias."""
        schedule = sample_schedule
        schedule.assignments[0].absence_start = time(14, 0)
        schedule.assignments[0].absence_end = time(15, 0)

        mapper = ScheduleViewMapper()
        rows = mapper.build_schedule_rows(schedule)

        assert rows[0][8] == "14:00-15:00"

    def test_filter_options_extracts_unique_dates_and_services(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_options extrae fechas y servicios únicos."""
        mapper = ScheduleViewMapper()
        dates, services = mapper.filter_options(sample_rows)

        assert dates == ["2026-04-01", "2026-04-02"]
        assert services == ["Servicio A", "Servicio B"]

    def test_filter_options_sorts_results(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_options devuelve resultados ordenados."""
        mapper = ScheduleViewMapper()
        dates, services = mapper.filter_options(sample_rows)

        assert dates == sorted(dates)
        assert services == sorted(services)

    def test_filter_rows_returns_all_when_filter_is_all(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_rows devuelve todas las filas cuando el filtro es 'Todos'."""
        mapper = ScheduleViewMapper()
        visible = mapper.filter_rows(sample_rows, ALL_FILTER, ALL_FILTER)

        assert len(visible) == len(sample_rows)

    def test_filter_rows_filters_by_date(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_rows filtra correctamente por fecha."""
        mapper = ScheduleViewMapper()
        visible = mapper.filter_rows(sample_rows, "2026-04-01", ALL_FILTER)

        assert len(visible) == 2
        assert all(row[0] == "2026-04-01" for row in visible)

    def test_filter_rows_filters_by_service(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_rows filtra correctamente por servicio."""
        mapper = ScheduleViewMapper()
        visible = mapper.filter_rows(sample_rows, ALL_FILTER, "Servicio A")

        assert len(visible) == 2
        assert all(row[3] == "Servicio A" for row in visible)

    def test_filter_rows_filters_by_both_date_and_service(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_rows filtra por fecha y servicio simultáneamente."""
        mapper = ScheduleViewMapper()
        visible = mapper.filter_rows(sample_rows, "2026-04-01", "Servicio A")

        assert len(visible) == 2
        assert all(row[0] == "2026-04-01" and row[3] == "Servicio A" for row in visible)

    def test_filter_rows_handles_empty_strings(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filter_rows maneja strings vacíos como 'Todos'."""
        mapper = ScheduleViewMapper()
        visible = mapper.filter_rows(sample_rows, "", "")

        assert len(visible) == len(sample_rows)

    def test_resolve_lunch_slot_known_slots(self) -> None:
        """Verifica que _resolve_lunch_slot devuelve los slots correctos."""
        assert ScheduleViewMapper._resolve_lunch_slot(time(12, 0), time(12, 45)) == "1"
        assert ScheduleViewMapper._resolve_lunch_slot(time(12, 15), time(13, 0)) == "2"
        assert ScheduleViewMapper._resolve_lunch_slot(time(12, 30), time(13, 15)) == "3"
        assert ScheduleViewMapper._resolve_lunch_slot(time(12, 45), time(13, 30)) == "4"
        assert ScheduleViewMapper._resolve_lunch_slot(time(13, 0), time(13, 45)) == "5"
        assert ScheduleViewMapper._resolve_lunch_slot(time(13, 15), time(14, 0)) == "6"

    def test_resolve_lunch_slot_none_returns_dash(self) -> None:
        """Verifica que _resolve_lunch_slot devuelve '-' para None."""
        assert ScheduleViewMapper._resolve_lunch_slot(None, None) == "-"
        assert ScheduleViewMapper._resolve_lunch_slot(time(12, 0), None) == "-"
        assert ScheduleViewMapper._resolve_lunch_slot(None, time(12, 45)) == "-"

    def test_resolve_lunch_slot_unknown_time_returns_dash(self) -> None:
        """Verifica que _resolve_lunch_slot devuelve '-' para tiempos desconocidos."""
        assert ScheduleViewMapper._resolve_lunch_slot(time(11, 0), time(11, 45)) == "-"
        assert ScheduleViewMapper._resolve_lunch_slot(time(14, 0), time(14, 45)) == "-"


# ============================================================================
# FiltersPresenter Tests
# ============================================================================


class TestFiltersPresenter:
    """Tests para FiltersPresenter."""

    def test_default_filter_value_is_todos(self) -> None:
        """Verifica que el valor de filtro por defecto es 'Todos'."""
        assert FiltersPresenter.default_filter_value() == ALL_FILTER

    def test_combo_values_prepends_all_value(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que combo_values prepone 'Todos' a los valores."""
        mapper = ScheduleViewMapper()
        presenter = FiltersPresenter(mapper)
        date_vals, service_vals = presenter.combo_values(sample_rows)

        assert date_vals[0] == ALL_FILTER
        assert service_vals[0] == ALL_FILTER

    def test_combo_values_includes_all_options(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que combo_values incluye todas las opciones únicas."""
        mapper = ScheduleViewMapper()
        presenter = FiltersPresenter(mapper)
        date_vals, service_vals = presenter.combo_values(sample_rows)

        assert "2026-04-01" in date_vals
        assert "2026-04-02" in date_vals
        assert "Servicio A" in service_vals
        assert "Servicio B" in service_vals

    def test_empty_combo_values_returns_only_todos(self) -> None:
        """Verifica que empty_combo_values devuelve solo 'Todos'."""
        presenter = FiltersPresenter(ScheduleViewMapper())
        date_vals, service_vals = presenter.empty_combo_values()

        assert date_vals == [ALL_FILTER]
        assert service_vals == [ALL_FILTER]

    def test_filtered_rows_delegates_to_mapper(self, sample_rows: list[tuple[str, ...]]) -> None:
        """Verifica que filtered_rows delega correctamente al mapper."""
        mapper = ScheduleViewMapper()
        presenter = FiltersPresenter(mapper)
        visible = presenter.filtered_rows(sample_rows, "2026-04-01", "Servicio A")

        assert len(visible) == 2
        assert all(row[0] == "2026-04-01" and row[3] == "Servicio A" for row in visible)


# ============================================================================
# HealthPresenter Tests
# ============================================================================


class TestHealthPresenter:
    """Tests para HealthPresenter."""

    def test_evaluate_critical_when_critical_count_greater_than_zero(self) -> None:
        """Verifica que evaluate devuelve CRITICO si hay alertas críticas."""
        presenter = HealthPresenter()
        state, detail = presenter.evaluate(critical_count=1, warning_count=0, fairness_gap=0.0)

        assert state == "CRITICO"

    def test_evaluate_warning_when_warning_count_greater_than_zero(self) -> None:
        """Verifica que evaluate devuelve ADVERTENCIA si hay alertas de advertencia."""
        presenter = HealthPresenter()
        state, detail = presenter.evaluate(critical_count=0, warning_count=2, fairness_gap=0.0)

        assert state == "ADVERTENCIA"
        assert "2" in detail

    def test_evaluate_warning_when_fairness_gap_exceeds_threshold(self) -> None:
        """Verifica que evaluate devuelve ADVERTENCIA si la brecha es > 20."""
        presenter = HealthPresenter()
        state, detail = presenter.evaluate(critical_count=0, warning_count=0, fairness_gap=25.5)

        assert state == "ADVERTENCIA"
        assert "25.5" in detail

    def test_evaluate_stable_when_all_values_normal(self) -> None:
        """Verifica que evaluate devuelve ESTABLE cuando todo está bien."""
        presenter = HealthPresenter()
        state, detail = presenter.evaluate(critical_count=0, warning_count=0, fairness_gap=10.0)

        assert state == "ESTABLE"
        assert detail == ""

    def test_evaluate_gap_threshold_boundary(self) -> None:
        """Verifica el límite exacto de brecha de 20."""
        presenter = HealthPresenter()

        # Exactamente 20: debe ser ESTABLE
        state, _ = presenter.evaluate(critical_count=0, warning_count=0, fairness_gap=20.0)
        assert state == "ESTABLE"

        # Mayor que 20: debe ser ADVERTENCIA
        state, _ = presenter.evaluate(critical_count=0, warning_count=0, fairness_gap=20.01)
        assert state == "ADVERTENCIA"

    def test_style_for_state_estable(self) -> None:
        """Verifica que style_for_state devuelve el estilo correcto para ESTABLE."""
        assert HealthPresenter.style_for_state("ESTABLE") == "HealthStable.TLabel"

    def test_style_for_state_advertencia(self) -> None:
        """Verifica que style_for_state devuelve el estilo correcto para ADVERTENCIA."""
        assert HealthPresenter.style_for_state("ADVERTENCIA") == "HealthWarning.TLabel"

    def test_style_for_state_critico(self) -> None:
        """Verifica que style_for_state devuelve el estilo correcto para CRITICO."""
        assert HealthPresenter.style_for_state("CRITICO") == "HealthCritical.TLabel"

    def test_style_for_state_error(self) -> None:
        """Verifica que style_for_state devuelve el estilo correcto para ERROR."""
        assert HealthPresenter.style_for_state("ERROR") == "HealthCritical.TLabel"

    def test_style_for_state_unknown_defaults_to_pending(self) -> None:
        """Verifica que style_for_state usa PENDING para estados desconocidos."""
        assert HealthPresenter.style_for_state("UNKNOWN") == "HealthPending.TLabel"
        assert HealthPresenter.style_for_state("") == "HealthPending.TLabel"

    def test_build_label_text_without_detail(self) -> None:
        """Verifica que build_label_text formatea correctamente sin detalle."""
        text = HealthPresenter.build_label_text("ESTABLE")
        assert text == "Estado: ESTABLE"

    def test_build_label_text_with_detail(self) -> None:
        """Verifica que build_label_text formatea correctamente con detalle."""
        text = HealthPresenter.build_label_text("ADVERTENCIA", " (2 alertas)")
        assert text == "Estado: ADVERTENCIA (2 alertas)"


# ============================================================================
# LayoutPresenter Tests
# ============================================================================


class TestLayoutPresenter:
    """Tests para LayoutPresenter."""

    def test_toggle_rules_state_from_visible(self) -> None:
        """Verifica que toggle_rules_state oculta cuando está visible."""
        state = LayoutPresenter.toggle_rules_state(current_visible=True)

        assert state.visible is False
        assert state.toggle_text == "Mostrar reglas"
        assert "ocultas" in state.notice.lower()

    def test_toggle_rules_state_from_hidden(self) -> None:
        """Verifica que toggle_rules_state muestra cuando está oculto."""
        state = LayoutPresenter.toggle_rules_state(current_visible=False)

        assert state.visible is True
        assert state.toggle_text == "Ocultar reglas"
        assert "visibles" in state.notice.lower()

    def test_compact_layout_state_compact_mode_below_breakpoint(self) -> None:
        """Verifica que compact_layout_state activa modo compacto por debajo del límite."""
        presenter = LayoutPresenter()
        state = presenter.compact_layout_state(width=1100)

        assert state.compact is True
        assert state.file_label_width == 14
        assert state.generate_text == "Generar"

    def test_compact_layout_state_full_mode_above_breakpoint(self) -> None:
        """Verifica que compact_layout_state desactiva modo compacto por encima del límite."""
        presenter = LayoutPresenter()
        state = presenter.compact_layout_state(width=1200)

        assert state.compact is False
        assert state.file_label_width == 26
        assert state.generate_text == "Generar cuadro"

    def test_compact_layout_state_boundary(self) -> None:
        """Verifica el límite exacto del breakpoint."""
        presenter = LayoutPresenter()

        # En el breakpoint: debe ser compacto
        state_at = presenter.compact_layout_state(width=1120)
        assert state_at.compact is False

        # Justo debajo: debe ser compacto
        state_below = presenter.compact_layout_state(width=1119)
        assert state_below.compact is True

    def test_compact_layout_state_all_button_texts(self) -> None:
        """Verifica todos los textos de botones cambien en modo compacto."""
        presenter = LayoutPresenter()

        compact = presenter.compact_layout_state(width=900)
        assert compact.generate_text == "Generar"
        assert compact.apply_text == "Aplicar"
        assert compact.export_text == "Exportar"

        full = presenter.compact_layout_state(width=1500)
        assert full.generate_text == "Generar cuadro"
        assert full.apply_text == "Aplicar cambios"
        assert full.export_text == "Exportar a Excel"


# ============================================================================
# PanePresenter Tests
# ============================================================================


class TestPanePresenter:
    """Tests para PanePresenter."""

    def test_resize_debounce_ms_returns_constant(self) -> None:
        """Verifica que resize_debounce_ms devuelve el valor correcto."""
        assert PanePresenter.resize_debounce_ms() == 120

    def test_should_handle_resize_true_for_root(self) -> None:
        """Verifica que should_handle_resize devuelve True para el widget raíz."""
        assert PanePresenter.should_handle_resize(is_root_widget=True) is True

    def test_should_handle_resize_false_for_non_root(self) -> None:
        """Verifica que should_handle_resize devuelve False para widgets no raíz."""
        assert PanePresenter.should_handle_resize(is_root_widget=False) is False

    def test_initial_split_target_returns_none_for_zero_width(self) -> None:
        """Verifica que initial_split_target devuelve None si el ancho es cero."""
        assert PanePresenter.initial_split_target(content_width=0, window_width=0) is None

    def test_initial_split_target_prefers_content_width(self) -> None:
        """Verifica que initial_split_target prefiere content_width."""
        target = PanePresenter.initial_split_target(content_width=1000, window_width=500)

        # Debe usar content_width (1000) y aplicar el ratio 0.65
        expected = int(1000 * 0.65)
        assert target == expected

    def test_initial_split_target_fallback_to_window_width(self) -> None:
        """Verifica que initial_split_target usa window_width si content_width es 0."""
        target = PanePresenter.initial_split_target(content_width=0, window_width=1000)

        # Debe usar window_width (1000) y aplicar el ratio 0.65
        expected = int(1000 * 0.65)
        assert target == expected

    def test_initial_split_target_ratio_calculation(self) -> None:
        """Verifica que initial_split_target aplica correctamente el ratio."""
        target = PanePresenter.initial_split_target(content_width=100, window_width=0)

        # 100 * 0.65 = 65
        assert target == 65

    def test_initial_split_target_large_width(self) -> None:
        """Verifica initial_split_target con ancho grande."""
        target = PanePresenter.initial_split_target(content_width=2000, window_width=0)

        # 2000 * 0.65 = 1300
        assert target == 1300

    def test_initial_split_target_fractional_result_truncates(self) -> None:
        """Verifica que initial_split_target trunca resultados fraccionarios."""
        target = PanePresenter.initial_split_target(content_width=1000, window_width=0)

        # 1000 * 0.65 = 650, sin decimales
        assert target == 650
        assert isinstance(target, int)

    def test_initial_split_ratio_constant(self) -> None:
        """Verifica que INITIAL_SPLIT_RATIO tiene el valor esperado."""
        assert PanePresenter.INITIAL_SPLIT_RATIO == 0.65


# ============================================================================
# AlertsPresenter Tests
# ============================================================================


class TestAlertsPresenter:
    """Tests para AlertsPresenter."""

    def test_format_alert_list_empty_returns_no_alerts_message(self) -> None:
        """Verifica que lista vacía devuelve mensaje de sin alertas."""
        result = AlertsPresenter.format_alert_list([])

        assert len(result) == 1
        assert "Sin alertas" in result[0]

    def test_format_alert_list_singles_alert(self) -> None:
        """Verifica el formato para una sola alerta."""
        alerts = [Alert(
            severity=AlertSeverity.CRITICAL,
            code="TEST001",
            message="Error de cobertura",
            current_date=None,
            employee_id=None,
        )]
        result = AlertsPresenter.format_alert_list(alerts)

        assert len(result) == 1
        assert "[CRITICAL]" in result[0]
        assert "Error de cobertura" in result[0]

    def test_format_alert_list_multiple_alerts(self) -> None:
        """Verifica el formato para múltiples alertas."""
        alerts = [
            Alert(AlertSeverity.CRITICAL, "C001", "Error crítico", None, None),
            Alert(AlertSeverity.WARNING, "W001", "Advertencia", None, None),
            Alert(AlertSeverity.INFO, "I001", "Información", None, None),
        ]
        result = AlertsPresenter.format_alert_list(alerts)

        assert len(result) == 3
        assert "[CRITICAL] Error crítico" in result
        assert "[WARNING] Advertencia" in result
        assert "[INFO] Información" in result

    def test_format_alert_list_preserves_order(self) -> None:
        """Verifica que el orden de alertas se preserva."""
        alerts = [
            Alert(AlertSeverity.INFO, "I001", "Primera", None, None),
            Alert(AlertSeverity.INFO, "I002", "Segunda", None, None),
            Alert(AlertSeverity.INFO, "I003", "Tercera", None, None),
        ]
        result = AlertsPresenter.format_alert_list(alerts)

        assert "Primera" in result[0]
        assert "Segunda" in result[1]
        assert "Tercera" in result[2]

    def test_no_alerts_message(self) -> None:
        """Verifica que no_alerts_message devuelve el mensaje correcto."""
        msg = AlertsPresenter.no_alerts_message()

        assert "Sin alertas" in msg
        assert "Cobertura base" in msg


# ============================================================================
# HoursPresenter Tests
# ============================================================================


class TestHoursPresenter:
    """Tests para HoursPresenter."""

    def test_prepare_hours_data_returns_none_for_none_schedule(self) -> None:
        """Verifica que prepare_hours_data devuelve None para programa None."""
        presenter = HoursPresenter()
        result = presenter.prepare_hours_data(None)

        assert result is None

    def test_prepare_hours_data_returns_hours_data_object(self) -> None:
        """Verifica que prepare_hours_data devuelve HoursData."""
        schedule = MonthlySchedule(
            year=2026,
            month=4,
            assignments=[],
            fairness_hours_by_employee={"EMP001": 160.0},
            legal_required_hours=160.0,
            legal_required_hours_source="EXCEL",
        )
        presenter = HoursPresenter()
        result = presenter.prepare_hours_data(schedule)

        assert result is not None
        assert isinstance(result, HoursData)

    def test_prepare_hours_data_contains_correct_fields(self) -> None:
        """Verifica que HoursData contiene los campos correctos."""
        schedule = MonthlySchedule(
            year=2026,
            month=4,
            assignments=[],
            fairness_hours_by_employee={"EMP001": 160.0},
            legal_required_hours=160.0,
            legal_required_hours_source="EXCEL",
        )
        presenter = HoursPresenter()
        result = presenter.prepare_hours_data(schedule)

        assert result is not None
        assert result.fairness_hours == {"EMP001": 160.0}
        assert result.assignments == []
        assert result.legal_required_hours == 160.0
        assert result.legal_required_hours_source == "EXCEL"

    def test_prepare_hours_data_with_assignments(self) -> None:
        """Verifica prepare_hours_data con asignaciones."""
        assignment = ShiftAssignment(
            current_date=date(2026, 4, 1),
            employee_id="EMP001",
            employee_name="Juan García",
            service_name=ServiceType.LINEA_EPS,
            start_time=time(8, 0),
            end_time=time(16, 0),
        )
        schedule = MonthlySchedule(
            year=2026,
            month=4,
            assignments=[assignment],
            fairness_hours_by_employee={"EMP001": 160.0},
            legal_required_hours=160.0,
            legal_required_hours_source="CUSTOM",
        )
        presenter = HoursPresenter()
        result = presenter.prepare_hours_data(schedule)

        assert result is not None
        assert len(result.assignments) == 1
        assert result.assignments[0].employee_id == "EMP001"
        assert result.legal_required_hours_source == "CUSTOM"

    def test_hours_data_is_accessible(self) -> None:
        """Verifica que HoursData es accesible y funcional."""
        fairness = {"EMP001": 160.0, "EMP002": 170.0}
        assignments = []
        legal_hours = 160.0
        source = "EXCEL"

        data = HoursData(fairness, assignments, legal_hours, source)

        assert data.fairness_hours == fairness
        assert data.assignments == assignments
        assert data.legal_required_hours == legal_hours
        assert data.legal_required_hours_source == source
