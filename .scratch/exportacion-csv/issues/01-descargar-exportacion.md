# 01: Descargar la exportación

**Objetivo / Qué construir:** agregar el botón "Exportar datos (CSV)" en la pantalla de inicio y la vista protegida que entrega un ZIP con los seis CSV, con el formato y el contenido de la especificación, más sus pruebas automáticas.

**Status:** completado (2026-11-15). La verificación visual y en Excel real queda para el ticket 02; el despliegue, para el 03.

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), secciones "Comportamiento", "Contenido" y "Formato".

## Alcance

- Nueva URL protegida con sesión (sin sesión redirige al acceso) que solo responde a lectura y devuelve `ft-motors-datos-AAAA-MM-DD.zip`.
- Seis CSV: `vehiculos`, `presupuestos`, `repuestos_presupuestados`, `trabajos_terminados`, `repuestos_utilizados` y `catalogo_precios`, con las columnas de la especificación.
- Solo versiones vigentes; sin borradores, usuarios, PDF, identificadores internos ni clave de confirmación.
- Formato: `;`, coma decimal sin miles, UTF-8 con BOM, fechas `AAAA-MM-DD` en hora de Buenos Aires, encabezados en español.
- Neutralización de textos que empiezan con `=`, `+`, `-` o `@` solo en columnas de texto.
- Botón en la pantalla de inicio con estilo secundario, independiente de los filtros.

## Criterios de aceptación

- [x] Sin sesión, la descarga redirige al acceso; con sesión, entrega el ZIP con el nombre esperado.
- [x] El ZIP contiene exactamente los seis archivos con los encabezados de la especificación, también con la base vacía.
- [x] Una versión histórica y sus repuestos no aparecen; un borrador no aparece; `version` refleja la versión vigente.
- [x] Importes con coma decimal y sin separador de miles; fechas en `AAAA-MM-DD` según la hora de Buenos Aires.
- [x] Un texto que empieza con `=`, `+`, `-` o `@` se exporta con apóstrofo; los importes y fechas no se alteran.
- [x] Los filtros de la pantalla de inicio no cambian el contenido de la exportación.
- [x] La exportación no modifica la base ni `media/`; no hay migraciones.
- [x] La suite Django completa y `manage.py check` pasan; no cambian las URLs ni el comportamiento existentes.

## Límites

No incluye exportación filtrada, selección de formato, versiones históricas, `.xlsx` ni cambios en Telegram o `/admin/`.

## Evidencia de verificación

- Implementación: `tallerweb/export.py` (ZIP y CSV), vista `export_data` (solo `GET`/`HEAD`, con sesión) en `/exportar-datos/` y botón en `templates/dashboard.html`.
- `python manage.py test tallerweb.test_exportacion`: 12 pruebas nuevas, OK (sesión, nombre con fecha de Buenos Aires, seis archivos, base vacía, versiones históricas y borradores, formato, fórmulas, datos excluidos, filtros, solo lectura, botón solo en inicio).
- `python manage.py test`: 111 pruebas, OK. `manage.py check` y `makemigrations --check`: sin cambios.

## Limitaciones

- No se abrió el ZIP en Excel en español ni se revisó el botón en navegador (320/390/768 px, modo oscuro, teclado): corresponde al ticket 02.
- No se probó con los datos reales de la notebook: corresponde al ticket 03.
- Los teléfonos que empiezan con `+` (por ejemplo `+54...`) se exportan con apóstrofo, porque `telefono_cliente` es una columna de texto.
- El README todavía dice que el botón no existe; se actualizará junto con el cierre de la ampliación.
