# 07: Recorrido de aceptación y regresiones

**Objetivo / Qué construir:** verificar en el PC, con datos de prueba, el recorrido completo del presupuesto del Excel y las regresiones, y registrar qué se verificó realmente.

**Status:** en progreso.

**Blocked by:** [01](01-observaciones.md) a [06](06-ficha-y-exportacion.md).

**Referencia:** [Especificación](../spec.md), sección "Criterios de aceptación".

## Condición

No arrancar el bot real en el PC: Telegram da `Conflict` con la notebook. El recorrido de Telegram se verifica con pruebas automáticas en el PC, o en la notebook después del ticket 08. La web se puede verificar en el PC con una base de prueba, no con `db.sqlite3` desactualizada tratada como real.

## Criterios de aceptación

- [ ] Criterios 1 a 11 de la especificación cubiertos por pruebas automáticas o verificación manual, indicando cuál en cada caso.
- [ ] El PDF del ejemplo del Excel se revisa visualmente y el total es ARS 2.987.200.
- [ ] Regresiones: presupuesto sin observaciones ni datos opcionales, presupuesto de solo mano de obra, corrección de un presupuesto anterior a la ampliación, aprobación y cierre, resumen mensual, filtros, descarga de PDF anteriores y exportación.
- [ ] Pestaña Repuestos y ficha del vehículo revisadas en ambos modos a 320, 390, 768 px y escritorio.
- [ ] README actualizado: Repuestos en la web, `/repuesto`, observaciones, datos opcionales, variable de la firma y ampliación de la exportación.
- [ ] Registro de evidencia y limitaciones en este ticket.

## Comments

### 2026-11-16 — Verificación local parcial

- Suite Django: **169 pruebas pasan** con `manage.py test`. La primera ejecución no tenía `pypdf` instalado en `.venv`; se instaló la dependencia ya declarada en `requirements.txt` y se repitió la suite.
- `manage.py check`: pasa, sin problemas.
- `makemigrations --check --dry-run`: pasa, sin cambios pendientes.
- Se actualizaron dos pruebas del recorrido guiado de catálogo para reflejar el paso nuevo de observación opcional antes de agregar el repuesto.
- README actualizado para reflejar que esta ampliación está implementada localmente y que el despliegue sigue pendiente.
- No se inició el bot ni se usó la base `db.sqlite3` local como datos actuales.
- Pendiente: recorrido visual web en ambos modos y a 320/390/768 px/escritorio; revisión visual del PDF del ejemplo y verificación de total ARS 2.987.200; exportación y regresiones manuales de extremo a extremo. No se verificó la firma real ni se desplegó en la notebook.
