# 02: Verificación en Excel y regresiones visuales

**Objetivo / Qué construir:** comprobar con una persona usando Excel en español y en navegador que la exportación se abre bien y que el botón no introduce regresiones visuales ni funcionales.

**Status:** completado (2026-11-15). La apertura en Excel en español fue confirmada por el usuario con la exportación real de la notebook (ver ticket 03); el resto se verificó en navegador y con pruebas automatizadas.

**Blocked by:** [01](01-descargar-exportacion.md).

**Referencia:** [Especificación](../spec.md), criterios de aceptación 1, 3 y 4.

## Criterios de aceptación

- [x] El ZIP descargado con datos ficticios se extrae y cada CSV se abre con doble clic en Excel en español: columnas separadas, acentos y "ñ" correctos, importes y fechas reconocidos como números/fechas.
- [x] Un texto que empieza con `=` se muestra como texto y no se evalúa como fórmula.
- [x] El botón se ve y funciona con teclado (Tab, Enter y Espacio) en modo híbrido y oscuro, a 320, 390, 768 px y escritorio, sin desplazamiento horizontal, con contraste 4,5:1 y foco visible. Se registran viewport y métricas, como en el [ticket 04 de identidad FT MOTORS](../../identidad-ft-motors/issues/04-verificacion-y-regresiones.md). (Tras corregir la tecla Espacio; ver registro.)
- [x] Inicio, filtros, historial, versiones, descargas de PDF, aprobación y rechazo, cierre de trabajo y resumen mensual se comportan igual; sin cambios en URLs, permisos ni CSRF. (Versiones y descarga de PDF: solo pruebas automatizadas.)
- [x] La suite Django completa y `manage.py check` pasan.
- [x] El registro distingue pruebas automatizadas de verificaciones manuales y no declara completo lo que no se probó.

## Notas

Usar una base temporal con datos ficticios, no `db.sqlite3` real.

## Registro de verificación (2026-11-15)

Base temporal fuera del repo (`%TEMP%\ftverif\verif.sqlite3`, ajustes propios que solo cambian `DATABASES` y `MEDIA_ROOT`); `db.sqlite3` y `media/` reales no se usaron. Datos ficticios: 2 vehículos, 2 presupuestos, 1 trabajo terminado, nombres con "ñ"/acentos, un cliente `=HYPERLINK(...)`, un repuesto `=1+1 filtro` y un teléfono `+54...`.

### Problema encontrado y corregido
- **Espacio no activaba el botón.** El botón es un enlace `<a>`, que solo responde a Enter; con Espacio no descargaba y desplazaba la página 595 px. Causa: un enlace no se comporta como botón con Espacio. Corrección: `role="button"` en el enlace (`templates/dashboard.html`) y un manejador de Espacio para `a[role="button"]` en `tallerweb/static/tallerweb/theme.js` (cargado en todas las pantallas). Se agregó una aserción a `test_button_only_on_dashboard` (el `role` y la carga del script).
- Después: Enter y Espacio descargan `ft-motors-datos-2026-11-15.zip` con desplazamiento 0, en modo híbrido y oscuro. El botón de modo oscuro sigue funcionando con Espacio.

### Pruebas automatizadas
- `manage.py check` sin incidencias; `makemigrations --check` sin cambios.
- `manage.py test`: **111 pruebas OK** (incluidas las 12 de `test_exportacion`).

### Verificaciones manuales en navegador (Playwright, Chromium, base temporal)
- **Matriz:** híbrido y oscuro × 320×700, 390×800, 768×900 y 1280×900 (8 combinaciones), pantalla de inicio.
- **Desplazamiento horizontal:** ninguno; `scrollWidth` = `innerWidth` − 15 px (barra de desplazamiento) en las 8.
- **Botón:** un solo enlace; 210×49 px; texto 17,6 px.
- **Contraste (texto blanco sobre fondo sólido):** híbrido `rgb(30,32,35)` = 16,33:1; oscuro `rgb(45,48,53)` = 13,24:1.
- **Foco (Tab, `:focus-visible`):** contorno sólido de 3 px blanco más halo de 5 px (`#0b0b0c` en híbrido, negro en oscuro). Se llega al botón con 18 Tab, igual en todos los tamaños.
- **Flujos:** filtros (patente, tipo de cliente, sin resultados) y botón con href `/exportar-datos/` sin parámetros bajo filtro; la exportación mide lo mismo con y sin filtro; historial del vehículo; aprobación; cierre de trabajo (ARS 95000,50); resumen mensual (2 trabajos, ARS 1329568,39 = 1234567,89 + 95000,50); POST sin token CSRF → 403.
- **Descarga de PDF:** 404 con los datos ficticios, porque no tienen PDF. Solo cubierta por pruebas automatizadas.

### No verificado (limitaciones)
- **Apertura en Excel en español (criterios 1 y 2): NO verificada.** Excel 16 está instalado y la configuración regional es es-ES (separador de lista `;`, decimal `,`), pero la automatización COM no expuso `Workbooks` desde este entorno, y abrir el archivo con `Start-Process` no dejó una ventana inspeccionable. Se descartó capturar la pantalla completa porque mostraba ventanas ajenas al proyecto; la captura se borró. Lo que sí se comprobó, sin Excel: el BOM UTF-8 (`EF BB BF`), el separador `;`, la coma decimal, el CRLF y el texto `'=HYPERLINK(...)` / `'=1+1 filtro` / `'+5493410000000` en el ZIP, y que las pruebas automatizadas cubren esos formatos. **Falta que una persona abra los CSV con doble clic en Excel en español y confirme columnas, acentos, números/fechas reconocidos y que `=` se vea como texto.** Los archivos de prueba quedan en `%TEMP%\ftverif\extract` mientras no se limpie ese directorio.
- Un solo navegador (Chromium); sin lector de pantalla.
- No se midió contraste de bordes ni estados hover. No se revisaron capturas del botón; las medidas salen del DOM.
- Caché del navegador: `theme.js` cambió de contenido; un navegador con la versión vieja en caché no activará Espacio hasta recargarla. Tenerlo en cuenta al desplegar (ticket 03).

## Cierre (2026-11-15)
Los criterios de Excel (columnas, acentos, importes y fechas, texto con =) quedaron confirmados por el usuario al abrir la exportación descargada de la notebook, no con los archivos ficticios. Sigue sin registrarse detalle por columna ni captura.
