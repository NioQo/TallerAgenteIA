# Sección Presupuestos en la web

Etiqueta: `ready-for-agent`
Estado: implementado y desplegado en la notebook (2026-12-06). Tickets 01–09 en `issues/`, todos hechos.

## Problema

Hoy los presupuestos solo se pueden crear y corregir desde el bot de Telegram, paso a paso y mensaje a mensaje. Para un presupuesto con varios repuestos eso es lento, no deja ver todo el presupuesto de una vez y no muestra información interna útil para cotizar, como el margen de cada repuesto. La web, en cambio, solo permite ver vehículos, aprobar, rechazar y cerrar trabajos desde la ficha de cada vehículo: no hay un lugar donde ver todos los presupuestos juntos ni saber de un vistazo cuáles esperan respuesta o cuáles están aprobados y falta cerrar.

Además, los errores de carga no tienen arreglo: si un dato del vehículo o del cliente quedó mal, no hay forma de cambiarlo, y si la patente se cargó mal, la próxima vez que llega el auto se registra de nuevo y su historial queda partido en dos vehículos.

## Solución

Una nueva sección **Presupuestos** en la web, pensada para la PC del taller y a pantalla completa, donde el **operador** puede:

- Ver todos los presupuestos de tres formas intercambiables: **Documento** (lista a la izquierda y el presupuesto tal como sale en el PDF a la derecha; es la vista por defecto), **Tablero** (columnas por estado) y **Lista** (tabla). Cada PC recuerda la última vista elegida.
- Buscar y filtrar por estado.
- Crear un presupuesto en un **documento editable** con la forma del PDF: patente con autocompletado, alta del vehículo si es nuevo, repuestos con autocompletado del catálogo de precios y su precio de venta, margen visible solo para el taller y total en vivo. Antes de emitir, una pantalla de **revisión** muestra el presupuesto final y todo lo que va a cambiar.
- **Corregir** un presupuesto pendiente (crea una versión nueva, como en el bot) y **duplicar** cualquier presupuesto como punto de partida de uno nuevo, con los precios actuales del catálogo.
- Aprobar, rechazar, cerrar trabajo y **volver a pendiente** si algo se marcó por error.
- **Actualizar los datos del vehículo** con avisos claros cuando se cambia un dato registrado, incluida la patente, que queda como **patente anterior**, y **unificar vehículos** registrados dos veces por error.

El bot sigue funcionando igual, con la misma lógica de emisión que la web, y pasa a reconocer las patentes anteriores.

## Historias de usuario

### Ver y encontrar presupuestos

1. Como operador, quiero una entrada **Presupuestos** en el menú de la web, para tener todos los presupuestos en un solo lugar.
2. Como operador, quiero que la sección ocupe todo el ancho de la pantalla de la PC, para ver la lista y el presupuesto a la vez sin desperdiciar espacio.
3. Como operador, quiero elegir entre ver los presupuestos como **Documento**, **Tablero** o **Lista**, para usar la forma que me resulte más cómoda.
4. Como operador, quiero que la sección abra la primera vez en la vista Documento, para empezar viendo un presupuesto completo.
5. Como operador, quiero que la PC recuerde la última vista que elegí, para no tener que cambiarla cada vez.
6. Como operador, quiero buscar por patente, cliente, número o trabajo, para encontrar un presupuesto rápido.
7. Como operador, quiero filtrar por estado (pendiente, aprobado, rechazado, trabajo terminado) con botones que muestran cuántos hay de cada uno, para ver de un vistazo qué falta atender.
8. Como operador, quiero que las versiones históricas estén ocultas salvo que las pida, para que la lista muestre solo lo vigente.
9. Como operador, en la vista Documento quiero ver el presupuesto seleccionado tal como sale en el PDF, para revisarlo sin descargarlo.
10. Como operador, quiero ir de una versión a la anterior o a la siguiente desde el presupuesto, para seguir la historia de una corrección.
11. Como operador, en el Tablero quiero ver columnas de Pendientes, Aprobados (para cerrar), Rechazados y Terminados, para entender el estado del taller de un vistazo.
12. Como operador, quiero que en el Tablero las columnas Rechazados y Terminados muestren solo los últimos 30 días, con un enlace "Ver todos", para que el tablero no se llene de presupuestos viejos.
13. Como operador, en la Lista quiero una tabla con número, fecha, vehículo, cliente y trabajo, total, estado y acciones, para comparar muchos presupuestos juntos.
14. Como operador, quiero que al tocar el número de un presupuesto en el Tablero o la Lista se abra en la vista Documento, para verlo completo.

