# 04: Corregir y duplicar desde la web

**Objetivo / Qué construir:** las acciones **Corregir** y **Duplicar**, que abren el documento editable del ticket 03 precargado.

**Status:** hecho (2026-12-06).

**Blocked by:** [03](03-nuevo-presupuesto-web.md).

**Referencia:** [Especificación](../spec.md), secciones "Corregir" y "Duplicar". Glosario: presupuesto duplicado, versión de presupuesto.

## Alcance

- **Corregir** (solo versión vigente de un presupuesto pendiente): formulario con todos los datos; patente bloqueada; aviso de que se creará la versión N+1 y la anterior quedará histórica; al emitir, corrección con número y PDF propios mediante el módulo del ticket 01.
- **Duplicar** (cualquier presupuesto, estado o versión): formulario precargado; patente editable para usarlo en otro vehículo; repuestos del catálogo con el precio de venta actual y la marca "En el original: $X" cuando difiere; resultado independiente (versión 1, pendiente, sin vínculo).
- La revisión antes de emitir indica qué presupuesto se corrige o desde cuál se duplicó.

## Criterios de aceptación

- [ ] Corregir crea la versión siguiente y deja la anterior como histórica, igual que el bot.
- [ ] Si mientras se corregía el presupuesto fue corregido o aprobado (por ejemplo desde el bot), emitir se rechaza con un mensaje claro.
- [ ] Corregir no aparece (ni se acepta por POST) en presupuestos no pendientes o no vigentes.
- [ ] Duplicar un presupuesto viejo toma los precios actuales del catálogo y marca los que cambiaron; los no catalogados conservan su precio.
- [ ] Duplicar a otra patente (registrada o nueva) funciona.
- [ ] El duplicado no queda vinculado al original (no aparece como versión).
- [ ] Pruebas automáticas nuevas; suite completa y `manage.py check` pasan.

## Límites

Sin cambiar la patente en una corrección.
