# 05: Repuestos desde el bot

**Objetivo / Qué construir:** permitir consultar, crear y cambiar el precio de repuestos desde Telegram en lenguaje natural, con confirmación explícita, y con `/repuesto` como respaldo guiado.

**Status:** completado (implementado y verificado localmente en el ticket 07). La revisión del 2026-11-17 encontró correcciones en los tickets [11](11-reglas-repuestos-unificadas-web-bot.md) y [15](15-cambio-de-precio-con-repuesto-no-catalogado.md).

**Blocked by:** None (can start immediately). Conviene coordinarlo con [01](01-observaciones.md) porque ambos tocan la extracción IA.

**Referencia:** [Especificación](../spec.md), sección "Repuestos desde el bot".

## Alcance

- **Intención del mensaje:** la IA la clasifica como presupuesto, crear repuesto, cambiar precio o consultar precio. Si no es clara, el bot pregunta. Solo se envía el texto del mensaje, como hoy.
- **Consulta:** el bot responde el último precio y la fecha, como referencia histórica.
- **Crear o cambiar:** resumen con Confirmar / Cancelar. La confirmación usa una clave propia, es idempotente y un botón obsoleto no aplica nada.
- **Nombres parecidos:** si coinciden con uno o más repuestos sin ser exactos, el bot ofrece elegir uno o crear uno nuevo.
- **Con un borrador de presupuesto abierto:** un cambio de precio pregunta si va al catálogo, a este presupuesto o a ambos. Solo catálogo no toca el borrador. Este presupuesto corrige el renglón y refresca el resumen.
- **Comando `/repuesto`** guiado para consultar, crear y cambiar precio sin IA.
- Se mantiene la actualización del catálogo al confirmar presupuestos. El bot no renombra ni elimina.

## Criterios de aceptación

- [ ] "¿Cuánto tengo el kit de embrague?" responde el precio y la fecha, sin modificar nada.
- [ ] "El kit de embrague ahora sale 1.450.000" → Confirmar actualiza el precio. Cancelar no cambia nada. Repetir el botón no duplica.
- [ ] "Agregá repuesto bomba de agua 85 mil" crea el repuesto al confirmar. Un nombre existente o parecido pide elegir.
- [ ] Con borrador abierto, cada una de las tres opciones produce solo su efecto, y el borrador persistido sigue recuperable.
- [ ] Un mensaje de presupuesto sigue funcionando como hoy, sin preguntas de intención redundantes.
- [ ] Con la IA deshabilitada o caída, `/repuesto` permite las tres operaciones.
- [ ] Una cuenta no autorizada no puede consultar ni modificar.
- [ ] Pruebas automáticas nuevas. La suite completa y `manage.py check` pasan.

## Límites

Sin renombrar ni eliminar desde el bot, sin historial de precios y sin consulta a proveedores.