### Estados

15. Como operador, quiero aprobar o rechazar un presupuesto pendiente desde la sección, para registrar la respuesta del cliente.
16. Como operador, quiero cerrar el trabajo de un presupuesto aprobado con el importe final cobrado y los repuestos utilizados, igual que hoy en la ficha, para registrar el cobro.
17. Como operador, quiero devolver a pendiente un presupuesto aprobado o rechazado, con una confirmación, para arreglar un estado marcado por error.
18. Como operador, quiero que un trabajo terminado no se pueda volver atrás, para que el resumen de cobros no cambie por accidente.
19. Como operador, quiero ver en cada presupuesto solo las acciones que corresponden a su estado, para no equivocarme.
20. Como operador, quiero descargar el PDF de cualquier presupuesto desde la sección, para enviarlo o imprimirlo.

### Crear un presupuesto

21. Como operador, quiero un botón **+ Nuevo presupuesto** visible desde cualquier vista, para empezar enseguida.
22. Como operador, quiero cargar el presupuesto sobre un documento con la forma del PDF, para ver cómo va a quedar mientras lo escribo.
23. Como operador, quiero escribir la patente con autocompletado de las registradas, para elegir el vehículo rápido y sin errores de tipeo.
24. Como operador, quiero que si la patente está registrada se completen solos el vehículo y el cliente, para no volver a cargarlos.
25. Como operador, quiero que si la patente no está registrada aparezcan los campos para registrar el vehículo y el cliente en el mismo formulario, para no tener que ir a otra pantalla.
26. Como operador, quiero que el vehículo nuevo se registre recién al emitir el presupuesto, para no dejar vehículos sueltos si abandono la carga.
27. Como operador, quiero poder cambiar un dato de un vehículo registrado desde el presupuesto, para arreglar un dato mal cargado o desactualizado.
28. Como operador, quiero que al cambiar un dato registrado se marque "⚠ Cambiaste un dato registrado (antes: …)", con un aviso general, para no cambiar datos sin darme cuenta.
29. Como operador, quiero que completar un dato opcional vacío solo diga "Se agregará al vehículo", para distinguirlo de cambiar un dato existente.
30. Como operador, quiero que la patente de un vehículo registrado no se cambie desde el presupuesto, y tener al lado un enlace "¿Patente mal cargada? Editar vehículo", para no confundir "elegir otro vehículo" con "arreglar la patente".
31. Como operador, quiero escribir la descripción del trabajo, para que el cliente sepa qué se va a hacer.
32. Como operador, quiero que al escribir un repuesto se autocomplete desde el catálogo de precios, para cargar rápido y con nombres consistentes.
33. Como operador, quiero que al elegir un repuesto del catálogo se cargue su precio de venta y que lo pueda cambiar, para cotizar rápido sin perder flexibilidad.
34. Como operador, quiero ver debajo de cada repuesto el margen de beneficio y el precio de compra, para saber cuánto gano con el precio que pongo.
35. Como operador, quiero que un margen negativo se marque en rojo como "Pérdida", para no vender por debajo del costo sin querer.
36. Como operador, quiero que se avise si el precio que pongo cambia el del catálogo o si el repuesto no está en el catálogo, para saber qué se va a actualizar.
37. Como operador, quiero que el precio de compra y el margen nunca salgan en el PDF, para que el cliente no los vea.
38. Como operador, quiero agregar una observación a cada repuesto y a la mano de obra, para aclararle cosas al cliente.
39. Como operador, quiero agregar y quitar renglones de repuestos, y poder hacer un presupuesto solo de mano de obra, para cubrir cualquier trabajo.
40. Como operador, quiero ver el total actualizado mientras cargo, para conocer el importe antes de terminar.
41. Como operador, quiero un paso **Revisar** que muestre el presupuesto final y la lista de lo que va a pasar al emitir (número, vehículo nuevo, datos del vehículo que cambian, cambios en el catálogo), para confirmar con tranquilidad algo que después no se puede modificar.
42. Como operador, quiero que los errores aparezcan en español junto al formulario sin perder lo que cargué, para corregirlos rápido.
43. Como operador, quiero que al emitir se genere el PDF y lo pueda descargar en el momento, para entregarlo al cliente.
44. Como operador, quiero que un doble clic o una recarga en "Emitir" no creen dos presupuestos, para no duplicar números.
45. Como operador, quiero que el catálogo de precios quede igual que si hubiera emitido desde el bot, para que los precios sugeridos sean consistentes.

