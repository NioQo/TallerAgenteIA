# Presupuesto profesional, observaciones y gestión de repuestos

## Objetivo

Que el PDF de los presupuestos nuevos siga la estructura del presupuesto que el taller arma hoy en Excel (ejemplo: "PRESUPUESTO NUMERO 1", Ford Ranger AF812QO de la Municipalidad del Pilar), con un diseño más profesional y la identidad FT MOTORS, y que admita **observaciones** por renglón. Además, dar a los **repuestos** del Catálogo de precios una sección propia en la web y permitir crearlos y cambiar su precio desde la web y desde el bot, todo en lenguaje natural.

Esta ampliación es independiente del trabajo ya completado: la demo base ([Demo de presupuestos para taller](../demo-taller/spec.md)), el [asistente de Telegram](../asistente-ia-presupuestos/spec.md), el [rediseño web](../rediseno-web/spec.md), las [correcciones de revisión final](../correcciones-revision-final/spec.md), la [identidad FT MOTORS y modo oscuro](../identidad-ft-motors/spec.md) y la [exportación CSV](../exportacion-csv/spec.md). Modifica de forma explícita algunas decisiones de esas especificaciones (ver "Cambios sobre especificaciones anteriores"). No afirma que esté implementada.

## Referencia: el presupuesto en Excel

El Excel de ejemplo contiene: título "PRESUPUESTO" con "X" y "DOCUMENTO NO VALIDO COMO FACTURA"; lugar y fecha larga; cliente con razón social, dirección y CUIT; "Referencia: Mecanica"; saludo formal; patente, modelo y color del vehículo; tabla Repuestos | Precio | Observaciones; mano de obra; precio total; y pie con titular, dirección, teléfono, CUIT y firma manuscrita escaneada.

En el Excel los precios de repuesto se calculan como costo × 1,9. **Esta ampliación no incorpora ese recargo** (ver "Cálculo").

## Comportamiento

### PDF del presupuesto

Aplica solo a los PDF **nuevos**, incluidas las versiones nuevas de presupuestos anteriores. Los PDF ya emitidos no se modifican.

- **Logotipo:** tipográfico "FT MOTORS", igual al de la web (Barlow Condensed cursiva, mayúsculas, acento rojo), tomado de la Identidad del taller. El archivo real del logo sigue pendiente y se reemplaza en un solo lugar.
- **Encabezado:**
  - Título "PRESUPUESTO" con la caja "X" y la leyenda "DOCUMENTO NO VÁLIDO COMO FACTURA".
  - Número y versión con la numeración actual (`P-000001`, versión 2…).
  - Fecha larga con lugar: "Pilar, 16 de noviembre de 2026".
- **Destinatario:** nombre del cliente y, si existen, su dirección y CUIT. Luego "Referencia: Mecánica" (texto fijo).
- **Saludo fijo:** "De nuestra mayor consideración: Por la presente tenemos el agrado de presupuestar los siguientes trabajos solicitados por Usted, según el siguiente detalle:".
- **Trabajo:** descripción del trabajo.
- **Vehículo:** patente, marca y modelo y, si existe, color.
- **Tabla:** Repuesto | Cant. | Precio unit. | Importe | Observaciones. Luego un renglón de mano de obra con su observación opcional y el **TOTAL** en ARS.
- **Pie:** titular (Germán Tomkowicz), CUIT del taller, dirección y teléfono, con la **firma escaneada** encima del nombre. Si la firma no está disponible, el PDF sale con una línea para firmar.
- El teléfono del cliente no aparece en el PDF. Los datos opcionales ausentes se omiten sin dejar renglones vacíos.
- **Diseño:** profesional y legible en A4, en blanco y negro con acentos de la identidad. Tiene que verse bien impreso y con textos largos (observaciones, nombres) sin desbordar.

### Observaciones

- La **Observación** es un texto opcional por renglón del presupuesto: por cada repuesto y por la mano de obra.
- Se carga en lenguaje natural, por ejemplo: "reparación volante 250 mil, observación: rectificado de volante, apoyo del disco y de placa". También se carga en el flujo guiado.
- Se muestra en el resumen del bot antes de confirmar, en el PDF y en la ficha del vehículo en la web.
- Corregir una observación de un presupuesto pendiente crea una nueva versión, como cualquier corrección.
- La observación es del presupuesto: **no** se guarda en el Catálogo de precios.

### Datos opcionales de cliente y vehículo

