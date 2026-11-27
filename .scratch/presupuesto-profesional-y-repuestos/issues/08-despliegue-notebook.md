# 08: Despliegue en la notebook

**Objetivo / Qué construir:** llevar la ampliación a la instalación activa (notebook Linux), aplicar las migraciones, colocar la firma y verificar con el bot real y los datos reales.

**Status:** cerrado (2026-11-27) por decisión del usuario, tras mostrar el software al cliente, que dio su conformidad. La firma real no se configuró (los PDF usan la firma de reemplazo) y los datos de prueba siguen en la notebook.

**Blocked by:** [07](07-aceptacion-y-regresiones.md).

**Referencia:** [Especificación](../spec.md), criterio 12; [docs/servidor-notebook-linux.md](../../../docs/servidor-notebook-linux.md).

## Condición previa

- Cada actualización de la notebook requiere **autorización explícita del usuario en el momento**.
- No se tocan KietoAgenteIA, n8n, Uptime Kuma ni otras rutas de `tailscale serve`.
- No se copian `db.sqlite3`, `media/`, `.env` ni `.venv` del PC.

## Criterios de aceptación

- [ ] Autorización explícita obtenida antes de actualizar.
- [ ] **Backup manual previo** (hay migraciones) y copia del código anterior.
- [ ] Código copiado con `scp`. Se ejecutan `pip install`, `migrate` y `collectstatic`, y se reinician `taller-web` y `taller-bot`, que quedan activos y sin `Conflict`.
- [ ] Firma colocada fuera del repositorio, con permisos restringidos, y su ruta agregada al `.env` de la notebook. Se confirma que queda cubierta por el backup o que se guarda una copia aparte. Todo se anota en `docs/servidor-notebook-linux.md`.
- [ ] Con el bot real se recorre el ejemplo del Excel (o uno equivalente acordado con el usuario) y el PDF sale con firma.
- [ ] La pestaña Repuestos muestra el catálogo real. Un cambio de precio desde el bot se ve en la web.
- [ ] Los presupuestos y PDF reales anteriores siguen descargables y sin cambios.
- [ ] El registro anota qué se verificó realmente y qué no.

## Comments

### 2026-11-16 — Despliegue parcial

**Verificado realmente:**
- Autorización explícita del usuario ("hazlo ahora"). No se tocaron otros servicios.
- Backup manual `taller-20261116-042637.zip.enc` y copia del código previo en `~/codigo-previo/codigo-20261116.tgz`.
- Código copiado con scp, sin `db.sqlite3`, `media/`, `.env` ni `.venv`. `pip install`, `migrate` (0009 y 0010), `check` y `collectstatic` correctos.
- `taller-web` y `taller-bot` reiniciados por el usuario (04:31) y activos, sin `Conflict` en el log del bot.
- Login 200 en local y por la URL de Tailscale. `/repuestos/` existe (redirige al login).

**No verificado / pendiente:**
- Firma real: no hay archivo ni `TALLER_SIGNATURE_PATH` en el `.env`. Los PDF usan la firma de reemplazo.
- Recorrido del ejemplo con el bot real y PDF con firma.
- Pestaña Repuestos con sesión iniciada y catálogo real. Cambio de precio desde el bot visto en la web.
- Descarga web autenticada de los PDF reales anteriores (no se inició sesión).

**Verificado con el usuario en la notebook (bot y web reales):**
- Pestaña Repuestos con el catálogo real, orden alfabético, precio y fecha.
- `/repuesto` responde con el código nuevo. Cambio de precio guiado de "Filtro de aceite de prueba" a ARS 12.000,00: el bot pidió elegir entre coincidencias parecidas y se eligió la existente. La web mostró 12000,00 con fecha 16/11/2026 y sin repuestos duplicados.
- Recorrido equivalente al del Excel con Ford Ranger blanca TEST123: el borrador pidió los datos faltantes, no calculó con datos incompletos, y tras completarlo mostró observación y total ARS 974.000,00. Se confirmó el presupuesto P-000003; en la base figura con total 974000.00 y PDF en disco. El usuario revisó el PDF y lo dio por correcto.
- El log del bot desde el reinicio no muestra errores ni `Conflict`.
- Efecto en datos reales: el presupuesto de prueba P-000003, el vehículo TEST123 y los repuestos "filtro de aceite" y "rectificado de volante" en el catálogo; "Filtro de aceite de prueba" quedó en 12.000 (antes 10.000).

**No verificado:** firma real (queda pendiente por decisión del usuario; los PDF usan la firma de reemplazo) y descarga web autenticada de los PDF anteriores.

### 2026-11-17 — Despliegue de las correcciones (tickets 09 a 16 y 18)

**Verificado realmente:**
- Autorización explícita del usuario ("despliega a la notebook"). No se tocaron otros servicios.
- Backup manual `taller-20261117-225944.zip.enc` y copia del código previo en `~/codigo-previo/codigo-20261117.tgz`.
- Se copiaron con scp solo los 9 archivos que diferían; los 53 archivos de código coinciden por SHA-256 con el PC. No se copiaron `db.sqlite3`, `media/`, `.env` ni `.venv`.
- `check`, `makemigrations --check` y `collectstatic` correctos; sin migraciones nuevas. La suite (234 pruebas) pasó en la notebook con base temporal.
- `taller-web` y `taller-bot` reiniciados por el usuario a las 23:04: activos, sin `Conflict` ni errores en el log; login 200 en local y por Tailscale.

**No verificado:** los flujos corregidos con el bot y la IA reales (reemplazo de color, sugerencia de datos del cliente, aviso de IA caída con `/repuesto`, cambio de precio de un repuesto no catalogado), duplicados en los datos reales y la firma real. Ver ticket [17](17-verificaciones-pendientes.md).

**Verificado después (solo lectura en la notebook):** los 2 presupuestos reales conservan su archivo PDF y ambos comienzan con la cabecera `%PDF-`. Hay 2 vehículos y 2 repuestos en el catálogo (el más reciente es de prueba, del 2026-11-13). No se modificó ningún dato.
