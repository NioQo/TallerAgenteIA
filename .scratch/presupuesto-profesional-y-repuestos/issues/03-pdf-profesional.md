# 03: PDF profesional

**Objetivo / Qué construir:** rediseñar el PDF de los presupuestos nuevos con la estructura del Excel del taller, con un diseño profesional, el logotipo FT MOTORS, observaciones, datos opcionales y un pie con titular, CUIT y firma.

**Status:** cerrado (2026-11-27) por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad.

**Blocked by:** [01](01-observaciones.md) y [02](02-datos-opcionales-cliente-vehiculo.md).

**Referencia:** [Especificación](../spec.md), secciones "PDF del presupuesto" y "Firma escaneada".

## Alcance

- **Identidad del taller:** agregar el titular (Germán Tomkowicz) y el CUIT del taller (20-24786339-8) en el mismo lugar único que el resto de la identidad.
- **Logotipo** tipográfico "FT MOTORS" con Barlow Condensed, la fuente ya incluida en el proyecto. Se reemplaza en un solo lugar cuando haya archivo.
- **Encabezado:** "PRESUPUESTO", la caja "X", "DOCUMENTO NO VÁLIDO COMO FACTURA", número y versión, y "Pilar, D de mes de AAAA".
- **Cuerpo:**
  - Cliente con dirección y CUIT si existen, y "Referencia: Mecánica".
  - Saludo fijo y descripción del trabajo.
  - Vehículo con color si existe.
- **Tabla:** Repuesto | Cant. | Precio unit. | Importe | Observaciones, más la mano de obra con observación y el TOTAL ARS.
- **Pie:** titular, CUIT, dirección, teléfono y firma escaneada. La firma se lee de una ruta configurada por variable de entorno, fuera de git y no servida por la web. Sin firma, el pie lleva una línea para firmar.
- Los textos de usuario se siguen escapando. Los textos largos ajustan sin desbordar, y la tabla repite el encabezado si pasa de página.
- Los PDF ya emitidos no se regeneran ni se modifican.

## Criterios de aceptación

- [ ] Un PDF nuevo contiene todos los elementos de la sección "PDF del presupuesto". Un dato opcional ausente no deja renglones vacíos.
- [ ] El teléfono del cliente no aparece en el PDF.
- [ ] Con la firma configurada aparece la imagen. Sin firma, o con una ruta inválida, sale con línea para firmar y sin error.
- [ ] Ni la firma ni su ruta están en git. `.env.example` documenta la variable sin valor real.
- [ ] Un PDF ya emitido descargado desde el historial es el original.
- [ ] Revisión visual de un PDF de ejemplo (el del Excel) impreso o a tamaño real, con observaciones largas.
- [ ] Pruebas automáticas nuevas sobre el contenido del PDF. La suite completa y `manage.py check` pasan.

## Límites

No incluye logo en archivo, recargos, "Referencia" variable ni observación general.
