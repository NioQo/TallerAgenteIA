# 05: Editar vehículo y patentes anteriores

**Objetivo / Qué construir:** poder **actualizar los datos de un vehículo**, incluida la patente, desde su ficha, conservando las **patentes anteriores** para que el vehículo se siga encontrando y nada vuelva a crear el registro equivocado.

**Status:** hecho (2026-12-06).

**Blocked by:** [01](01-logica-emision-compartida.md).

**Referencia:** [Especificación](../spec.md), secciones "Editar vehículo" y "Patentes anteriores". Glosario: actualizar datos del vehículo, patente anterior.

## Alcance

- Modelo y migración para guardar las patentes anteriores de un vehículo con su fecha de cambio.
- Botón **Editar vehículo** en la ficha: formulario con todos los datos del vehículo y del cliente, incluida la patente; aviso por dato cambiado ("antes: …"); paso de confirmación que lista los cambios; mismas validaciones que el alta.
- Cambiar la patente registra la anterior. Si la patente nueva ya pertenece a otro vehículo, por ahora se rechaza con un mensaje (la unificación llega en el ticket 06).
- La ficha muestra las patentes anteriores.
- **Búsqueda por patente anterior** en la web: Vehículos, sección Presupuestos y formulario de presupuesto.
- **Bot**: `/vehiculo`, `/presupuesto`, borrador de IA y emisión reconocen una patente anterior y usan el vehículo actual; nunca crean un vehículo con una patente anterior.
- La resolución "patente → vehículo" queda en un único lugar compartido por bot y web.
- **Q31 (b):** cuando una patente escrita coincide con una patente anterior, se pregunta "AB123DC fue una patente mal cargada de AB123CD (marca, modelo, cliente). ¿Es ese vehículo o es otro auto?". Si es ese, se usa el vehículo actual. Si es otro, la patente deja de ser anterior y se registra el auto nuevo normalmente. En la web, en el formulario de presupuesto. En el bot, con dos botones en `/vehiculo`, `/presupuesto` y el borrador de IA.

## Criterios de aceptación

- [ ] Cambiar la patente de AB123DC a AB123CD conserva su historial y presupuestos; la ficha muestra "Patente anterior: AB123DC".
- [ ] Buscar AB123DC en la web encuentra el vehículo.
- [ ] Un borrador del bot con AB123DC, al confirmarse, se asigna al vehículo AB123CD y no crea otro.
- [ ] Escribir AB123DC en la web o en el bot pregunta si es AB123CD u otro auto. Si es otro auto, se registra un vehículo nuevo con AB123DC y AB123DC deja de figurar como patente anterior de AB123CD.
- [ ] Los PDF ya emitidos no cambian.
- [ ] Cambiar a una patente que ya tiene otro vehículo se rechaza (hasta el ticket 06).
- [ ] Pruebas automáticas nuevas (web y bot); suite completa y `manage.py check` pasan.

## Límites

Sin edición desde el bot. Sin eliminar vehículos. La exportación de datos no cambia.
