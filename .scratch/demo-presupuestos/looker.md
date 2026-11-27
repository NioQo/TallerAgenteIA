# Dashboard de demostración · FT Motors

Usá [looker-demo.csv](looker-demo.csv), generado a partir de la misma exportación que descarga la web. Tiene una fila por presupuesto ficticio y no contiene nombres, patentes ni contactos. No subas a Google el ZIP completo: también incluye los registros ajenos a la demo.

1. Importá el CSV en una hoja privada de Google Sheets. Usá coma como separador. Si los importes con punto decimal se leen como texto, configurá la hoja con ubicación Estados Unidos antes de importar.
2. En Looker Studio, creá un informe y conectá esa hoja. Confirmá que `fecha_presupuesto` y `fecha_cierre` sean fechas y que los importes sean numéricos; mostralos en ARS.
3. Agregá controles de tipo de cliente y reparación. Configurá la fecha por gráfico: `fecha_presupuesto` para la actividad comercial y `fecha_cierre` para los cobros.

| Gráfico | Configuración | Qué permite decidir |
| --- | --- | --- |
| Seguimiento de pendientes | Filtrá `pendiente_30_dias = 1`. Mostrá `numero`, `tipo_cliente`, `tipo_reparacion`, `dias_pendiente` y `total_presupuestado_ars`. Ordená por importe descendente. | A quién llamar primero y por cuánto. |
| Aprobación por reparación | Barras por `tipo_reparacion` con `SUM(aprobado_o_terminado) / SUM(decision_tomada)` como porcentaje. Mostrá también `SUM(decision_tomada)`. | Dónde revisar la oferta. Los pendientes no cuentan como rechazados. |
| Diferencia frente a lo presupuestado | Filtrá `estado = Trabajo terminado`. Por reparación, mostrá `SUM(desvio_ars)` y la cantidad de trabajos. | En qué reparación revisar el alcance o sumar repuestos al presupuesto inicial. No mide margen. |
| Actividad y cobros | Dos series mensuales separadas: `SUM(total_presupuestado_ars)` por fecha del presupuesto y `SUM(cobrado_ars)` por fecha de cierre. | Distinguir propuestas de dinero efectivamente cobrado. |

La antigüedad de los pendientes se calcula al generar el CSV. Con el archivo inicial se ven 6 pendientes de al menos 30 días por ARS 4.122.100; 4 son de embrague, por ARS 3.119.380. Frenos tiene 12 aprobaciones sobre 12 decisiones, frente a 1 de 7 en embrague. En suspensión se cobraron ARS 315.869,70 más de lo presupuestado entre 5 trabajos cerrados. Son patrones ficticios para mostrar cómo interpretar el tablero, no resultados del taller.