### Corregir y duplicar

46. Como operador, quiero corregir un presupuesto pendiente desde la web con todos sus datos cargados, para cambiarlo sin rehacerlo.
47. Como operador, quiero que la corrección cree una versión nueva con número y PDF propios y deje la anterior como histórica, igual que el bot, para conservar lo que se le entregó al cliente.
48. Como operador, quiero que si el presupuesto fue corregido o aprobado desde el bot mientras yo lo corregía en la web, la emisión se rechace con un mensaje claro, para no generar versiones inconsistentes.
49. Como operador, quiero duplicar cualquier presupuesto (de cualquier estado o versión) como punto de partida de uno nuevo, para no cargar de cero trabajos que se repiten.
50. Como operador, quiero que el presupuesto duplicado sea independiente del original, con número propio y en versión 1, para no mezclar historiales.
51. Como operador, quiero que al duplicar los repuestos tomen el precio de venta actual del catálogo y se marque cuando cambió respecto del original, para no cotizar con precios viejos.
52. Como operador, quiero poder cambiar la patente al duplicar, para usar el presupuesto de un vehículo como base para otro.

### Ficha del vehículo

53. Como operador, quiero un botón **Nuevo presupuesto para este vehículo** en la ficha, para empezar con la patente ya cargada.
54. Como operador, quiero poder corregir, duplicar y volver a pendiente también desde el historial de la ficha, para no tener que ir a la sección.
55. Como operador, quiero ver en la ficha las patentes anteriores del vehículo con la fecha del cambio, para entender por qué aparece con otra patente en un PDF viejo.

### Editar vehículo, patentes anteriores y unificar

56. Como operador, quiero un botón **Editar vehículo** en la ficha que permita cambiar todos los datos, incluida la patente, para arreglar cualquier error de carga.
57. Como operador, quiero que al editar se marquen los datos cambiados y se confirme la lista de cambios antes de guardar, para no cambiar algo por error.
58. Como operador, quiero que al cambiar la patente la anterior quede registrada, para seguir encontrando el vehículo por ella.
59. Como operador, quiero que buscar una patente anterior en la web o en el bot encuentre el vehículo, para no perder su historial.
60. Como operador, quiero que si un borrador del bot tiene una patente anterior, al confirmarlo se asigne al vehículo actual, para que no se vuelva a crear el vehículo mal cargado.
61. Como operador, quiero que al escribir una patente anterior se me pregunte si es ese vehículo o es otro auto, para poder registrar el auto real que tenga esa patente.
62. Como operador, quiero que si confirmo que es otro auto, esa patente deje de ser patente anterior y el auto se registre normalmente, para que cada patente apunte a un solo vehículo.
63. Como operador, quiero que si al editar escribo una patente que ya tiene otro vehículo se me ofrezca **unificar** los dos, mostrándolos lado a lado, para arreglar un vehículo registrado dos veces.
64. Como operador, quiero que al unificar todos los presupuestos, versiones y trabajos pasen al vehículo correcto, que conserva sus datos, para tener un único historial.
65. Como operador, quiero que la patente del registro equivocado quede como patente anterior del correcto, para que se lo siga encontrando por ella.
66. Como operador, quiero que la unificación sea todo o nada y pida confirmación, para no dejar datos a medias.
67. Como operador, quiero que los PDF ya emitidos no cambien al actualizar o unificar vehículos, para conservar lo que se le entregó al cliente.