- Se agregan como datos **opcionales**: **color** del vehículo, **dirección** y **CUIT** del cliente. Los datos del cliente siguen guardados en cada vehículo; no se crea un Cliente independiente.
- Si falta alguno, el presupuesto no se bloquea.
- **Vehículo nuevo con un cliente ya registrado:** si el nombre del cliente coincide con el de otro vehículo, el bot **sugiere** sus datos (tipo, teléfono, dirección y CUIT) y el Operador los acepta o corrige. Pensado para los patrulleros de la Municipalidad.
- **Vehículo registrado con datos opcionales vacíos:** si un mensaje trae el dato (por ejemplo "la Ranger blanca AF812QO"), el resumen muestra "Se agregará: color Blanca" y se guarda **al confirmar el presupuesto**. Descartar o cancelar no guarda nada.
- **Dato opcional que ya existe y es distinto:** el bot pide confirmación explícita antes de reemplazarlo.
- **Datos obligatorios** (patente, marca, modelo, tipo, nombre y teléfono del cliente): siguen como hoy. Una contradicción no reemplaza nada.

### Cálculo

- Sin recargos, márgenes, impuestos ni descuentos automáticos, como hasta ahora. El Operador informa el **precio final** de cada renglón.
- Total = suma de (cantidad × precio unitario) + mano de obra, en ARS.
- Si el Operador no menciona la cantidad de un renglón, se toma **1**. Si el mensaje es ambiguo (por ejemplo, "dos discos por 100 mil"), se sigue preguntando si el precio es unitario o total.
- Los servicios de terceros (por ejemplo, un rectificado) se cargan como repuestos, con el mismo tratamiento.

### Repuestos en la web

- Nueva pestaña **"Repuestos"** en la navegación, junto a "Vehículos" y "Resumen mensual", para cualquier usuario con sesión iniciada. No se crean roles.
- **Listado** del Catálogo de precios: Repuesto | Último precio (ARS) | Última actualización. Orden alfabético, con buscador por nombre.
- **Crear** un repuesto con nombre y precio.
- **Editar** nombre y precio.
- **Eliminar**, con paso de confirmación.
- El nombre es **único sin distinguir mayúsculas**: no se puede crear ni renombrar un repuesto con un nombre que ya existe.
- Se guarda solo el **último precio** y su fecha, sin historial.
- Crear, editar o eliminar **no afecta** presupuestos, trabajos ni PDF existentes. Un repuesto eliminado deja de sugerirse.
- Formularios con POST y CSRF. Validación de importes igual que en el bot: no negativo, hasta dos decimales y dentro del rango permitido.

### Repuestos desde el bot

- La IA identifica la intención del mensaje: **presupuesto**, **crear repuesto**, **cambiar precio** o **consultar precio**. Si no es clara, pregunta.
- **Consultar:** "¿cuánto tengo el kit de embrague?" responde con el último precio y su fecha. Lo presenta como referencia, no como cotización actual.
- **Crear o cambiar:** el bot muestra un resumen ("Kit de embrague Luk / SKF: ARS 1.387.000 → ARS 1.450.000") con **Confirmar / Cancelar**. Nada se guarda sin confirmar, y un botón obsoleto o repetido no aplica cambios distintos ni duplicados.
- **Nombres parecidos:** si el nombre se parece a uno o más repuestos existentes sin coincidir exactamente, el bot pregunta cuál es o si es uno nuevo. Nunca elige en silencio.
- **Con un borrador de presupuesto abierto:** si el mensaje cambia el precio de un repuesto, el bot pregunta si el cambio va al **catálogo**, a **este presupuesto** o a **ambos**:
  - Solo catálogo: el borrador queda intacto.
  - Este presupuesto: se corrige ese renglón y el resumen se actualiza.
  - Ambos: se hacen las dos cosas.
- El bot **no renombra ni elimina** repuestos. Eso se hace solo en la web.
- **Respaldo sin IA:** el comando guiado `/repuesto` permite consultar, crear y cambiar precios.
- Confirmar un presupuesto **sigue actualizando** el catálogo con los precios usados, como hoy.

### Flujo guiado (respaldo sin IA)

- `/presupuesto`: después del precio de cada repuesto y del importe de mano de obra, pide "Observación (opcional)" con un botón **"Sin observación"**.
- `/vehiculo`: después del teléfono, pide color, dirección y CUIT, cada uno con un botón **"Omitir"**. Si el cliente coincide por nombre con otro ya registrado, sugiere sus datos.
- El resumen previo a confirmar muestra observaciones y datos nuevos. Se mantienen los botones "Editar…" actuales.

### Web del vehículo y exportación CSV

