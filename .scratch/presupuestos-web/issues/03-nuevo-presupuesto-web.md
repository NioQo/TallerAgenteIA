# 03: Nuevo presupuesto en el documento editable

**Objetivo / Qué construir:** el formulario único con forma de documento para crear un presupuesto desde la web, con revisión antes de emitir.

**Status:** hecho (2026-12-06).

**Blocked by:** [01](01-logica-emision-compartida.md), [02](02-seccion-vistas-y-estados.md).

**Referencia:** [Especificación](../spec.md), secciones "Formulario único" y "Reglas al emitir". Prototipo: variante E, botón "+ Nuevo presupuesto".

## Alcance

- "+ Nuevo presupuesto" abre el documento editable en la vista Documento, desde cualquier vista.
- **Vehículo**: patente con autocompletado; registrado → completa datos (editables, con aviso por dato cambiado y aviso general); no registrado → campos de alta con las validaciones del bot; patente de vehículo registrado no editable desde acá, con enlace "¿Patente mal cargada? Editar vehículo" (activo cuando exista el ticket 05).
- **Trabajo**, **repuestos** (autocompletado del catálogo, precio de venta precargado y editable, observación, agregar y quitar renglones, solo mano de obra permitido) y **mano de obra**.
- Información interna por renglón: margen y precio de compra, pérdida en rojo, sin precio de compra, cambio de precio de catálogo, repuesto nuevo en catálogo. Nunca en el PDF.
- Total en vivo.
- **Revisar**: valida (errores en español), muestra el presupuesto como saldrá y la lista "Al emitir": número, vehículo nuevo, datos del vehículo que cambian (con valor anterior), cambios en el catálogo.
- **Emitir**: usa el módulo del ticket 01; luego muestra el presupuesto emitido con su PDF para descargar. Doble envío no duplica.
- Funciona con JavaScript para el autocompletado, los avisos y el total en vivo; la validación definitiva es siempre la del servidor.

## Criterios de aceptación

- [ ] Se emite un presupuesto para un vehículo registrado y para uno nuevo (que se registra al emitir).
- [ ] Cambiar el teléfono de un vehículo registrado muestra el aviso, aparece en la revisión y queda guardado al emitir; los PDF anteriores no cambian.
- [ ] El catálogo queda igual que si el presupuesto se hubiera emitido desde el bot (precio actualizado, repuesto nuevo agregado, precio de compra intacto).
- [ ] El PDF no muestra precio de compra ni margen.
- [ ] Errores de validación no pierden lo cargado.
- [ ] Recargar o enviar dos veces "Emitir" crea un solo presupuesto.
- [ ] Teclado, foco visible y contraste; ambos modos.
- [ ] Pruebas automáticas nuevas; suite completa y `manage.py check` pasan.

## Límites

Sin borradores, sin IA, sin envío por Telegram.
