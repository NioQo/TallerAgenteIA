# 02: Datos opcionales de cliente y vehículo

**Objetivo / Qué construir:** agregar color del vehículo y dirección y CUIT del cliente como datos opcionales del vehículo. Sugerirlos cuando el cliente ya existe y completarlos en vehículos registrados al confirmar un presupuesto.

**Status:** completado (implementado y verificado localmente en el ticket 07). La revisión del 2026-11-17 encontró correcciones en los tickets [09](09-reemplazo-dato-opcional-confirmado.md), [10](10-borrador-ia-datos-opcionales-corregibles.md), [12](12-vehiculo-guiado-color-tras-sugerencia.md) y [13](13-sugerencia-cliente-en-lenguaje-natural.md).

**Blocked by:** None (can start immediately).

**Referencia:** [Especificación](../spec.md), sección "Datos opcionales de cliente y vehículo".

## Alcance

- Campos opcionales en el vehículo: `color`, dirección del cliente y CUIT del cliente. Migración compatible: los vehículos existentes quedan vacíos.
- **IA:** extraer los tres datos del mensaje.
- **Vehículo nuevo:** si el nombre del cliente coincide con otro vehículo registrado, sugerir tipo, teléfono, dirección y CUIT para aceptar o corregir. Nunca copiarlos en silencio.
- **Vehículo existente con dato opcional vacío:** el resumen muestra "Se agregará: …" y el dato se guarda en la misma transacción que confirma el presupuesto. Descartar o cancelar no guarda nada.
- **Dato opcional existente y distinto:** pedir confirmación explícita antes de reemplazarlo.
- **Datos obligatorios:** se mantiene la regla actual (una contradicción no reemplaza datos).
- **Flujo guiado `/vehiculo`:** pasos de color, dirección y CUIT con botón "Omitir", más la sugerencia por nombre de cliente.

## Criterios de aceptación

- [ ] Un vehículo nuevo con datos opcionales se registra con ellos. Sin esos datos, también se registra.
- [ ] Un vehículo nuevo de un cliente ya registrado recibe la sugerencia de sus datos.
- [ ] "La Ranger blanca AF812QO" completa el color de un vehículo existente solo al confirmar el presupuesto. Descartar no lo guarda.
- [ ] Un color distinto al registrado pide confirmación antes de reemplazarlo.
- [ ] Una contradicción en marca, modelo, tipo, nombre o teléfono sigue sin reemplazar nada.
- [ ] La confirmación repetida no duplica cambios ni presupuestos.
- [ ] Pruebas automáticas nuevas. La suite completa, `manage.py check` y `makemigrations --check` pasan.

## Límites

No crea un Cliente independiente ni edición de vehículos en la web. El PDF va en el ticket 03 y la ficha web y la exportación en el 06.
