# 18: Con la IA caída, el aviso no indica `/repuesto`

**Tipo:** error. **Prioridad:** baja. Encontrado por la prueba del caso 6 del ticket [16](16-cobertura-de-pruebas-pendiente.md).

**Status:** resuelto (2026-11-17). El aviso de IA caída ahora menciona `/repuesto` y se quitó `@expectedFailure` de la prueba.

**Especificación:** "La caída de la IA no impide completar un presupuesto" y "Respaldo sin IA: `/repuesto`".

## Comportamiento actual

Si `extract_budget` falla al recibir un mensaje de lenguaje natural, `collect_ai_budget` (`runbot.py`, bloque `except Exception`) responde: "No pude interpretar el mensaje con IA. El borrador sigue intacto; … enviar /presupuesto para continuar manualmente…". No menciona `/repuesto`, así que quien quería consultar, crear o cambiar el precio de un repuesto no sabe cuál es el camino sin IA. Los datos no se pierden ni se modifican (eso ya está probado).

## Pasos para reproducir

1. Deshabilitar la IA (`OPENAI_ENABLED` desactivado) o simular que `extract_budget` lanza una excepción.
2. Enviar al bot "poné el kit de embrague en 1450000".
3. La respuesta no incluye `/repuesto`.

## Esperado

El aviso menciona también `/repuesto` como respaldo sin IA para el catálogo de precios.

## Criterios de aceptación

- [ ] El aviso de IA caída incluye `/repuesto`.
- [ ] Se quita `@expectedFailure` de `test_the_reply_points_to_repuesto_to_continue_without_ai` en `tallerweb/test_cobertura_especificacion.py`.
