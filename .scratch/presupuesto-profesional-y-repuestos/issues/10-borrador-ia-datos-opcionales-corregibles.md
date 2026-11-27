# 10: El borrador de la IA no se desbloquea al corregir datos opcionales inválidos o en conflicto

**Tipo:** error. **Prioridad:** alta (bloquea el uso: la única salida es descartar el borrador).

**Status:** resuelto (2026-11-17, commit bcf71f8). Pruebas de corrección de CUIT, color y dirección y de conflicto con el dato registrado en `tallerweb/tests.py`.

**Blocked by:** [09](09-reemplazo-dato-opcional-confirmado.md), solo para la prueba de punta a punta del reemplazo. El resto puede empezar de inmediato.

**Origen:** revisión de código del 2026-11-17, hallazgos C2 y C3. Corrigen el ticket [02](02-datos-opcionales-cliente-vehiculo.md). Comparten causa: la fusión de correcciones del borrador de la IA conserva para siempre ciertas advertencias sobre datos opcionales.

**Referencia:** [Especificación](../spec.md), secciones "Datos opcionales de cliente y vehículo" y "Supuestos y datos pendientes" ("deben rechazar con un mensaje claro"), y criterio de aceptación 6.

## Problema y requisito afectado

El rechazo de un CUIT mal formado, de un color o dirección demasiado largos, o la advertencia de que un dato opcional difiere del registrado, se guarda como "incertidumbre" del borrador. Cuando el Operador manda el dato corregido, esas advertencias **no se eliminan** (solo se limpian las de datos obligatorios y las de importes y observación). Mientras quede una incertidumbre, el borrador se considera incompleto y no se puede avanzar.

## Pasos para reproducirlo

**C2 (dato inválido):**
1. Enviar un presupuesto en lenguaje natural con un CUIT de menos de 11 dígitos (por ejemplo, "CUIT 123").
2. El bot avisa "El CUIT del cliente debe tener 11 dígitos".
3. Responder con el CUIT correcto (30-99900582-5).

**C3 (dato en conflicto):**
1. Con un vehículo registrado con color "Negra", enviar un mensaje que traiga "Blanca" y dejar el borrador incompleto (por ejemplo, sin mano de obra).
2. El bot agrega "color: el vehículo registrado tiene otro dato; confirma o corrige".
3. Responder con la mano de obra y, para conservar el color, repetir "Negra".

## Comportamiento actual y esperado

- **Actual (reproducido ejecutando la fusión de correcciones en `manage.py shell`, sin tocar datos):**
  - Tras corregir el CUIT, las incertidumbres siguen siendo `['El CUIT del cliente debe tener 11 dígitos.']`.
  - Tras repetir el color registrado, sigue `['color: el vehículo registrado tiene otro dato; confirma o corrige.']`.
  - Resultado: el borrador queda siempre incompleto y solo se puede descartar. No recorrí el flujo completo por Telegram.
- **Esperado:** una corrección que aporta un dato válido para ese campo elimina la advertencia anterior de ese campo (CUIT, color, dirección), igual que ya ocurre con datos obligatorios e importes. Si la corrección sigue siendo inválida, la advertencia se mantiene con un mensaje claro. Si la corrección coincide con el dato registrado, la advertencia desaparece y no se pide reemplazo.

## Criterios de aceptación

- [ ] Corregir un CUIT inválido con uno válido deja el borrador completable.
- [ ] Corregir un color o una dirección demasiado largos con uno válido deja el borrador completable.
- [ ] Repetir el dato registrado resuelve la advertencia "el vehículo registrado tiene otro dato".
- [ ] Mandar un dato distinto del registrado lleva al paso de confirmación de reemplazo (ver ticket 09).
- [ ] Una corrección que sigue siendo inválida mantiene el aviso con un mensaje claro, sin truncar en silencio.
- [ ] Las advertencias de otros campos y las de repuestos no se eliminan por error.
- [ ] El formato de CUIT sigue validándose igual (11 dígitos) y no se aceptan datos inválidos en el presupuesto confirmado.

## Pruebas necesarias

- Fusión de correcciones: CUIT inválido → CUIT válido; color largo → color válido; dirección larga → dirección válida. Cada caso termina con borrador completo.
- Dato en conflicto: repetir el registrado resuelve; mandar otro distinto pide confirmación.
- Una corrección inválida mantiene la advertencia; una advertencia de otro campo no se elimina.
- Prueba de punta a punta con el flujo del ticket 09: conflicto → "Reemplazar" → Confirmar → dato nuevo guardado.
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Depende de [09](09-reemplazo-dato-opcional-confirmado.md) solo para la prueba de punta a punta del reemplazo.
