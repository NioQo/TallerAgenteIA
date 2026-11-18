# 13: La sugerencia de datos del cliente falta en el presupuesto en lenguaje natural

**Tipo:** requisito incumplido. **Prioridad:** media.

**Status:** resuelto (2026-11-17). Pruebas en `NaturalLanguageCustomerSuggestionTests`.

**Blocked by:** None (can start immediately). Conviene hacerlo después del [12](12-vehiculo-guiado-color-tras-sugerencia.md) para reutilizar la misma sugerencia, pero no es obligatorio.

**Origen:** revisión de código del 2026-11-17, hallazgo A1. Corrige el ticket [02](02-datos-opcionales-cliente-vehiculo.md).

**Referencia:** [Especificación](../spec.md), sección "Datos opcionales de cliente y vehículo": "Vehículo nuevo con un cliente ya registrado: si el nombre del cliente coincide con el de otro vehículo, el bot **sugiere** sus datos (tipo, teléfono, dirección y CUIT) y el Operador los acepta o corrige"; criterio de aceptación 6.

## Problema y requisito afectado

La búsqueda de un cliente ya registrado por nombre solo se usa en el flujo guiado `/vehiculo`. Cuando el Operador pide un presupuesto en lenguaje natural para una **patente nueva** de un cliente que ya existe (por ejemplo, otro patrullero de la Municipalidad), el bot pide uno por uno los datos que faltan (tipo y teléfono) en lugar de sugerir los del cliente registrado. La especificación no limita la sugerencia al comando guiado.

## Pasos para reproducirlo

1. Tener registrado un vehículo de "Municipalidad del Pilar" con tipo, teléfono, dirección y CUIT.
2. Enviar en lenguaje natural un presupuesto para una patente nueva de "Municipalidad del Pilar", sin teléfono ni tipo.
3. Observar que el bot pregunta los datos faltantes en vez de sugerir los del cliente.

## Comportamiento actual y esperado

- **Actual (según lectura del código; no probé el recorrido por Telegram):** pregunta tipo y teléfono como si el cliente fuera desconocido.
- **Esperado:** si el nombre del cliente coincide con el de otro vehículo y el vehículo es nuevo, el bot muestra los datos sugeridos (tipo, teléfono, dirección y CUIT) y el Operador **acepta o corrige**. Nunca se copian en silencio. Si hay más de un cliente que coincide con datos distintos, el bot pregunta cuál es. Un dato que el mensaje ya trae (por ejemplo, otra dirección) tiene prioridad sobre la sugerencia y no se pisa sin avisar.

## Criterios de aceptación

- [ ] Un vehículo nuevo con un cliente registrado recibe la sugerencia de sus datos en el flujo en lenguaje natural.
- [ ] Aceptar completa tipo, teléfono, dirección y CUIT y permite continuar el presupuesto.
- [ ] Corregir permite informar otros datos y no guarda los sugeridos.
- [ ] Nada se guarda sin confirmar el presupuesto. Descartar o cancelar no crea vehículo ni cambia datos.
- [ ] Con clientes homónimos con datos distintos, el bot pregunta cuál es y no elige en silencio.
- [ ] Un vehículo ya registrado no recibe la sugerencia (se mantiene el comportamiento actual).
- [ ] Un cliente sin coincidencia se comporta como hasta ahora.
- [ ] Si la IA no está disponible, el flujo guiado sigue funcionando.

## Pruebas necesarias

- Patente nueva + cliente registrado: aparece la sugerencia; aceptar → presupuesto completable; corregir → datos corregidos.
- Dos clientes homónimos con datos distintos: pregunta.
- Dato del mensaje distinto de la sugerencia: prevalece el del mensaje y el resumen lo muestra.
- Patente ya registrada y cliente sin coincidencia: sin cambios de comportamiento.
- Descartar: no queda vehículo ni dato nuevo.
- Regresión: suite completa, `manage.py check` y `makemigrations --check`.

## Dependencias

Ninguna estricta. Relacionado con [12](12-vehiculo-guiado-color-tras-sugerencia.md).
