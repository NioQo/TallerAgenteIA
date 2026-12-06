# Precio de compra y margen de beneficio en Repuestos

Estado: implementado en el PC (2026-12-05). Pendiente: llevarlo a la notebook con autorización.

## Decisiones (sesión de preguntas con el usuario)

- El catálogo guarda dos precios por repuesto: **precio de venta** (el sugerido para presupuestos, ya existía) y **precio de compra** (nuevo, opcional). Ver `GLOSSARY.md`.
- **Margen de beneficio** = recargo sobre la compra: (venta − compra) / compra. Se muestra el importe en ARS y el porcentaje sin decimales, por ejemplo "5000,00 (50 %)".
- El precio de compra, si se carga, debe ser mayor que 0. Vacío significa "no se conoce": compra y margen muestran "—".
- Margen negativo: se destaca en rojo con el texto "pérdida".
- Una sola fecha ("Última actualización") para el repuesto, sin historial de compras.
- Se carga solo desde la web (Nuevo repuesto / Editar). El bot de Telegram no cambia.
- Nunca aparece en el PDF ni en nada que reciba el cliente. Sí en la exportación (`catalogo_precios.csv`: `precio_compra`, `margen_porcentaje`).
- Sin filtros por margen. El encabezado "Margen de beneficio" es un botón de orden: primer toque de menor a mayor, el siguiente de mayor a menor, y así alterna. El encabezado "Repuesto" vuelve al orden alfabético. Los repuestos sin precio de compra quedan siempre al final; a igual margen, orden alfabético. El orden conserva la búsqueda por nombre. En celular, enlaces equivalentes sobre la lista.

## Demo

`python -m scripts.demo_repuestos --apply` agrega 12 repuestos ficticios (uno con pérdida y uno sin precio de compra). Se puede repetir: no duplica ni modifica repuestos existentes.

## Despliegue en la notebook (requiere autorización)

Copiar los archivos cambiados, `migrate` (0011), `collectstatic`, reiniciar `taller-web` y, si se quiere la demo, ejecutar el script anterior.
