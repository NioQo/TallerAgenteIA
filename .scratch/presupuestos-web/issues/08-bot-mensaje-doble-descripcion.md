# 08: Bot: mensaje doble tras la descripción

**Objetivo / Qué construir:** que en `/presupuesto`, después de escribir la descripción, el bot pida solo el nombre del primer repuesto.

**Status:** hecho (2026-12-06).

**Blocked by:** None (can start immediately). Conviene hacerlo junto al ticket [01](01-logica-emision-compartida.md), que toca el mismo archivo.

## Problema

En `tallerweb/management/commands/runbot.py` (alrededor de las líneas 810-817), después de la descripción se envían dos mensajes seguidos: "Escribe el nombre del primer repuesto." y "Escribe la cantidad…". La segunda línea quedó fuera del `else`.

## Criterios de aceptación

- [ ] Tras la descripción, el bot envía un solo mensaje pidiendo el primer repuesto (o el que corresponda si el borrador ya tenía repuestos).
- [ ] Prueba automática que lo cubre; suite completa pasa.