- **Ficha del vehículo:** muestra color, dirección y CUIT cuando existan, y las observaciones en la tabla de cada presupuesto y en la mano de obra. Estos datos no se editan desde la web.
- **Exportación CSV:** se agregan columnas **al final**, sin cambiar el nombre ni el orden de las existentes:
  - `vehiculos.csv`: `color`, `direccion_cliente`, `cuit_cliente`.
  - `presupuestos.csv`: `observacion_mano_de_obra`.
  - `repuestos_presupuestados.csv`: `observacion`.
  - `catalogo_precios.csv` no cambia.
  - Las columnas nuevas de texto llevan la misma neutralización de fórmulas. La exportación sigue conteniendo datos personales, y ahora también la dirección y el CUIT del cliente.

### Firma escaneada

- La imagen de la firma del titular es un dato sensible. **No se guarda en el repositorio git** ni se sirve desde la web.
- Vive solo en la notebook, en una ruta configurada por variable de entorno. Su ubicación y su inclusión en los backups se registran en `docs/servidor-notebook-linux.md`.
- La firma solo se incorpora a los PDF nuevos.

## Cambios sobre especificaciones anteriores

- **Identidad FT MOTORS:**
  - Decía "No se agregan datos fiscales (CUIT…)". Esta ampliación agrega **titular y CUIT del taller** al pie del PDF. Sigue sin ser una factura.
  - Excluía el diseño del PDF más allá del encabezado. Esta ampliación rediseña el PDF completo.
- **Exportación CSV:** se agregan las columnas indicadas, al final de cada archivo.
- **Asistente IA:** un renglón sin cantidad mencionada vale 1. Antes se aclaraba toda omisión de cantidad. Los mensajes ya no son siempre presupuestos: se clasifica la intención.
- **Demo base:** el Catálogo de precios deja de actualizarse solo al confirmar presupuestos. También se gestiona desde la web y el bot.

## Compatibilidad que se conserva

- Los PDF ya emitidos, las versiones históricas, la numeración `P-000000`, los estados, la aprobación y el rechazo, el cierre de trabajo, el importe final cobrado y el resumen mensual no cambian.
- Los vehículos y presupuestos existentes, sin datos nuevos, siguen consultables y se pueden corregir mientras estén pendientes.
- Los comandos existentes (`/vehiculo`, `/presupuesto`, `/borrador`, `/corregir`, `/listo`, `/cancelar`, `/reenviar`), la autorización de una única cuenta de Telegram, el borrador persistente y la confirmación idempotente se mantienen. La caída de la IA no impide completar un presupuesto.
- La IA prepara datos candidatos. Las validaciones y los cálculos deterministas preceden a toda escritura.
- Se mantienen autenticación, CSRF, la identidad FT MOTORS, los modos híbrido y oscuro, la accesibilidad (foco visible, contraste 4,5:1) y la ausencia de desplazamiento horizontal desde 320 px.
- Las URLs existentes no cambian.

## Criterios de aceptación

1. **Recorrido del Excel en lenguaje natural:** este mensaje produce, completando los faltantes y tras confirmar, un PDF con la estructura de la sección "PDF del presupuesto". Incluye la observación en "Reparación volante" y **TOTAL ARS 2.987.200**, logotipo FT MOTORS, "X", la leyenda de no factura, la fecha larga, el cliente con dirección y CUIT, el vehículo con color y el pie con titular, CUIT y firma:

   > "Presupuesto para la Ranger blanca AF812QO de la Municipalidad del Pilar, Rivadavia 660 Pilar, CUIT 30-99900582-5. Cambio de embrague. Kit de embrague Luk / SKF 1.387.000, actuador hidráulico Luk / SKF 300.200, reparación volante 250.000 con observación rectificado de volante, apoyo del disco y de placa. Mano de obra 1.050.000."

2. Los tres repuestos aparecen en **Repuestos** de la web con su último precio y fecha.
3. "El kit de embrague ahora sale 1.450.000" → resumen → Confirmar: la web muestra el precio nuevo y el PDF anterior no cambia. Cancelar no cambia nada.
4. Con un borrador abierto, el mismo mensaje pregunta si el cambio va al catálogo, a este presupuesto o a ambos, y cada opción produce solo su efecto.
5. Desde la web se crea, edita (nombre y precio) y elimina un repuesto. Un nombre duplicado (sin distinguir mayúsculas) se rechaza. Un repuesto eliminado no se sugiere en el bot.
6. Un vehículo nuevo con un cliente ya registrado recibe la sugerencia de sus datos. Un dato opcional vacío de un vehículo existente se completa solo al confirmar. Reemplazar uno existente pide confirmación.
7. Con la IA deshabilitada, `/presupuesto`, `/vehiculo` y `/repuesto` permiten cargar observaciones, datos opcionales y repuestos, y el PDF resultante es igual.
8. Sin firma configurada, el PDF sale con línea para firmar. La firma no está en git ni accesible por URL.
9. La ficha del vehículo muestra los datos nuevos y las observaciones. La exportación tiene las columnas nuevas al final y las anteriores intactas.
10. Los datos, presupuestos, versiones y PDF anteriores siguen consultables y descargables. La suite Django completa, `manage.py check` y `makemigrations --check` pasan.
11. La pestaña Repuestos y sus formularios se ven y se usan con teclado en ambos modos, a 320, 390, 768 px y escritorio, sin desplazamiento horizontal.
12. El despliegue en la notebook se hace solo con autorización explícita previa del usuario, con backup previo por haber migraciones.

