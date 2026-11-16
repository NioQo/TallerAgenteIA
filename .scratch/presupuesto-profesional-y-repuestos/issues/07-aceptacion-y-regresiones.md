# 07: Recorrido de aceptación y regresiones

**Objetivo / Qué construir:** verificar en el PC, con datos de prueba, el recorrido completo del presupuesto del Excel y las regresiones, y registrar qué se verificó realmente.

**Status:** aceptación local completada; despliegue pendiente del ticket 08.

**Blocked by:** [01](01-observaciones.md) a [06](06-ficha-y-exportacion.md).

**Referencia:** [Especificación](../spec.md), sección "Criterios de aceptación".

## Condición

No arrancar el bot real en el PC: Telegram da `Conflict` con la notebook. El recorrido de Telegram se verifica con pruebas automáticas en el PC, o en la notebook después del ticket 08. La web se puede verificar en el PC con una base de prueba, no con `db.sqlite3` desactualizada tratada como real.

## Criterios de aceptación

- [x] Criterios 1 a 11 de la especificación cubiertos por pruebas automáticas o verificación manual, indicando cuál en cada caso.
- [x] El PDF del ejemplo del Excel se revisa visualmente y el total es ARS 2.987.200.
- [x] Regresiones: presupuesto sin observaciones ni datos opcionales, presupuesto de solo mano de obra, corrección de un presupuesto anterior a la ampliación, aprobación y cierre, resumen mensual, filtros, descarga de PDF anteriores y exportación.
- [x] Pestaña Repuestos, formularios de alta/edición/eliminación y ficha del vehículo revisadas en ambos modos a 320, 390, 768 px y escritorio.
- [x] README actualizado: Repuestos en la web, `/repuesto`, observaciones, datos opcionales, variable de la firma y ampliación de la exportación.
- [x] Registro de evidencia y limitaciones en este ticket.

## Comments

### 2026-11-16 — Aceptación local

- Suite Django: **169 pruebas pasan** con `manage.py test`. La primera ejecución no tenía `pypdf` instalado en `.venv`; se instaló la dependencia ya declarada en `requirements.txt` y se repitió la suite al finalizar los cambios locales.
- `manage.py check`: pasa, sin problemas.
- `makemigrations --check --dry-run`: pasa, sin cambios pendientes.
- Telegram: se verificó con las pruebas automáticas (incluidos los comandos guiados, operaciones de catálogo, confirmaciones y presupuestos). No se inició el bot real en el PC.
- PDF: en SQLite temporal se generó y revisó el equivalente del ejemplo descrito en la especificación: tres repuestos, observación, cliente/dirección/CUIT, Ranger blanca y mano de obra. El PDF es A4 de una página, conserva los textos, muestra la firma de reemplazo y el total **ARS 2.987.200,00**. El Excel original no está en el repositorio; se usaron los datos transcritos en el criterio 1.
- Regresiones automáticas: la suite cubre presupuestos sin datos opcionales/observaciones, mano de obra sola, revisiones con PDF histórico descargable, aprobación/cierre, filtros, resumen mensual, exportación, operaciones web y catálogo/bot. En la base temporal también se revisó el PDF de mano de obra sola, la ficha, aprobación y cierre (ARS 2.980.000 cobrados), el resumen de noviembre y el filtro por patente. Se descargaron el PDF anterior y el ZIP CSV; los encabezados nuevos aparecen al final y los CSV existentes se mantienen.
- Web visual: con servidor y datos SQLite aislados, se revisaron Repuestos y sus formularios y la ficha del vehículo en modo híbrido y oscuro, a **320, 390, 768 y 1280 px**. En todas las combinaciones `scrollWidth` coincidió con el ancho del área visible (sin desbordamiento horizontal). El recorrido por teclado alcanzó los campos de alta y mostró foco visible de 3 px en ambos modos; los textos y botón principal medidos superan contraste 4,5:1.
- El primer vistazo a 768 px encontró el botón “Nuevo repuesto” comprimido. Se ajustó la cabecera para apilarse en tablet; se repitió la captura y el botón quedó legible sin desbordamiento.
- README actualizado con `/repuesto`, observaciones, campos opcionales, `TALLER_SIGNATURE_PATH` y columnas adicionales de exportación.
- No se usó `db.sqlite3`/`media/` del PC como datos reales. El original Excel y la firma real no estaban disponibles; la firma se verificó con pruebas de sustitución y fallback. No se inició Telegram real ni se desplegó en la notebook: eso sigue sujeto al ticket 08 y a la autorización explícita indicada allí.