### Bot

68. Como operador del bot, quiero que crear y corregir presupuestos funcione exactamente igual que antes, para no tener que reaprender nada.
69. Como operador del bot, quiero que después de escribir la descripción el bot me pida una sola cosa (el primer repuesto), para no confundirme con dos preguntas seguidas.
70. Como operador del bot, quiero que una patente anterior me lleve al vehículo actual o me pregunte si es otro auto, igual que en la web.

## Decisiones de implementación

- **Módulo común de emisión.** La validación y la emisión de presupuestos (nuevo y corrección) salen del handler del bot a un módulo de servicios síncrono, sin dependencia de Telegram, que usan el bot y la web. Hace en una sola operación atómica: resolver o registrar el vehículo, actualizar sus datos, numerar, guardar el presupuesto y sus renglones, actualizar el catálogo de precios y generar el PDF. Es idempotente por clave de confirmación. Mantiene las reglas actuales: numeración, total = Σ(cantidad × precio unitario) + mano de obra, comparación de nombres de repuesto igual que el bot, el precio de compra no se toca, y solo se corrige la versión vigente de un presupuesto pendiente. Además de completar datos opcionales vacíos, acepta **actualizar** datos registrados del vehículo, excepto la patente.
- **Resolución de patente en un único lugar compartido.** Patente normalizada → vehículo actual, buscando también entre las patentes anteriores. Lo usan la sección, el formulario, la búsqueda de Vehículos y el bot (`/vehiculo`, `/presupuesto`, borrador de IA y emisión). Si la coincidencia es por patente anterior, quien llama debe preguntar al operador si es ese vehículo u otro auto (Q31). Si es otro auto, la patente deja de ser anterior y se registra el vehículo nuevo.
- **Cambio de esquema.** Una entidad nueva de patentes anteriores, asociada al vehículo, con la patente normalizada y la fecha del cambio. Una patente normalizada no puede ser a la vez la actual de un vehículo y la anterior de otro.
- **Acciones de estado.** Se agrega la transición aprobado o rechazado → pendiente, solo en la versión vigente y nunca desde trabajo terminado. Aprobar, rechazar y cerrar trabajo mantienen su comportamiento y, si se mueven al módulo de servicios, la ficha y la sección usan la misma lógica.
- **Unificar vehículos.** Una operación atómica mueve presupuestos y trabajos del registro equivocado al correcto, pasa la patente del equivocado y sus patentes anteriores al correcto como patentes anteriores, y elimina el equivocado. El correcto conserva sus datos.
- **Web.** Las páginas se generan en el servidor con plantillas Django, igual que el resto del sitio, y JavaScript plano solo para comodidad: autocompletado de patentes y repuestos, total en vivo, avisos por dato cambiado, margen por renglón y vista recordada en el navegador. **El servidor vuelve a calcular todo** en Revisar y en Emitir: total, cambios en el catálogo, datos del vehículo cambiados y validación. El JavaScript nunca decide. Todas las acciones que modifican usan POST con CSRF y sesión obligatoria. Estilos FT MOTORS en modo híbrido y oscuro.
- **Flujo del formulario.** Editar → **Revisar** (validación y vista previa, sin escribir nada) → **Emitir** (escribe). Un solo formulario sirve para nuevo, corrección y duplicado. Sin borradores en la web: lo que no se emite no se guarda.
- **Duplicar.** No crea vínculo con el original. Al precargar, los repuestos del catálogo toman el precio de venta vigente y el formulario muestra el precio original como referencia.
- **Bot.** No suma edición de vehículos ni unificación. Su comportamiento visible solo cambia por las patentes anteriores (Q31) y por el arreglo del mensaje doble tras la descripción.
- **Despliegue.** Hay migración, así que en la notebook se hace backup antes de `migrate`. Todo despliegue requiere autorización explícita.

## Decisiones de prueba

