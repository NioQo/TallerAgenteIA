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

## Repuesto

Material, pieza o servicio de terceros (por ejemplo, un rectificado) que se incluye en un presupuesto o se registra como utilizado en un trabajo. Un ítem presupuestado incluye cantidad, precio unitario y una observación opcional.
_Evitar_: ítem, producto

## Observación

Aclaración opcional de un renglón del presupuesto (un repuesto o la mano de obra) dirigida al cliente, por ejemplo "rectificado de volante, apoyo del disco y de placa". Pertenece al presupuesto, no al catálogo de precios.
_Evitar_: nota, comentario

## Catálogo de precios

Conjunto de repuestos con su último precio conocido y la fecha de ese precio, que el sistema sugiere al preparar otro presupuesto. Se mantiene al confirmar presupuestos y también directamente, sin presupuesto de por medio. Una sugerencia puede confirmarse o cambiarse; los presupuestos existentes mantienen sus propios precios.
_Evitar_: lista de precios, stock

## Mano de obra

Importe total del trabajo de reparación, ingresado manualmente para cada presupuesto en la demo. Su forma de cálculo real no está confirmada.

## Presupuesto

Propuesta económica para un trabajo sobre un vehículo. Incluye cliente, vehículo, descripción del trabajo, repuestos, mano de obra, observaciones, fecha y total. No es una factura ni acredita por sí mismo que el trabajo se haya realizado o cobrado.

## Borrador de presupuesto

Preparación incompleta y todavía no confirmada de un presupuesto. Puede incluir datos aportados por una persona, datos ya registrados y datos pendientes de aclaración; no constituye un presupuesto emitido.

## Operador de Telegram

Persona autorizada que utiliza el bot para registrar vehículos, preparar o corregir presupuestos y mantener el catálogo de precios; puede ser el mecánico o su ayudante.

## Versión de presupuesto

Registro inmutable de una versión confirmada del presupuesto. Una corrección crea una nueva versión relacionada, sin reemplazar la anterior.

## Trabajo

Reparación realizada o por realizar en un vehículo. Al terminar, se registran los repuestos efectivamente utilizados y el importe final cobrado, que pueden diferir del presupuesto.

## Importe final cobrado

Importe registrado al cierre del trabajo como efectivamente cobrado. Es el valor que se usa en el resumen mensual de cobros, en lugar del total estimado del presupuesto.

## Exportación de datos

Copia descargable de los datos confirmados del taller (vehículos y clientes, presupuestos vigentes y sus repuestos, trabajos terminados con sus repuestos utilizados y catálogo de precios), pensada para analizarlos fuera del sistema, por ejemplo en una planilla. Contiene datos personales de clientes. No incluye borradores de presupuesto ni versiones históricas.

## Estado de presupuesto

Situación administrativa del presupuesto en la demo: **pendiente**, **aprobado**, **rechazado** o **trabajo terminado**.
