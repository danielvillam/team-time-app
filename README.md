# Automatización de Cuadros de Turno con Validación de Cobertura y Restricciones Operativas (team-time-app)

Aplicacion de escritorio en Python para automatizar la generacion mensual de turnos de empleados.
Convierte un proceso manual y propenso a errores en un flujo guiado, validado y trazable, con salida lista para operacion en Excel.

## 1. Descripcion breve

Este proyecto automatiza la generación mensual de turnos en entornos con alta complejidad operativa, donde la cobertura, las restricciones individuales y la consistencia del servicio no pueden fallar.
La solución reduce trabajo manual, valida reglas críticas antes de la operación y mantiene control sobre ajustes necesarios.

## 2. Problema

En el proceso anterior, el cuadro mensual se armaba manualmente en Excel.

Esto generaba varios dolores de negocio:

- Alto consumo de tiempo cada mes para consolidar turnos.
- Riesgo de errores humanos en reglas complejas (cobertura minima, almuerzos, cierres).
- Dificultad para aplicar restricciones individuales sin romper la operacion.
- Baja trazabilidad de cambios cuando habia ajustes de ultima hora.

Ademas, la complejidad no era solo administrativa: habia que equilibrar cobertura por servicio, restricciones personales y una distribucion razonable de horas entre empleados.
En la práctica, esto se comporta como un problema de asignación con múltiples restricciones simultáneas, donde pequeños cambios pueden romper la cobertura global.

## 3. Solucion

Se implemento una aplicacion en Python con interfaz grafica que automatiza el proceso de punta a punta:

- Lee la data operativa desde Excel.
- Genera automaticamente el cuadro mensual segun reglas configurables.
- Ejecuta validaciones de cobertura y consistencia antes de aprobar resultados.
- Permite ajustes manuales en tabla con recalculo y revalidacion.
- Exporta un archivo Excel final listo para uso operativo.

El enfoque combina automatizacion + control operativo: reduce trabajo manual sin perder capacidad de intervencion cuando el contexto del negocio lo requiere.

## 4. Impacto

Aunque los resultados pueden variar por volumen y complejidad, el impacto esperado del sistema es:

- Reducción drástica del tiempo requerido para construir el cuadro mensual.
- Menor tasa de errores operativos en cobertura y restricciones.
- Mayor claridad para supervision (alertas, estado, auditoria de cambios).
- Proceso mas escalable: crece mejor con mas empleados, servicios o reglas.
- Mejor mantenibilidad tecnica frente a soluciones puramente manuales en hojas de calculo.
- Disminución del riesgo operativo al prevenir errores antes de la ejecución real del turno.

## 5. Caracteristicas principales

- Generacion automatica de turnos por mes y anio.
- Validacion de reglas criticas de cobertura por servicio.
- Gestion de restricciones individuales (vacaciones, bloqueos horarios, no sabado, salidas anticipadas).
- Control de cobertura en ventanas de almuerzo y cierres operativos.
- Ajustes manuales en interfaz con recalculo y trazabilidad.
- Filtros por fecha y servicio para revision operativa.
- Exportacion a Excel con hojas de Resumen, Turnos, Alertas y Auditoria.

## 6. Arquitectura y enfoque tecnico

La solucion se construyo con una arquitectura modular para separar responsabilidades:

- Python como lenguaje principal para logica de planificacion y validacion.
- Motor de reglas (scheduler + validator) desacoplado de la interfaz.
- Capa UI en Tkinter para operacion diaria por usuarios no tecnicos.
- Presenters/mappers para aislar transformaciones de vista.
- Sincronizacion de tabla editable hacia el modelo con auditoria.

El motor de generación implementa un enfoque determinístico basado en reglas, seguido de validación y corrección iterativa para garantizar cumplimiento de restricciones críticas.

Stack tecnico relevante:

- `pandas` y `openpyxl` para lectura/escritura de Excel.
- Modelos de dominio tipados para reglas de negocio.
- Suite de pruebas automatizadas para escenarios criticos de scheduler, validator, loader y export.

Decision de diseno clave: enfoque basado en reglas explicitas, priorizando confiabilidad operativa y trazabilidad sobre optimizaciones complejas difíciles de auditar.

## 7. Demo de uso (flujo rapido)

1. Abrir la aplicacion.
2. Cargar el archivo Excel de entrada.
3. Seleccionar mes y anio.
4. Generar cuadro automaticamente.
5. Revisar alertas y estado de salud del plan.
6. Aplicar ajustes manuales si se requiere.
7. Exportar a Excel final para operacion.

## 8. Instalacion

### Requisitos

- Python 3.11 o superior
- Dependencias del archivo `requirements.txt`

### Entorno virtual e instalacion de dependencias

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Ejecucion

Windows:

```bash
python -m app.main
```

macOS / Linux:

```bash
python3 -m app.main
```

## 9. Formato de entrada (Excel)

Hojas requeridas:

- `empleados`: `id`, `nombre`, `activo`, `servicios`, `no_sabado`
- `restricciones`: `dia_semana`, `hora_inicio`, `hora_fin`, `tipo`, `motivo` y columna identificador (`empleado_id`, `auxiliar_id` o `employee_id`)
- `vacaciones`: `estado`, columna identificador y fecha en formato `fecha` o rango `fecha_inicio` / `fecha_fin`
- `parametros`: `clave`, `valor` (debe incluir `horas_obligatorias_mes`)

Hojas opcionales:

- `festivos`: `fecha`

Notas operativas:

- `V` en vacaciones se interpreta como vacaciones.
- `OFF`, `NO`, `LIBRE` se interpretan como no disponible.
- Se pueden definir limites globales de sabado con:
  - `sabado_min_empleados`
  - `sabado_max_empleados`

## 10. Futuras mejoras

- Incorporar optimizacion mas avanzada (heuristicas/metaheuristicas) para escenarios de alta complejidad.
- Exponer la solucion como aplicacion web para operacion multiusuario.
- Integrar base de datos para historico, trazabilidad y analitica.
- Agregar indicadores de gestion (SLA de cobertura, equidad por periodo, tendencias de alertas).
- Habilitar configuracion de reglas por unidad operativa sin tocar codigo.

## 11. Decisiones técnicas relevantes

- Se priorizó un enfoque basado en reglas explícitas en lugar de optimización pura para mantener control y auditabilidad.
- La lógica de negocio se desacopló completamente de la interfaz para facilitar pruebas y evolución del sistema.
- Se eligió una aplicación de escritorio para reducir fricción operativa frente a soluciones web innecesarias.
- Se implementó validación previa a exportación para evitar errores en producción.

## Pruebas

Para ejecutar la suite:

Windows:

```bash
python -m pytest -q
```

macOS / Linux:

```bash
python3 -m pytest -q
```