# 02: Sección Presupuestos: vistas, filtros y estados

**Objetivo / Qué construir:** la sección **Presupuestos** con sus tres formas de ver (Documento, Tablero, Lista), filtros y acciones de estado, todavía sin crear presupuestos.

**Status:** hecho (2026-12-06).

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), secciones "Sección Presupuestos" y "Acciones sobre un presupuesto". Prototipo: variante E.

## Alcance

- Entrada **Presupuestos** en la navegación, con indicación de página actual.
- La sección ocupa todo el ancho de la pantalla; el resto del sitio no cambia.
- Selector "Ver como: Documento · Tablero · Lista". Primera vez: Documento; después se recuerda la última vista en el navegador.
- **Documento**: buscador (patente, cliente, número, trabajo), filtros por estado con cantidad, casilla "Ver versiones históricas", lista de presupuestos y el seleccionado mostrado como el PDF, con acciones y enlaces a versión anterior o siguiente.
- **Tablero**: cuatro columnas por estado; Rechazados y Terminados con los últimos 30 días y "Ver todos" hacia la Lista filtrada.
- **Lista**: tabla con filtros.
- Acciones según la tabla de la especificación: Aprobar, Rechazar, Cerrar trabajo (mismo formulario y reglas que la ficha), **Volver a pendiente** (nueva, con confirmación, nunca desde trabajo terminado), PDF. Corregir y Duplicar aparecen en los tickets 03 y 04 (o deshabilitados hasta entonces).
- Todo con POST, CSRF y sesión obligatoria. Estilos FT MOTORS en modo híbrido y oscuro.

## Criterios de aceptación

- [ ] Sin sesión, las URLs nuevas redirigen al acceso. Con GET no se modifica nada.
- [ ] Los filtros y la búsqueda funcionan en las tres vistas; las históricas solo aparecen si se piden.
- [ ] Volver a pendiente funciona desde aprobado y rechazado, se rechaza desde trabajo terminado y desde versiones históricas.
- [ ] Aprobar, rechazar y cerrar trabajo dan el mismo resultado que desde la ficha del vehículo.
- [ ] La vista elegida se recuerda al volver a la sección.
- [ ] Teclado y foco visible; contraste 4,5:1; usable en la PC del taller (1366 px y más) y sin desplazamiento horizontal en pantallas angostas.
- [ ] Pruebas automáticas nuevas; suite completa y `manage.py check` pasan.

## Límites

Sin crear, corregir ni duplicar (tickets 03 y 04).
