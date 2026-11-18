# 15: Cambio de precio con borrador abierto cuando el repuesto del borrador no está en el catálogo

**Tipo:** requisito parcial (caso límite). **Prioridad:** baja.

**Status:** implementado (2026-11-17). Decisión del usuario: tres opciones; "catálogo" crea el repuesto con el precio nuevo tras confirmar el resumen de alta.

**Blocked by:** None (can start immediately), una vez resuelta la decisión.

**Origen:** revisión de código del 2026-11-17, hallazgo A2. Corrige el ticket [05](05-repuestos-bot.md).

**Referencia:** [Especificación](../spec.md), sección "Repuestos desde el bot": "Con un borrador de presupuesto abierto: si el mensaje cambia el precio de un repuesto, el bot pregunta si el cambio va al catálogo, a este presupuesto o a ambos"; criterio de aceptación 4.

## Problema y requisito afectado

Si el Operador cambia el precio de un repuesto que está en el borrador abierto pero **todavía no existe en el catálogo** (por ejemplo, un repuesto nuevo cargado en este mismo borrador), el bot lo trata como "crear repuesto" y muestra el resumen de alta. Nunca ofrece las tres opciones (catálogo, este presupuesto, ambos), de modo que el Operador no puede corregir solo el renglón del presupuesto con ese mensaje.

## Pasos para reproducirlo

1. Dejar abierto un borrador con un repuesto que no está en el catálogo (por ejemplo, "Bomba de agua").
2. Enviar "la bomba de agua ahora sale 85 mil".

## Comportamiento actual y esperado

- **Actual (según lectura del código; no probé el recorrido por Telegram):** el bot muestra el alta de un repuesto nuevo y el renglón del borrador no se corrige.
- **Esperado:** el bot detecta el renglón en el borrador y pregunta el destino del cambio, con efectos separados:
  - **Este presupuesto:** corrige solo el renglón y actualiza el resumen.
  - **Catálogo** y **ambos:** crean el repuesto en el catálogo con el precio nuevo (tras confirmar el resumen) y, en "ambos", también corrigen el renglón.
  - Nada se guarda sin confirmación, y un botón obsoleto o repetido no aplica cambios distintos ni crea duplicados.

## Decisión pendiente

La especificación no dice qué significa "catálogo" cuando el repuesto no existe en él. La propuesta de arriba (crear el repuesto con el precio nuevo) es una interpretación. Confirmar con el usuario o, si prefiere, limitar la pregunta a "este presupuesto" / "crear en catálogo" / "ambos". No implementar hasta resolverlo.

## Criterios de aceptación

- [ ] Con un borrador abierto que contiene el repuesto, el cambio de precio pregunta el destino aunque el repuesto no esté en el catálogo.
- [ ] "Este presupuesto" corrige solo el renglón del borrador y no toca el catálogo.
- [ ] "Catálogo" no cambia el borrador y crea el repuesto solo tras confirmar.
- [ ] "Ambos" aplica las dos cosas de forma atómica.
- [ ] Cancelar no cambia nada. Un botón repetido u obsoleto no duplica ni aplica cambios distintos.
- [ ] Los repuestos que ya están en el catálogo mantienen el comportamiento actual.

## Pruebas necesarias

- Borrador con un repuesto no catalogado + cambio de precio: aparecen las tres opciones; cada una produce solo su efecto.
- Botón repetido y obsoleto.
- Con repuesto catalogado: sin cambios de comportamiento (regresión del criterio 4).
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Ninguna técnica. Bloqueado por la decisión del usuario descrita arriba.
