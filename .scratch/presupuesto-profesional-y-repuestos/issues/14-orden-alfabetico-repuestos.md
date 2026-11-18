# 14: El listado de Repuestos no está en orden alfabético real

**Tipo:** error. **Prioridad:** baja (afecta la lectura del listado, no los datos).

**Status:** resuelto.

**Blocked by:** None (can start immediately).

**Origen:** revisión de código del 2026-11-17, hallazgo C6. Corrige el ticket [04](04-repuestos-web.md).

**Referencia:** [Especificación](../spec.md), sección "Repuestos en la web": "Listado del Catálogo de precios… Orden alfabético, con buscador por nombre".

## Problema y requisito afectado

El listado ordena por el nombre con la comparación por bytes de SQLite: primero todas las mayúsculas, después las minúsculas, y los nombres que empiezan con vocal acentuada al final. Los repuestos creados por el bot o la IA pueden estar en minúscula ("reparación volante", "filtro de aceite"), así que se mezclan fuera de lugar.

Verificado con SQLite en memoria: el orden de `Zapata, reparación volante, Árbol, amortiguador, Bujía` resulta `Bujía, Zapata, amortiguador, reparación volante, Árbol`.

## Pasos para reproducirlo

1. Tener repuestos con nombres "Zapata", "amortiguador" y "Árbol".
2. Abrir la pestaña **Repuestos**.

## Comportamiento actual y esperado

- **Actual:** "Zapata" aparece antes que "amortiguador", y "Árbol" queda al final.
- **Esperado:** orden alfabético natural del español, sin distinguir mayúsculas ni tildes: "amortiguador", "Árbol", "Zapata". Con el buscador activo, el resultado mantiene el mismo orden.

## Criterios de aceptación

- [ ] El listado ordena sin distinguir mayúsculas ni tildes.
- [ ] El orden se mantiene al buscar por nombre.
- [ ] Nombres que difieren solo en mayúsculas o tildes tienen un orden estable y predecible.
- [ ] No cambia el orden con que se sugieren repuestos en el bot, salvo que la especificación lo pida.
- [ ] No se requiere migración que modifique datos existentes.

## Pruebas necesarias

- Listado con nombres en minúscula, con tildes y con inicial en mayúscula mezclados: orden esperado.
- Búsqueda parcial con resultados mezclados: mismo orden.
- La prueba existente de orden se amplía (hoy solo usa nombres con inicial en mayúscula).
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Ninguna.
