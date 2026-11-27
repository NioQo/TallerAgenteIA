# 12: `/vehiculo` no pide color, dirección ni CUIT al aceptar la sugerencia del cliente

**Tipo:** requisito incumplido. **Prioridad:** media.

**Status:** resuelto (2026-11-17, commit 96a5f5a). Pruebas: `test_accepting_customer_suggestion_prompts_for_color_before_saving`, `..._can_skip_color_and_saves_without_it` y `test_stale_or_unauthorized_suggestion_callback_cannot_create_vehicle`.

**Blocked by:** None (can start immediately).

**Origen:** revisión de código del 2026-11-17, hallazgo C4. Corrige el ticket [02](02-datos-opcionales-cliente-vehiculo.md).

**Referencia:** [Especificación](../spec.md), secciones "Datos opcionales de cliente y vehículo" y "Flujo guiado" ("`/vehiculo`: después del teléfono, pide color, dirección y CUIT, cada uno con un botón «Omitir». Si el cliente coincide por nombre con otro ya registrado, sugiere sus datos").

## Problema y requisito afectado

En `/vehiculo`, cuando el nombre del cliente coincide con el de otro vehículo y el Operador acepta la sugerencia, el vehículo se registra de inmediato con tipo, teléfono, dirección y CUIT del cliente existente. **Nunca se pregunta el color**, que es un dato del vehículo y no del cliente. Es el caso para el que se pensó la sugerencia (los patrulleros de la Municipalidad).

## Pasos para reproducirlo

1. Tener registrado un vehículo de "Municipalidad del Pilar" con sus datos.
2. Ejecutar `/vehiculo` y cargar patente, marca y modelo de otro vehículo, y el nombre del cliente "Municipalidad del Pilar".
3. Aceptar los datos sugeridos del cliente.

## Comportamiento actual y esperado

- **Actual (según lectura del código del bot):** el vehículo se guarda sin color y el flujo termina. No ejecuté el bot.
- **Esperado:** tras aceptar la sugerencia, el flujo pide el **color** con botón "Omitir". La dirección y el CUIT quedan con los datos sugeridos (el Operador puede corregirlos antes de guardar, según la sugerencia). Si el Operador corrige la sugerencia en lugar de aceptarla, el flujo sigue con los pasos normales.

## Criterios de aceptación

- [ ] Al aceptar la sugerencia, se pide el color con botón "Omitir" antes de guardar.
- [ ] "Omitir" guarda el vehículo sin color y sin bloquear el registro.
- [ ] La dirección y el CUIT sugeridos se guardan o se pueden corregir, y nunca se copian sin que el Operador acepte la sugerencia.
- [ ] El camino sin sugerencia (cliente nuevo) mantiene los pasos de color, dirección y CUIT con "Omitir".
- [ ] Un botón de la sugerencia obsoleto o repetido no crea vehículos duplicados ni cambia datos distintos.
- [ ] La cuenta de Telegram no autorizada sigue sin poder usar los botones.

## Pruebas necesarias

- Aceptar la sugerencia → paso de color → color informado → vehículo con color.
- Aceptar la sugerencia → "Omitir" → vehículo sin color.
- Corregir la sugerencia → flujo normal.
- Botón repetido u obsoleto: un solo vehículo.
- Cuenta no autorizada rechazada.
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Ninguna.
