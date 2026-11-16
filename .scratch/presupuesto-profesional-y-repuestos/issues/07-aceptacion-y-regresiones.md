# 07: Recorrido de aceptación y regresiones

**Objetivo / Qué construir:** verificar en el PC, con datos de prueba, el recorrido completo del presupuesto del Excel y las regresiones, y registrar qué se verificó realmente.

**Status:** en progreso; falta completar la comprobación por teclado del criterio 11 en todos los tamaños y modos. Despliegue pendiente del ticket 08.

**Blocked by:** [01](01-observaciones.md) a [06](06-ficha-y-exportacion.md).

**Referencia:** [Especificación](../spec.md), sección "Criterios de aceptación".

## Condición

No arrancar el bot real en el PC: Telegram da `Conflict` con la notebook. El recorrido de Telegram se verifica con pruebas automáticas en el PC, o en la notebook después del ticket 08. La web se puede verificar en el PC con una base de prueba, no con `db.sqlite3` desactualizada tratada como real.

## Criterios de aceptación

- [ ] Criterios 1 a 11 de la especificación cubiertos por pruebas automáticas o verificación manual, indicando cuál en cada caso. El criterio 11 tiene cobertura parcial de teclado; ver matriz.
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
- Uso por teclado: en modo oscuro a 320 px y modo híbrido a 390 px se completó alta, edición y eliminación recorriendo campos y acciones con Tab y confirmando con Enter; el foco visible se comprobó en campos y botones.
- El primer vistazo a 768 px encontró el botón “Nuevo repuesto” comprimido. Se ajustó la cabecera para apilarse en tablet; se repitió la captura y el botón quedó legible sin desbordamiento.
- README actualizado con `/repuesto`, observaciones, campos opcionales, `TALLER_SIGNATURE_PATH` y columnas adicionales de exportación.
- No se usó `db.sqlite3`/`media/` del PC como datos reales. El original Excel y la firma real no estaban disponibles; la firma se verificó con pruebas de sustitución y fallback. No se inició Telegram real ni se desplegó en la notebook: eso sigue sujeto al ticket 08 y a la autorización explícita indicada allí.
- Capturas y descargas de prueba (no contienen datos reales): `C:\Users\nioqu\AppData\Local\Temp\opencode\acceptance-evidence-20261116`.

#### Matriz de evidencia para criterios 1–11

| Criterio | Evidencia |
| --- | --- |
| 1 | Automatizadas: `BudgetModelAndWebTests.test_confirming_new_ai_vehicle_creates_vehicle_budget_and_catalog_together` y `test_professional_pdf_contains_budget_details_and_omits_customer_phone`; PDF equivalente generado y revisado visualmente en SQLite temporal. No se llamó a Telegram/OpenAI real. |
| 2 | Alta de catálogo en la confirmación cubierta por `test_confirming_new_ai_vehicle_creates_vehicle_budget_and_catalog_together`; listado web y orden por `PartWebTests.test_list_is_alphabetical_with_price_date_and_current_page`. |
| 3 | Cambio de precio sin mutar presupuesto/PDF cubierto por `PartWebTests.test_edit_price_updates_timestamp_and_leaves_budgets_untouched` y pruebas de cambio de precio del bot; cancelación e idempotencia en `test_repuestos_bot.py`. |
| 4 | Alcances catálogo / borrador / ambos y callbacks obsoletos cubiertos por `PartBotTests.test_open_draft_catalog_only_leaves_draft_untouched`, `test_open_draft_budget_only_fixes_row_and_refreshes_summary`, `test_open_draft_both_applies_both_and_draft_stays_recoverable` y `test_old_scope_button_is_stale_after_scope_summary`. |
| 5 | Alta, edición, borrado, duplicados y CSRF cubiertos por la clase `PartWebTests`; coincidencias parecidas y selección explícita por `test_repuestos_bot.py`. |
| 6 | Sugerencias y campos opcionales cubiertos por `TelegramVehicleFlowTests` (sugerir/aceptar, reemplazo explícito, carga guiada y escritura al confirmar). |
| 7 | Operaciones guiadas sin IA cubiertas por `PartBotTests.test_repuesto_command_covers_the_three_operations_without_ai` y los recorridos guiados de presupuesto/vehículo; observaciones y campos opcionales también se verifican en `tests.py`. |
| 8 | Fallback de firma, firma configurada y datos opcionales ausentes cubiertos por `BudgetModelAndWebTests.test_pdf_omits_missing_optional_details_and_uses_configured_signature`; la firma se dejó sin configurar en el PDF de muestra temporal. |
| 9 | Ficha y neutralización/columnas CSV cubiertas por `ExportDataTests.test_optional_vehicle_details_and_observations_are_appended_and_formula_safe` y `test_vehicle_detail_displays_optional_fields_and_budget_observations_but_omits_empty_values`; ZIP descargado y encabezados inspeccionados. |
| 10 | Suite completa (**169/169**), `manage.py check`, `makemigrations --check --dry-run`, descarga temporal de PDF histórico y regresión de versiones/PDF en `BudgetModelAndWebTests.test_revision_keeps_previous_snapshot_and_both_pdfs_downloadable`. |
| 11 | Revisión visual Playwright de Repuestos, sus formularios y ficha en híbrido/oscuro a 320/390/768/1280 px; cero desbordamiento. Uso CRUD por teclado con Tab/Enter comprobado a 320 px oscuro y 390 px híbrido, además de foco visible y contraste medido. **Parcial:** no se comprobó el CRUD por teclado a 768/1280 px ni las combinaciones oscuro-390/768/1280 e híbrido-320/768/1280; el criterio exige todos los tamaños y ambos modos. |
