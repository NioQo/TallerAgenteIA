# 04: Repuestos en la web

**Objetivo / Qué construir:** agregar la pestaña "Repuestos" para listar, buscar, crear, editar y eliminar repuestos del Catálogo de precios.

**Status:** completado (implementado y verificado localmente en el ticket 07). La revisión del 2026-11-17 encontró correcciones en los tickets [11](11-reglas-repuestos-unificadas-web-bot.md) y [14](14-orden-alfabetico-repuestos.md).

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), sección "Repuestos en la web".

## Alcance

- Enlace "Repuestos" en la navegación, con indicación de página actual.
- Listado con Repuesto | Último precio (ARS) | Última actualización, en orden alfabético, con buscador por nombre y estado vacío.
- Formularios para crear y editar nombre y precio, y eliminación con paso de confirmación. Todo con POST, CSRF y sesión obligatoria.
- **Validación:**
  - Nombre obligatorio, hasta 200 caracteres y único sin distinguir mayúsculas.
  - Precio no negativo, con hasta dos decimales y dentro del rango permitido.
  - Errores en español junto al campo.
- Las operaciones no tocan presupuestos, trabajos ni PDF.
- Estilos FT MOTORS en los modos híbrido y oscuro.

## Criterios de aceptación

- [ ] Sin sesión, las URLs nuevas redirigen al acceso. Con GET no se modifica nada.
- [ ] Crear, editar y eliminar funcionan. Un duplicado ("kit de embrague" vs. "Kit de Embrague") se rechaza al crear y al renombrar.
- [ ] Editar el precio actualiza "Última actualización". Los presupuestos que usaban ese repuesto no cambian.
- [ ] El buscador encuentra por parte del nombre, sin distinguir mayúsculas.
- [ ] Teclado, foco visible, contraste 4,5:1 y sin desplazamiento horizontal a 320, 390, 768 px y escritorio, en ambos modos.
- [ ] Pruebas automáticas nuevas. La suite completa y `manage.py check` pasan. Las URLs existentes no cambian.

## Límites

Sin historial de precios, roles nuevos ni importación masiva.
