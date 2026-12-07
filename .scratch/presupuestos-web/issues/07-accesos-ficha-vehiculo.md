# 07: Accesos desde la ficha del vehículo

**Objetivo / Qué construir:** conectar la ficha del vehículo con la nueva sección.

**Status:** hecho (2026-12-06).

**Blocked by:** [03](03-nuevo-presupuesto-web.md), [05](05-editar-vehiculo-y-patentes-anteriores.md).

**Referencia:** [Especificación](../spec.md), sección "Ficha del vehículo".

## Alcance

- Botón **Nuevo presupuesto para este vehículo**: abre el documento editable con la patente y los datos cargados.
- En cada presupuesto del historial: **Corregir** (si corresponde), **Duplicar** y un enlace para verlo en la sección Presupuestos.
- La ficha conserva lo que ya tiene (aprobar, rechazar, cerrar trabajo, PDF) y suma **Volver a pendiente** con las mismas reglas que la sección.
- Revisar que el enlace "Editar vehículo" del ticket 05 y el del formulario de presupuesto lleven al mismo lugar.

## Criterios de aceptación

- [ ] Desde la ficha se puede crear, corregir y duplicar, con el mismo resultado que desde la sección.
- [ ] Las acciones de estado dan el mismo resultado en la ficha y en la sección.
- [ ] Pruebas automáticas nuevas; suite completa y `manage.py check` pasan.

## Límites

Sin rediseño de la ficha.
