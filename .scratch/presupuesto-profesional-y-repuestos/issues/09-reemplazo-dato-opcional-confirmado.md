# 09: El reemplazo confirmado de un dato opcional no se guarda

**Tipo:** error. **Prioridad:** alta (bloquea el uso: el presupuesto no se puede confirmar).

**Status:** resuelto (2026-11-17, commit 3410714). Pruebas: `test_confirmed_optional_replacement_is_saved_with_budget` y `test_unconfirmed_optional_replacement_is_rejected_without_saving_budget`.

**Blocked by:** None (can start immediately).

**Origen:** revisión de código del 2026-11-17, hallazgo C1. Corrige el ticket [02](02-datos-opcionales-cliente-vehiculo.md).

**Referencia:** [Especificación](../spec.md), sección "Datos opcionales de cliente y vehículo" y criterio de aceptación 6.

## Problema y requisito afectado

La especificación dice: "Dato opcional que ya existe y es distinto: el bot pide confirmación explícita antes de reemplazarlo". El bot sí pregunta ("Reemplazar" / "Conservar registrados"), pero cuando el Operador elige **Reemplazar** y confirma el presupuesto, la escritura del dato nuevo rechaza el reemplazo con "El dato … ya existe y requiere confirmación". La confirmación del Operador se registra en el borrador, pero la operación que guarda el dato nunca la recibe.

## Pasos para reproducirlo

1. Registrar un vehículo con color "Negra" (por ejemplo, patente AF812QO).
2. Enviar en lenguaje natural un presupuesto completo para "la Ranger blanca AF812QO" (con repuestos y mano de obra).
3. El bot muestra "color: Negra → Blanca" y pregunta si reemplazar. Pulsar **Reemplazar**.
4. Revisar el resumen y pulsar **Confirmar**.

## Comportamiento actual y esperado

- **Actual (según lectura del código del bot):** el presupuesto no se confirma y el Operador recibe un mensaje de error. En una corrección de un presupuesto pendiente, el mensaje de error dice que "el presupuesto ya no está pendiente", lo que es engañoso. A nivel de función lo reproduje ejecutando la escritura de datos opcionales con un vehículo en memoria con color "Negra" y el valor "Blanca": lanza `ValueError`. **No** recorrí el flujo completo por Telegram.
- **Esperado:** con **Reemplazar** confirmado, el presupuesto se confirma y el dato nuevo reemplaza al anterior en la misma transacción. Con **Conservar registrados**, el dato anterior se mantiene y el presupuesto se confirma. Sin confirmación explícita, nunca se reemplaza nada (se conserva la protección actual).

## Criterios de aceptación

- [ ] Reemplazar color, dirección o CUIT con confirmación explícita guarda el valor nuevo al confirmar el presupuesto.
- [ ] Sin confirmación explícita, un valor distinto sigue sin reemplazar nada y el error es claro.
- [ ] "Conservar registrados" confirma el presupuesto sin tocar el dato existente.
- [ ] Descartar o cancelar después de elegir "Reemplazar" no modifica el vehículo.
- [ ] Una confirmación repetida del mismo presupuesto no duplica el presupuesto ni vuelve a escribir el dato.
- [ ] Si falla cualquier parte de la confirmación, ni el presupuesto ni el dato se guardan (misma transacción).
- [ ] El mensaje de error de una corrección no dice "ya no está pendiente" cuando la causa es otra.
- [ ] Los datos obligatorios (patente, marca, modelo, tipo, nombre y teléfono) siguen sin reemplazarse por contradicción.

## Pruebas necesarias

- **Prueba de punta a punta** (la que faltó): vehículo con color "Negra" → mensaje con color "Blanca" → "Reemplazar" → Confirmar → el vehículo queda con "Blanca" y existe el presupuesto. Debe llegar hasta la escritura real, no solo al resumen.
- Igual para dirección y CUIT, y con corrección de un presupuesto pendiente (nueva versión).
- "Conservar registrados" y Cancelar/Descartar: el vehículo no cambia.
- Confirmación repetida (botón obsoleto): un solo presupuesto y un solo cambio.
- Contradicción en un dato obligatorio: no reemplaza nada.
- Regresión: la suite completa, `manage.py check` y `makemigrations --check` pasan.

## Dependencias

Ninguna. El ticket [10](10-borrador-ia-datos-opcionales-corregibles.md) usa este para su prueba de punta a punta.