- **Una buena prueba verifica comportamiento externo:** lo que ve o recibe el operador (respuesta HTTP, mensajes del bot, PDF) y lo que queda guardado. No verifica cómo está organizado el código por dentro.
- **Solo dos puntos de prueba, los que ya existen (Q32):**
  - **Web por HTTP.** El cliente de pruebas de Django hace GET y POST sobre las URLs de la sección, la ficha y la edición de vehículos, y después revisa la respuesta y la base. Cubre: acceso sin sesión, que GET no modifique nada, vistas y filtros, transiciones de estado, Revisar (vista previa y lista de cambios sin escribir) y Emitir (vehículo nuevo y registrado, actualización de datos, catálogo, PDF sin datos internos, idempotencia), corrección (reglas y conflicto con el bot), duplicado (precios vigentes, otra patente, sin vínculo), editar vehículo, patentes anteriores, la pregunta de Q31 y unificar (todo o nada).
    - Antecedentes: las pruebas de Vehículos, decidir y cerrar trabajo, y las de Repuestos en la web.
  - **Handlers del bot.** Con un `Update` falso se llama al handler y se revisan las respuestas y lo guardado. Cubre: el bot crea y corrige igual que antes después de mover la lógica al módulo común, patente anterior en `/vehiculo`, `/presupuesto` y borradores (incluida la pregunta de Q31), y el mensaje único tras la descripción.
    - Antecedentes: las pruebas de repuestos y borradores del bot, y las del flujo guiado de vehículos.
- **El módulo común de emisión no tiene pruebas propias:** queda cubierto a través de la web y del bot.
- **JavaScript (Q33):** sin pruebas automáticas de navegador. Todo lo que importa se recalcula en el servidor y se prueba por HTTP en Revisar y Emitir. La comodidad del navegador se verifica a mano en cada ticket.
- Cada ticket deja pasando la suite completa y `manage.py check`.

## Fuera de alcance

- IA en la web y retomar desde la web borradores empezados en el bot.
- Borradores guardados en la web.
- Registro de qué operador hizo cada cosa y usuarios por operador.
- Eliminar vehículos (fuera de la unificación) y editar o unificar vehículos desde el bot.
- Elegir dato por dato qué conservar al unificar, y deshacer una unificación.
- Cambios en la exportación de datos (no incluye patentes anteriores).
- Enviar por Telegram lo emitido en la web.
- Comodidad de uso en celular para la sección (para eso está el bot).
- Rediseño de la ficha del vehículo.

## Notas

- Vocabulario según el glosario: operador, presupuesto, versión de presupuesto, presupuesto duplicado, catálogo de precios, precio de venta y de compra, margen de beneficio, actualizar datos del vehículo, patente anterior, unificar vehículos, estado de presupuesto. No hay ADRs en el área.
- Prototipo descartable de la interfaz: `prototipo-presupuestos.html` en esta misma carpeta, variante **E · Combinada** (las variantes A–D quedan como referencia). Se reescribe en Django: no se copia su código.
- Orden y dependencias de los tickets:

| # | Ticket | Bloqueado por |
|---|---|---|
| 01 | [Lógica de emisión compartida entre bot y web](issues/01-logica-emision-compartida.md) | — |
| 02 | [Sección Presupuestos: vistas, filtros y estados](issues/02-seccion-vistas-y-estados.md) | — |
| 03 | [Nuevo presupuesto en el documento editable](issues/03-nuevo-presupuesto-web.md) | 01, 02 |
| 04 | [Corregir y duplicar desde la web](issues/04-corregir-y-duplicar.md) | 03 |
| 05 | [Editar vehículo y patentes anteriores](issues/05-editar-vehiculo-y-patentes-anteriores.md) | 01 |
| 06 | [Unificar vehículos](issues/06-unificar-vehiculos.md) | 05 |
| 07 | [Accesos desde la ficha del vehículo](issues/07-accesos-ficha-vehiculo.md) | 03, 05 |
| 08 | [Bot: mensaje doble tras la descripción](issues/08-bot-mensaje-doble-descripcion.md) | — |
| 09 | [Despliegue en la notebook](issues/09-despliegue-notebook.md) | 01–08 |
