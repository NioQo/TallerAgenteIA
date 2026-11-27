# 11: Reglas de nombre y precio de repuestos unificadas entre la web y el bot

**Tipo:** error de datos y requisito incumplido. **Prioridad:** media (puede dejar repuestos duplicados y hacer que el bot elija en silencio).

**Status:** resuelto (2026-11-17, commits c1dd4cd y 8dc2e50). No se agregó restricción de unicidad en la base de datos ni migración. La revisión de duplicados en los datos reales de la notebook sigue en el [17](17-verificaciones-pendientes.md).

**Blocked by:** None (can start immediately).

**Origen:** revisión de código del 2026-11-17, hallazgos C5 y E2, más un caso límite del alta desde el bot. Comparten causa: la web, el bot y la confirmación de presupuestos aplican reglas distintas.

**Referencia:** [Especificación](../spec.md), secciones "Repuestos en la web" ("El nombre es único sin distinguir mayúsculas… Validación de importes igual que en el bot") y "Repuestos desde el bot" ("Nunca elige en silencio"); criterio de aceptación 5. Corrige los tickets [04](04-repuestos-web.md) y [05](05-repuestos-bot.md).

## Problema y requisito afectado

Hay tres criterios distintos para decidir si dos nombres de repuesto son el mismo:
- **Web:** solo ignora mayúsculas.
- **Bot (alta y cambio de precio):** ignora mayúsculas, tildes y espacios repetidos.
- **Confirmación de presupuestos (actualización del catálogo):** coincidencia insensible a mayúsculas del motor de base de datos.

Consecuencias comprobadas:
- La web permite crear "Bujía" y "Bujia" (o "Disco de embrague" y "Disco  de embrague") como repuestos distintos. Verificado: para el bot ambos nombres son iguales; para la web no.
- Con esos dos repuestos, el bot encuentra **dos coincidencias exactas** y se queda en silencio con la última, sin preguntar, lo que contradice "Nunca elige en silencio".
- El precio se valida con código distinto en la web y en el bot. Verificado: la web rechaza "12,50" y el bot lo acepta como 12,50. Con el campo numérico del navegador el efecto práctico es menor, pero la especificación pide la misma validación.
- Un alta desde el bot que coincida con un nombre creado un instante antes desde la web puede terminar con un error no controlado (la web sí lo captura).

## Pasos para reproducirlo

1. En la web, crear el repuesto "Bujía" y luego "Bujia". Ambos se aceptan.
2. Desde el bot, consultar o cambiar el precio de "bujía". El bot toma una de las dos sin preguntar.

## Comportamiento actual y esperado

- **Actual:** dos repuestos equivalentes conviven y el bot elige uno sin avisar.
- **Esperado:**
  - Una sola regla de "mismo nombre" (sin distinguir mayúsculas, tildes ni espacios repetidos) usada por la web al crear y renombrar, por el bot y por la confirmación de presupuestos.
  - La web rechaza crear o renombrar un repuesto cuyo nombre equivale a otro existente, con un mensaje claro.
  - Si por datos previos igual existen varias coincidencias exactas, el bot pregunta cuál es, sin elegir en silencio.
  - La web y el bot aceptan y rechazan los mismos precios, con el mismo mensaje.
  - Un alta concurrente duplicada se responde con un mensaje claro, sin error no controlado.

## Criterios de aceptación

- [ ] La web rechaza "Bujia" si existe "Bujía" (y variantes de mayúsculas y espacios), al crear y al renombrar. Renombrar un repuesto con su propio nombre sigue permitido.
- [ ] Con varias coincidencias exactas ya existentes, el bot muestra la pregunta de cuál es en consultas, cambios de precio y altas.
- [ ] La confirmación de un presupuesto actualiza el repuesto equivalente existente y no crea uno duplicado por diferencias de tildes o espacios.
- [ ] Mismos precios válidos e inválidos en web y bot (no negativo, hasta dos decimales, dentro del rango), con el mismo texto de error.
- [ ] Un alta duplicada concurrente no produce un error no controlado en el bot.
- [ ] Crear, editar o eliminar no afecta presupuestos, trabajos ni PDF existentes.
- [ ] Se revisó si hay duplicados equivalentes en los datos reales antes de desplegar (ver ticket [17](17-verificaciones-pendientes.md)); esta corrección no borra ni fusiona repuestos por su cuenta.

## Pruebas necesarias

- Web: crear y renombrar con variantes de mayúsculas, tildes y espacios (rechazo) y con su propio nombre (aceptación).
- Bot: dos repuestos equivalentes preexistentes producen la pregunta, no una elección silenciosa.
- Confirmación de presupuesto con nombre equivalente sin tildes: una sola fila de catálogo.
- Tabla de precios: mismo resultado en web y bot para "12,50", "12.50", "10.000", "-1", "1e5", valor máximo y excedido.
- Alta duplicada concurrente simulada (la inserción falla por unicidad): respuesta controlada.
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Ninguna. Si se decide reforzar la unicidad en la base de datos con una migración, se necesita primero el resultado de la revisión de datos reales (ticket 17) y un backup previo, y el despliegue requiere autorización explícita.
