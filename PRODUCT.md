# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Operador:** persona autorizada que registra vehículos, prepara o corrige presupuestos, cambia su estado, cierra trabajos y mantiene el catálogo de precios. Puede ser el mecánico o su ayudante (ver `GLOSSARY.md`).
- **Los dos socios de FT MOTORS:** hoy arman los presupuestos en Excel desde sus casas, no en el taller. La web tiene que reemplazar esa planilla: se usa desde una computadora en casa tanto como desde la PC del taller, y a veces desde el celular.
- **El cliente del taller** (particular o Municipalidad) no usa la web: recibe el presupuesto en PDF.

## Product Purpose

Panel interno de FT MOTORS para llevar vehículos, clientes, presupuestos (con versiones), trabajos terminados, catálogo de precios de repuestos, indicadores y resumen mensual de cobros. Convive con un bot de Telegram que hace lo mismo desde el teléfono; ambos escriben en la misma base.

Éxito: los socios dejan de usar Excel para presupuestar, porque preparar, corregir, duplicar y seguir un presupuesto en la web es más rápido y más seguro que en la planilla.

## Positioning

Hecho a medida de un taller real: conoce sus patentes, sus clientes municipales, su catálogo de precios con margen de beneficio, y emite el PDF con la identidad y la firma del titular. No es un ERP genérico ni un sistema de facturación.

## Operating Context

- Trabajo administrativo, no de vitrina: se cargan renglones, importes y patentes; se compara, se corrige, se descarga el PDF y se manda.
- Uso mixto: computadora en casa de los socios, PC del taller y celular. Corre en una notebook Linux del taller y se accede por Tailscale.
- Bot de Telegram en paralelo; un presupuesto puede empezar en el bot y seguirse en la web.
- Datos sensibles: nombres, teléfonos, CUIT y direcciones de clientes; precios de compra internos.

## Capabilities and Constraints

- Django con plantillas del servidor, CSS y JS sin compilación ni frameworks del lado del cliente. Fuentes incluidas en el proyecto, sin CDN.
- Pantallas: acceso, vehículos (listado, ficha, editar, unificar), presupuestos (documento, tablero, lista, nuevo/editor, revisión, estados), repuestos (catálogo), indicadores, resumen mensual, cierre de trabajo.
- No se cambian URLs, permisos, CSRF, cálculos ni importes por cambios de presentación.
- Las versiones confirmadas y sus PDF son inmutables.
- Terminología del dominio en `GLOSSARY.md` (por ejemplo, "repuesto" y no "ítem", "unificar" y no "fusionar").
- Estados de presupuesto: pendiente, aprobado, rechazado, trabajo terminado.

## Brand Commitments

- Nombre **FT MOTORS**, lema "Tu vehículo en manos expertas", teléfono y dirección centralizados en `tallerweb/identity.py`.
- Logo real: pickup con "FT MOTORS" en cursiva pesada (`tallerweb/static/tallerweb/logo-ft-motors-pdf.png`, negro sobre transparente). Se usa también en la web.
- Colores del cartel del taller: negro y rojo como base de marca.
- Modo claro y modo oscuro con botón para alternar; la elección se recuerda en el navegador.
- El PDF del presupuesto queda fuera de los rediseños de la web.

## Evidence on Hand

- Datos reales de la demo en la notebook servidor (no en el PC). Presupuestos de demostración DEMO-001 a DEMO-050.
- Logo real del taller y firma escaneada del titular (la firma nunca se versiona).
- No hay testimonios, fotos del taller ni métricas de uso: no inventarlos.

## Product Principles

1. Más rápido que la planilla: cada tarea frecuente (presupuestar, corregir, duplicar, buscar por patente) se hace en menos pasos que en Excel.
2. Los importes mandan: totales, márgenes y estados se leen de un vistazo y nunca son ambiguos.
3. Lo emitido no se toca: versiones y PDF confirmados son inmutables; la interfaz lo deja claro.
4. Las palabras del taller: la interfaz habla como el glosario, en español rioplatense.

## Accessibility & Inclusion

Contraste WCAG 4,5:1 en texto normal en ambos modos, foco visible, uso completo con teclado, sin desplazamiento horizontal desde 320 px, errores identificables también por forma y texto.
