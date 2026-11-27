# 17: Verificaciones pendientes (no son errores confirmados)

**Tipo:** verificación. **Prioridad:** media. Nada de esto se asume como error: no se pudo probar en la revisión del 2026-11-17.

**Status:** cerrado (2026-11-27) por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad. Los puntos no se verificaron formalmente; ver comentario de cierre.

**Blocked by:** None. Los puntos que tocan la notebook requieren **autorización explícita del usuario en el momento** y son de solo lectura. Los puntos con el bot real no se hacen en este PC (el token se comparte con la notebook y daría `Conflict`).

**Referencia:** [Especificación](../spec.md), criterios de aceptación 1, 4, 8, 11 y 12; ticket [08](08-despliegue-notebook.md).

## Qué falta verificar

1. **Clasificación real de la intención con la IA.** No se probó cómo clasifica OpenAI un mensaje como "el kit de embrague ahora sale 1.450.000" con y sin borrador abierto, ni que "poco claro" pregunte. Las pruebas actuales simulan la IA. *Cómo:* con el bot real en la notebook y autorización del usuario, o con una prueba manual acordada. Registrar el resultado sin modificar datos reales (usar repuestos de prueba).
2. **PDF impreso y con textos largos.** Verificar a ojo, impreso o en vista previa A4, el PDF con observaciones largas y nombres largos, con y sin firma. La revisión solo verificó por lectura que los textos largos se ajustan.
3. **Criterio 11: teclado y anchos.** El ticket 07 declara la matriz de teclado completa. No se reprodujo en la revisión. Verificar la pestaña Repuestos y sus formularios a 320, 390, 768 px y escritorio, en modo claro y oscuro, sin desplazamiento horizontal y con foco visible.
4. **Firma real (ticket 08, aplazada por el usuario).** Cuando el usuario aporte el archivo: colocarlo fuera del repositorio y de las rutas servidas, con permisos restringidos, configurar la variable de entorno, confirmar que el backup lo cubre o guardar una copia aparte, y registrar la ruta y el backup en la documentación de la notebook. Verificar que un PDF nuevo sale con firma y que ningún PDF anterior cambia.
5. **Datos reales de la notebook (solo lectura).** Antes de desplegar las correcciones de [11](11-reglas-repuestos-unificadas-web-bot.md): comprobar si hay repuestos con nombres equivalentes por tildes, mayúsculas o espacios, y si algún vehículo real tiene datos opcionales que choquen con los flujos de [09](09-reemplazo-dato-opcional-confirmado.md) y [10](10-borrador-ia-datos-opcionales-corregibles.md). No modificar nada.
6. **Descarga web autenticada de los PDF reales anteriores.** El ticket 08 registra que solo se verificó que los archivos existen y comienzan con `%PDF-`.
7. **Limpieza de datos de prueba** (presupuesto P-000003, vehículo TEST123 y repuestos de prueba) en la notebook, solo con autorización del usuario y después de un backup.

## Criterios de aceptación

- [ ] Cada punto queda anotado como **verificado** o **no verificado**, con fecha y cómo se verificó, sin mezclar ambos.
- [ ] Ninguna verificación modifica datos reales sin autorización explícita.
- [ ] Si un punto revela un error, se abre un ticket de error con pasos para reproducirlo.

## Dependencias

Ninguna. Los puntos 4, 5, 6 y 7 requieren la notebook y la autorización del usuario.

## Comments

### 2026-11-27 — Cierre por decisión del usuario

El usuario mostró el software al cliente, que dio su conformidad, y pidió dar todo por terminado. Ninguno de los siete puntos se verificó formalmente: quedan **no verificados**, no como errores. Siguen vigentes en la notebook la firma de reemplazo (no hay firma real ni `TALLER_SIGNATURE_PATH`) y los datos de prueba (P-000003, TEST123 y repuestos de prueba). Si alguno se retoma, se abre un ticket nuevo.
