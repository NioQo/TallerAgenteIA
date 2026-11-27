# 06: Ficha del vehículo y exportación CSV

**Objetivo / Qué construir:** mostrar los datos opcionales y las observaciones en la ficha web del vehículo y agregarlos al final de la exportación CSV.

**Status:** completado (implementado y verificado localmente en el ticket 07). Sin hallazgos en la revisión del 2026-11-17.

**Blocked by:** [01](01-observaciones.md) y [02](02-datos-opcionales-cliente-vehiculo.md).

**Referencia:** [Especificación](../spec.md), sección "Web del vehículo y exportación CSV"; [Exportación CSV](../../exportacion-csv/spec.md).

## Alcance

- **Ficha del vehículo:** color, dirección y CUIT cuando existan. Observación por repuesto y de la mano de obra en la tabla de cada presupuesto. Solo lectura.
- **Exportación:** columnas nuevas al final.
  - `vehiculos.csv`: `color`, `direccion_cliente`, `cuit_cliente`.
  - `presupuestos.csv`: `observacion_mano_de_obra`.
  - `repuestos_presupuestados.csv`: `observacion`.
  - Neutralización de fórmulas en las columnas nuevas de texto.
- Actualizar la especificación de exportación y el README: columnas nuevas y datos personales (dirección y CUIT).

## Criterios de aceptación

- [ ] La ficha muestra los datos nuevos y las observaciones. Sin datos, no hay etiquetas vacías.
- [ ] Las columnas existentes conservan nombre y orden, y las nuevas están al final. Las pruebas de exportación existentes siguen pasando, ajustando solo las listas de encabezados.
- [ ] Una observación que empieza con `=` se exporta con apóstrofo.
- [ ] Sin desplazamiento horizontal a 320 px con observaciones largas, en ambos modos.
- [ ] La suite completa y `manage.py check` pasan.
