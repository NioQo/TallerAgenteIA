# 16: Pruebas faltantes de comportamientos de la especificación

**Tipo:** cobertura. **Prioridad:** media. No es un error confirmado: son comportamientos que la especificación exige y que hoy no tienen una prueba que los demuestre. Si alguna de estas pruebas falla, se abre un ticket de error aparte.

**Status:** hecho (2026-11-17). Pruebas en `tallerweb/test_cobertura_especificacion.py`. Caso 7 cubierto con pruebas web y de capa de servicio, más las del bot ya existentes. Caso 6 encontró un error: [18](18-ia-caida-no-indica-repuesto.md), ya resuelto y sin `expectedFailure`.

**Blocked by:** [09](09-reemplazo-dato-opcional-confirmado.md) y [10](10-borrador-ia-datos-opcionales-corregibles.md), para no escribir pruebas del mismo flujo dos veces. Los casos que no tocan datos opcionales pueden empezar de inmediato.

**Origen:** revisión de código del 2026-11-17, sección de huecos de pruebas. Verifiqué por búsqueda en las pruebas del repositorio que no hay coincidencias para los casos de abajo (por ejemplo, ninguna prueba contiene "Se agregará" ni "dos discos"; la prueba de firma solo usa una ruta inexistente).

**Referencia:** [Especificación](../spec.md), criterios de aceptación 6, 7, 8 y 5, y las secciones citadas en cada caso.

## Casos a cubrir

1. **"Se agregará: color Blanca" y descarte.** Spec: "el resumen muestra «Se agregará: color Blanca» y se guarda **al confirmar** el presupuesto. Descartar o cancelar no guarda nada". Probar el texto del resumen, que confirmar guarda el dato y que descartar y cancelar no modifican el vehículo.
2. **Precio unitario o total ambiguo.** Spec: "Si el mensaje es ambiguo (por ejemplo, «dos discos por 100 mil»), se sigue preguntando si el precio es unitario o total". Probar la validación determinista: un repuesto con cantidad mayor que 1 y precio de total no se calcula sin aclaración, y una cantidad omitida vale 1.
3. **Firma ilegible.** Spec: "Si la firma no está disponible, el PDF sale con una línea para firmar". Probar con un archivo corrupto, vacío o que no es imagen: el PDF se genera con la línea para firmar y sin error. La prueba actual solo cubre una ruta inexistente.
4. **Repuesto eliminado.** Spec: "Un repuesto eliminado deja de sugerirse" y criterio 5. Probar que, tras eliminarlo en la web, el bot no lo sugiere ni lo ofrece como coincidencia, y que los presupuestos y PDF existentes no cambian.
5. **Observación demasiado larga en el flujo guiado.** Spec: "Deben rechazar con un mensaje claro y no truncar en silencio". Probar el rechazo en `/presupuesto` para repuestos y mano de obra.
6. **IA caída en un mensaje sobre repuestos.** Spec: "La caída de la IA no impide completar un presupuesto" y "Respaldo sin IA: `/repuesto`". Probar que, ante un fallo de la IA con un mensaje de repuestos, el bot indica cómo continuar con `/repuesto` y no pierde ni modifica datos.
7. **Alta concurrente o repetida de repuesto** (si no la cubre el ticket [11](11-reglas-repuestos-unificadas-web-bot.md)).

## Criterios de aceptación

- [ ] Cada caso tiene al menos una prueba automática que falla si el comportamiento se rompe.
- [ ] Las pruebas no llaman a la IA, a Telegram ni a la red.
- [ ] Si una prueba nueva descubre un error, se registra en un ticket aparte con pasos para reproducirlo y no se corrige silenciosamente aquí.
- [ ] La suite completa, `manage.py check` y `makemigrations --check` pasan.

## Dependencias

Ver "Blocked by".
