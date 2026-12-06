# Glosario del taller

Términos del dominio acordados para la demo. Este archivo define vocabulario y no decisiones de implementación.

## Identidad del taller

Nombre, lema, dirección, teléfono, logotipo, titular y CUIT con los que el taller se presenta en la web y en los presupuestos. Es distinta del taller como negocio.

## Titular

Persona responsable del taller que firma los presupuestos. Su nombre, su CUIT y su firma aparecen al pie del presupuesto.

## Cliente

Persona u organización a la que el taller presta el servicio y presenta el presupuesto. Su tipo es **Municipalidad** o **particular**. Se registran nombre y teléfono y, opcionalmente, dirección y CUIT. Un mismo cliente puede tener varios vehículos.

## Vehículo

Automóvil atendido por el taller. Se identifica por su patente y se describe, como mínimo, por marca y modelo; el color es opcional. Tiene un historial de presupuestos y trabajos.

## Actualizar datos del vehículo

Cambiar un dato registrado de un vehículo o de su cliente, por ejemplo el teléfono, sea porque cambió o porque se cargó mal. Incluye cambiar la patente cuando se registró mal. No crea un presupuesto nuevo ni una versión: los presupuestos ya emitidos conservan los datos con que se entregaron.
_Evitar_: corregir el vehículo, corrección

## Patente anterior

Patente con la que un vehículo estuvo registrado antes de que se cambiara por estar mal cargada. Se conserva para que el vehículo se siga encontrando por ella y para que lo que todavía la mencione se asigne al vehículo correcto. Como la patente mal cargada puede ser la real de otro auto, cuando alguien la usa se pregunta si se trata de ese vehículo o de otro; si es otro, deja de ser patente anterior.

## Unificar vehículos

Juntar dos registros que resultaron ser el mismo vehículo, por ejemplo cuando se lo registró dos veces con patentes distintas por un error. Los presupuestos y trabajos del registro equivocado pasan al correcto, que conserva sus datos; la patente del equivocado queda como patente anterior del correcto y el registro equivocado deja de existir.
_Evitar_: fusionar, combinar

## Repuesto

Material, pieza o servicio de terceros (por ejemplo, un rectificado) que se incluye en un presupuesto o se registra como utilizado en un trabajo. Un ítem presupuestado incluye cantidad, precio unitario y una observación opcional.
_Evitar_: ítem, producto

## Observación

Aclaración opcional de un renglón del presupuesto (un repuesto o la mano de obra) dirigida al cliente, por ejemplo "rectificado de volante, apoyo del disco y de placa". Pertenece al presupuesto, no al catálogo de precios.
_Evitar_: nota, comentario

## Catálogo de precios

Conjunto de repuestos con su último precio de venta conocido, opcionalmente su último precio de compra, y la fecha de la última actualización. El precio de venta es el que el sistema sugiere al preparar otro presupuesto. Se mantiene al confirmar presupuestos y también directamente, sin presupuesto de por medio. Una sugerencia puede confirmarse o cambiarse; los presupuestos existentes mantienen sus propios precios.
_Evitar_: lista de precios, stock

## Precio de venta

Último precio por unidad al que el taller cobra un repuesto al cliente; es el que el catálogo de precios sugiere para un presupuesto.
_Evitar_: precio sugerido (a secas), precio

## Precio de compra

Último precio por unidad que el taller pagó a su proveedor por un repuesto. Es información interna: nunca aparece en el presupuesto ni en nada que reciba el cliente. Puede no conocerse.
_Evitar_: costo

## Margen de beneficio

Lo que el taller gana con un repuesto, expresado como recargo sobre el precio de compra: (precio de venta − precio de compra) / precio de compra. Por ejemplo, comprar a $10.000 y vender a $15.000 es un margen del 50 %. Si es negativo, el taller vende el repuesto por debajo de lo que lo pagó. Solo existe cuando se conoce el precio de compra.
_Evitar_: margen sobre la venta, markup

## Mano de obra

Importe total del trabajo de reparación, ingresado manualmente para cada presupuesto en la demo. Su forma de cálculo real no está confirmada.

## Presupuesto

Propuesta económica para un trabajo sobre un vehículo. Incluye cliente, vehículo, descripción del trabajo, repuestos, mano de obra, observaciones, fecha y total. No es una factura ni acredita por sí mismo que el trabajo se haya realizado o cobrado.

## Borrador de presupuesto

Preparación incompleta y todavía no confirmada de un presupuesto. Puede incluir datos aportados por una persona, datos ya registrados y datos pendientes de aclaración; no constituye un presupuesto emitido.

## Operador

Persona autorizada que registra vehículos, prepara o corrige presupuestos, cambia su estado, cierra trabajos y mantiene el catálogo de precios; puede ser el mecánico o su ayudante. Trabaja indistintamente desde el bot de Telegram o desde la web, en la PC del taller.
_Evitar_: operador de Telegram, usuario

## Versión de presupuesto

Registro inmutable de una versión confirmada del presupuesto. Una corrección crea una nueva versión relacionada, sin reemplazar la anterior.

## Presupuesto duplicado

Presupuesto nuevo que se prepara tomando otro como punto de partida, de cualquier estado o versión, para el mismo vehículo o para otro. Es independiente del original: tiene número propio, empieza en su primera versión y no es una versión del original. Sus repuestos toman el precio de venta vigente del catálogo de precios cuando lo hay.
_Evitar_: copia, corrección

## Trabajo

Reparación realizada o por realizar en un vehículo. Al terminar, se registran los repuestos efectivamente utilizados y el importe final cobrado, que pueden diferir del presupuesto.

## Importe final cobrado

Importe registrado al cierre del trabajo como efectivamente cobrado. Es el valor que se usa en el resumen mensual de cobros, en lugar del total estimado del presupuesto.

## Exportación de datos

Copia descargable de los datos confirmados del taller (vehículos y clientes, presupuestos vigentes y sus repuestos, trabajos terminados con sus repuestos utilizados y catálogo de precios), pensada para analizarlos fuera del sistema, por ejemplo en una planilla. Contiene datos personales de clientes. No incluye borradores de presupuesto ni versiones históricas.

## Estado de presupuesto

Situación administrativa del presupuesto en la demo: **pendiente**, **aprobado**, **rechazado** o **trabajo terminado**. Un presupuesto aprobado o rechazado puede volver a pendiente, por ejemplo si se marcó por error; uno con el trabajo terminado no.
