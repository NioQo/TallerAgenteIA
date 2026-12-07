# 01: Lógica de emisión compartida entre bot y web

**Objetivo / Qué construir:** sacar de `tallerweb/management/commands/runbot.py` la lógica de validar y emitir presupuestos (nuevo y corrección) a un módulo de servicios sin dependencia de Telegram, para que el bot y la web emitan exactamente igual.

**Status:** hecho (2026-12-06).

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), secciones "Reglas al emitir" y "Corregir".

## Alcance

- Nuevo módulo (por ejemplo `tallerweb/budgets.py`), síncrono, con:
  - validación de los datos del presupuesto (hoy `validate_budget_data`),
  - emisión de presupuesto nuevo (hoy `save_budget`): alta del vehículo si hace falta, datos opcionales del vehículo, numeración, presupuesto y renglones, catálogo de precios (`update_catalog_prices`), PDF; todo atómico e idempotente por clave de confirmación,
  - emisión de corrección (hoy `save_budget_revision`) con sus reglas (solo pendiente vigente),
  - total del presupuesto y utilidades de dinero que hoy viven en el bot.
- La emisión acepta también **actualizar datos del vehículo** registrado (no solo completar opcionales vacíos), para usarlo desde la web en el ticket 03. El bot sigue usándolo como hoy.
- El bot llama al módulo (con `sync_to_async` donde corresponda). Sin cambios visibles en el bot.
- Las vistas `decide_budget` y `complete_work` pueden pasar su lógica al mismo módulo si simplifica el ticket 02 (agregar "volver a pendiente").

## Criterios de aceptación

- [x] El bot crea y corrige presupuestos igual que antes: mismas respuestas, mismos números, mismo PDF, mismo catálogo.
- [x] Toda la suite existente pasa sin modificar lo que prueba (solo se ajustan imports o rutas de parcheo si es inevitable).
- [x] Sin pruebas propias del módulo (Q32): se prueba a través de los handlers del bot. Si falta cobertura de emisión nueva, corrección, idempotencia, rechazo de corrección no pendiente o no vigente, o rollback si falla el PDF, se agrega como prueba de handler del bot. La actualización de datos del vehículo se prueba por HTTP en el ticket 03.
- [x] `manage.py check` pasa.

## Límites

Sin cambios de comportamiento ni de modelos. No toca la IA.

## Comments

- 2026-12-06: Hecho. Módulo `tallerweb/budgets.py` (`issue_budget`, `issue_revision`, `validate_budget_data`,
  `update_catalog_prices`, `budget_total`, `money`, `format_money`). El bot conserva sus nombres
  (`save_budget`, `save_budget_revision`) envolviendo el módulo con `sync_to_async`. La emisión acepta
  `vehicle_updates` (datos registrados del vehículo, nunca la patente), sin uso todavía: se prueba por HTTP en 03.
  Pruebas de handler nuevas en `tallerweb/test_emision_bot.py`.
- Pendiente para 04: `issue_revision` **no** es idempotente por clave (igual que antes; el bot lo cubre
  consultando la clave antes de llamar). La corrección desde la web debe agregarlo con su prueba HTTP.
- Pendiente para 03: no hay vista previa de solo lectura (número que tendrá, cambios de vehículo y de catálogo);
  Revisar la necesita.
- No se movieron `decide_budget` ni `complete_work` (opcional; queda para 02 si conviene).