## Fuera de alcance

- Recargo o margen automático sobre repuestos (por ejemplo, costo × 1,9).
- Cliente como registro independiente de los vehículos.
- Historial de precios de repuestos.
- Observación general del presupuesto. "Referencia" variable.
- Editar datos del vehículo desde la web.
- Renombrar o eliminar repuestos desde el bot.
- Logo definitivo en archivo: queda como reemplazo posterior en un solo lugar.
- Proveedores, stock, facturación, comprobantes fiscales y consulta automática de precios a proveedores.
- Audio, fotos y más de una cuenta de Telegram.

## Supuestos y datos pendientes

- "Referencia: Mecánica" es fija. Si dependiera del trabajo, pasaría a ser un dato opcional.
- El lugar de la fecha es "Pilar", donde está el taller, en lugar de "Buenos Aires" como en el Excel.
- El usuario aporta el archivo de la firma (el del Excel sirve) y lo coloca en la notebook. Hasta entonces, el PDF sale con línea para firmar.
- El largo máximo de la observación y la validación del formato de CUIT se fijan al implementar. Deben rechazar con un mensaje claro y no truncar en silencio.

## Plan de tickets

- [01 — Observaciones por renglón](issues/01-observaciones.md)
- [02 — Datos opcionales de cliente y vehículo](issues/02-datos-opcionales-cliente-vehiculo.md)
- [03 — PDF profesional](issues/03-pdf-profesional.md)
- [04 — Repuestos en la web](issues/04-repuestos-web.md)
- [05 — Repuestos desde el bot](issues/05-repuestos-bot.md)
- [06 — Ficha del vehículo y exportación CSV](issues/06-ficha-y-exportacion.md)
- [07 — Recorrido de aceptación y regresiones](issues/07-aceptacion-y-regresiones.md)
- [08 — Despliegue en la notebook](issues/08-despliegue-notebook.md)

### Correcciones de la revisión de código (2026-11-17)

Orden de prioridad: primero lo que bloquea el uso o afecta datos.

- [09 — El reemplazo confirmado de un dato opcional no se guarda](issues/09-reemplazo-dato-opcional-confirmado.md) (alta)
- [10 — El borrador de la IA no se desbloquea al corregir datos opcionales](issues/10-borrador-ia-datos-opcionales-corregibles.md) (alta)
- [11 — Reglas de nombre y precio de repuestos unificadas entre web y bot](issues/11-reglas-repuestos-unificadas-web-bot.md) (media)
- [12 — `/vehiculo` no pide color al aceptar la sugerencia del cliente](issues/12-vehiculo-guiado-color-tras-sugerencia.md) (media)
- [13 — Sugerencia de datos del cliente en lenguaje natural](issues/13-sugerencia-cliente-en-lenguaje-natural.md) (media)
- [14 — Orden alfabético real del listado de Repuestos](issues/14-orden-alfabetico-repuestos.md) (baja)
- [15 — Cambio de precio con repuesto no catalogado en el borrador](issues/15-cambio-de-precio-con-repuesto-no-catalogado.md) (baja, requiere decisión)
- [16 — Pruebas faltantes de comportamientos de la especificación](issues/16-cobertura-de-pruebas-pendiente.md) (media)
- [17 — Verificaciones pendientes (no son errores confirmados)](issues/17-verificaciones-pendientes.md) (media)

Quedaron fuera de esta ronda, por ser mejoras opcionales: aplicar bloqueo contra escrituras pisadas en la edición web de repuestos, unificar constantes y validaciones repetidas (tope de importe, CUIT, largos máximos), corregir el glosario ("ítem" en la definición de Repuesto), un patrón de resguardo en `.gitignore` para la firma, dividir `runbot.py` y sacar "Pilar" de `pdf.py` hacia la identidad del taller.

## Cierre (2026-11-27)

Ampliación implementada y cerrada por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad. Las verificaciones manuales que quedaron sin registrar se anotan en el estado de cada ticket.
