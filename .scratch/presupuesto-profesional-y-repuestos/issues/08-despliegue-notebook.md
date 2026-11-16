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
