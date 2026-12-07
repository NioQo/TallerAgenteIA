# 06: Unificar vehículos

**Objetivo / Qué construir:** resolver el caso de un mismo vehículo registrado dos veces, **unificando** el registro equivocado con el correcto.

**Status:** hecho (2026-12-06).

**Blocked by:** [05](05-editar-vehiculo-y-patentes-anteriores.md).

**Referencia:** [Especificación](../spec.md), sección "Unificar vehículos". Glosario: unificar vehículos, patente anterior.

## Alcance

- En "Editar vehículo", si la patente nueva ya pertenece a otro vehículo, en lugar de rechazar se ofrece **Unificar**: pantalla con los dos vehículos lado a lado (datos y cantidad de presupuestos y trabajos), qué se conserva y qué se mueve, y confirmación explícita.
- Al confirmar, en una sola operación:
  - todos los presupuestos (con todas sus versiones) y trabajos del registro equivocado pasan al correcto;
  - el correcto conserva sus datos;
  - la patente del equivocado y sus patentes anteriores pasan a ser patentes anteriores del correcto;
  - el registro equivocado se elimina.
- Mensaje final con enlace a la ficha del vehículo correcto.

## Criterios de aceptación

- [ ] Después de unificar, la ficha del correcto muestra el historial de los dos, con versiones y trabajos intactos.
- [ ] Buscar la patente del registro equivocado lleva al correcto; un borrador del bot con esa patente se asigna al correcto.
- [ ] Números, PDF, totales e importes cobrados no cambian.
- [ ] Si algo falla a mitad, no queda nada a medias.
- [ ] Cancelar en la pantalla de confirmación no cambia nada.
- [ ] Pruebas automáticas nuevas; suite completa y `manage.py check` pasan.

## Límites

Sin elegir dato por dato qué conservar (los datos se ajustan después con "Editar vehículo"). Sin deshacer la unificación.
