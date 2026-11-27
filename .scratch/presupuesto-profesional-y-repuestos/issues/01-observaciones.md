# 01: Observaciones por renglón

**Objetivo / Qué construir:** permitir una Observación opcional en cada repuesto y en la mano de obra de un presupuesto. Se carga en lenguaje natural y en el flujo guiado, y se muestra en el resumen del bot antes de confirmar.

**Status:** cerrado (2026-11-27) por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad.

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), secciones "Observaciones", "Cálculo" y "Flujo guiado".

## Alcance

- Guardar la observación opcional por repuesto presupuestado y para la mano de obra, con una migración compatible: los presupuestos existentes quedan sin observación.
- **IA:** extraer observaciones del mensaje ("…, observación: rectificado de volante…") y corregirlas puntualmente con `merge_correction`, sin perder otros datos.
- **IA:** un renglón sin cantidad mencionada vale 1. Las ambigüedades entre precio unitario y total se siguen preguntando.
- **Flujo guiado `/presupuesto`:** paso "Observación (opcional)" con botón "Sin observación" después del precio de cada repuesto y del importe de mano de obra.
- Mostrar las observaciones en el borrador IA y en el resumen previo a confirmar.
- `/corregir` y la corrección por número `P-000000` conservan las observaciones existentes y permiten cambiarlas. Corregir crea una nueva versión.
- La observación no se guarda en el Catálogo de precios.

## Criterios de aceptación

- [ ] Un mensaje con observación en un renglón la muestra en el resumen y la persiste al confirmar.
- [ ] Un renglón sin cantidad mencionada se toma como 1. "Dos discos por 100 mil" sigue pidiendo aclaración.
- [ ] El flujo guiado permite cargar u omitir la observación por renglón y en la mano de obra.
- [ ] Una corrección de la observación crea una nueva versión y la anterior no cambia.
- [ ] Los presupuestos anteriores se leen sin observación y se pueden corregir.
- [ ] Largo máximo validado con mensaje claro, sin truncar en silencio.
- [ ] Pruebas automáticas nuevas. La suite completa, `manage.py check` y `makemigrations --check` pasan.

## Límites

El PDF se rediseña en el ticket 03. La ficha web y la exportación, en el 06.
