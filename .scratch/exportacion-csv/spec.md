# Exportación de datos a CSV

## Objetivo

Permitir que una persona con sesión iniciada descargue, con un botón, una **Exportación de datos** del taller en archivos CSV, para llevarla a Excel o a cualquier aplicación de análisis de datos.

Esta ampliación es independiente del trabajo ya completado: la demo base ([Demo de presupuestos para taller](../demo-taller/spec.md)), el [asistente de Telegram](../asistente-ia-presupuestos/spec.md), el [rediseño web](../rediseno-web/spec.md), las [correcciones de revisión final](../correcciones-revision-final/spec.md) y la [identidad FT MOTORS y modo oscuro](../identidad-ft-motors/spec.md). La demo base excluyó la exportación de datos de forma expresa ([ticket 09](../demo-taller/issues/09-buscar-y-filtrar-historiales.md)); esta ampliación la agrega sin modificar ese ticket. No afirma que esté implementada.

## Comportamiento

- **Botón:** "Exportar datos (CSV)" en la pantalla de inicio (Vehículos del taller), con estilo de acción secundaria para no competir con "Buscar y filtrar". No aparece en la pantalla de acceso ni en otras pantallas.
- **Descarga:** un solo clic descarga **un ZIP** con seis CSV. Nombre del archivo: `ft-motors-datos-AAAA-MM-DD.zip`, con la fecha local (Buenos Aires) de la exportación.
- **Siempre exporta todo:** ignora los filtros aplicados en la pantalla de inicio.
- **Acceso:** cualquier usuario con sesión iniciada. Sin sesión, redirige al acceso, igual que el resto del panel. No se crean roles ni permisos.
- **Solo lectura:** no modifica datos, PDF ni la base; no requiere migraciones.
- **Tabla vacía:** su CSV se incluye igualmente, solo con los encabezados.

## Contenido

Se exportan seis conjuntos de datos, relacionados entre sí por **patente** y **número de presupuesto** (no por identificadores internos):

| Archivo | Columnas |
|---|---|
| `vehiculos.csv` | patente · marca · modelo · tipo_cliente · nombre_cliente · telefono_cliente · fecha_registro · color · direccion_cliente · cuit_cliente |
| `presupuestos.csv` | numero · version · patente · fecha · descripcion · mano_de_obra · total_repuestos · total · estado · observacion_mano_de_obra |
| `repuestos_presupuestados.csv` | numero_presupuesto · repuesto · cantidad · precio_unitario · subtotal · observacion |
| `trabajos_terminados.csv` | numero_presupuesto · patente · fecha_cierre · importe_final_cobrado |
| `repuestos_utilizados.csv` | numero_presupuesto · repuesto · cantidad |
| `catalogo_precios.csv` | repuesto · precio_sugerido · ultima_actualizacion · precio_compra · margen_porcentaje |

- **Solo versiones vigentes:** `presupuestos.csv` tiene una fila por presupuesto vigente y `repuestos_presupuestados.csv` solo los repuestos de esas versiones. Las versiones históricas no se exportan; `version` queda como dato informativo de cuántas veces se corrigió. Los trabajos terminados no cambian, porque solo se cierra la versión vigente.
- `total_repuestos` es un valor calculado (suma de los subtotales de los repuestos presupuestados).
- `precio_sugerido` es el precio de venta. `precio_compra` y `margen_porcentaje` (recargo sobre la compra, entero) quedan vacíos si no se conoce el precio de compra. Ver `.scratch/margen-repuestos/spec.md`.
- Estado y tipo de cliente salen como texto legible ("Trabajo terminado", "Municipalidad").
- **Datos personales:** `vehiculos.csv` incluye nombre, teléfono, dirección y CUIT del cliente. El archivo descargado queda fuera de la protección de la web; el README lo advierte. Las observaciones pueden contener información sensible del trabajo.
- **Excluidos:** borradores de presupuesto, usuarios y contraseñas, archivos PDF, rutas de PDF, identificadores internos y clave de confirmación.

## Formato (pensado para Excel en español)

- Separador `;`, fin de línea compatible con Excel, UTF-8 con BOM (acentos y "ñ" correctos con doble clic).
- Importes en ARS con coma decimal y sin separador de miles (por ejemplo, `125000,50`).
- Fechas `AAAA-MM-DD` en hora de Buenos Aires.
- Encabezados en español, como en la tabla anterior.
- **Protección contra fórmulas:** en las columnas de texto, un valor que empieza con `=`, `+`, `-` o `@` se exporta con un apóstrofo (`'`) al inicio. Las columnas numéricas y de fecha no se modifican.
- Pandas, Power BI y similares leen el formato indicando `sep=";"` y `decimal=","`.

## Compatibilidad que se conserva

- No cambian las URLs existentes, la autenticación, CSRF, los filtros combinables, el historial, las versiones, las descargas de PDF, la aprobación y el rechazo, el cierre de trabajo, el importe final cobrado ni el resumen mensual.
- Se mantienen la identidad FT MOTORS, los modos híbrido y oscuro y la ausencia de desplazamiento horizontal desde 320 px.
- El bot de Telegram, `/admin/` y los PDF no se tocan.

## Criterios de aceptación

1. La suite Django completa y `manage.py check` pasan.
2. Pruebas automáticas nuevas cubren: acceso sin sesión (redirige al acceso), ZIP con los seis archivos y sus encabezados, exclusión de versiones históricas y de borradores, formato de importes y fechas, neutralización de fórmulas, base vacía y que los filtros no afecten el contenido.
3. El ZIP abierto en Excel en español muestra columnas separadas, acentos correctos e importes numéricos.
4. El botón se ve y funciona con teclado en ambos modos, a 320, 390, 768 px y escritorio, sin desplazamiento horizontal ni pérdida de contraste.
5. En la notebook, con autorización explícita previa, la descarga se verifica con los datos reales.

## Fuera de alcance

- Exportar solo lo filtrado, o elegir el formato al exportar.
- Exportar versiones históricas de presupuestos o borradores.
- Excel nativo (`.xlsx`), exportación desde Telegram o exportaciones programadas.
- Roles o permisos nuevos.
- Importar datos desde CSV.

## Plan de tickets

- [01 — Descargar la exportación](issues/01-descargar-exportacion.md)
- [02 — Verificación en Excel y regresiones visuales](issues/02-verificacion-excel-y-regresiones.md)
- [03 — Despliegue y verificación en la notebook](issues/03-despliegue-notebook.md)

## Cierre (2026-11-27)

Ampliación implementada y cerrada por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad. Las verificaciones manuales que quedaron sin registrar se anotan en el estado de cada ticket.
