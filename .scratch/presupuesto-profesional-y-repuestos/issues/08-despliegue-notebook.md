# 08: Despliegue en la notebook

**Objetivo / Qué construir:** llevar la ampliación a la instalación activa (notebook Linux), aplicar las migraciones, colocar la firma y verificar con el bot real y los datos reales.

**Status:** en progreso; código desplegado y servicios reiniciados. Faltan la firma real y la verificación con el bot real.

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

**Verificado después (solo lectura en la notebook):** los 2 presupuestos reales conservan su archivo PDF y ambos comienzan con la cabecera `%PDF-`. Hay 2 vehículos y 2 repuestos en el catálogo (el más reciente es de prueba, del 2026-11-13). No se modificó ningún dato.
