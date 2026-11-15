# 03: Despliegue y verificación en la notebook

**Objetivo / Qué construir:** llevar la exportación a la instalación activa (notebook Linux) y verificarla con los datos reales.

**Status:** completado (2026-11-15). Verificado por el usuario en la notebook, con sesión en la URL de Tailscale y datos reales.

**Blocked by:** [01](01-descargar-exportacion.md) y [02](02-verificacion-excel-y-regresiones.md).

**Referencia:** [Especificación](../spec.md), criterio de aceptación 5; [docs/servidor-notebook-linux.md](../../../docs/servidor-notebook-linux.md).

## Condición previa

Cada actualización de la notebook requiere **autorización explícita del usuario en el momento**. No se aplica nada sin ella. No se tocan KietoAgenteIA, n8n, Uptime Kuma ni otras rutas de `tailscale serve`. No se copian `db.sqlite3`, `media/`, `.env` ni `.venv` del PC.

## Criterios de aceptación

- [x] Se obtiene autorización explícita antes de actualizar.
- [x] Backup previo y copia del código anterior, como en el despliegue de identidad FT MOTORS.
- [x] Código copiado con `scp`; sin migraciones; `collectstatic` y reinicio de `taller-web` (y `taller-bot` solo si corresponde), con ambos servicios activos y sin `Conflict` del bot.
- [x] Con sesión iniciada en la URL de Tailscale, el botón descarga el ZIP con los datos reales y se abre bien en Excel en español.
- [x] El ZIP contiene solo versiones vigentes y no incluye borradores.
- [x] El registro anota qué se verificó realmente y qué no.

## Notas

La exportación contiene nombre y teléfono de clientes: no dejar el ZIP descargado en carpetas compartidas ni versionarlo.

## Registro de despliegue (2026-11-15)

- **Autorizaci�n:** expl�cita del usuario en la sesi�n ("S�, autorizo"); acept� desplegar con el ticket 02 abierto.
- **Acceso:** SSH por la LAN (`nio@192.168.0.235`). El nombre de Tailscale fall� con `Host key verification failed`; no se salt�.
- **Backup previo:** `taller-20261115-202805.zip.enc` (`scripts/backup.py`). C�digo anterior en `~/previo-exportacion-csv/` (`urls.py`, `views.py`, `site.css`, `theme.js`, `dashboard.html`).
- **Copiado con `scp`:** `taller/urls.py`, `tallerweb/export.py`, `views.py`, `test_exportacion.py`, `site.css`, `theme.js`, `templates/dashboard.html`. No se copiaron `db.sqlite3`, `media/`, `.env` ni `.venv`.
- **En la notebook:** `manage.py check` sin incidencias; `makemigrations --check` sin cambios (no hay migraciones); `collectstatic` copi� 2 archivos.
- **Reinicio:** `sudo` pide contrase�a al agente, as� que el usuario ejecut� `sudo systemctl restart taller-web`. `taller-web` arranc� a las 20:29:26, despu�s de la copia. No se reinici� `taller-bot` (no cambi�).
- **Comprobado desde el agente (local en la notebook):** `taller-web` y `taller-bot` activos; 0 l�neas `Conflict` en las �ltimas 50 del bot; login 200; `/exportar-datos/` sin sesi�n responde 302 a `/accounts/login/?next=/exportar-datos/`.

### No verificado
- **Descarga con sesi�n y datos reales** por la URL de Tailscale: el agente no tiene credenciales ni acceso a esa URL.
- **Apertura en Excel en espa�ol** y que el ZIP real no incluya borradores (solo cubierto por pruebas automatizadas con datos ficticios).
- La suite de pruebas no se ejecut� en la notebook; se ejecut� en el PC (111 OK, ver ticket 02).
- Navegadores con `theme.js` viejo en cach� necesitan recargar para que Espacio active el bot�n.

### Pendiente para cerrar
Con sesi�n en la URL de Tailscale: pulsar "Exportar datos (CSV)", comprobar que baja `ft-motors-datos-AAAA-MM-DD.zip` con seis CSV, abrirlos en Excel en espa�ol (columnas, acentos, importes, `'=` como texto) y verificar que no hay borradores. Borrar el ZIP descargado despu�s (contiene nombre y tel�fono de clientes).

### Verificación manual del usuario (2026-11-15)
El usuario informó que descargó el ZIP desde la URL de Tailscale con sesión iniciada y lo comprobó con los datos reales; indicó que todo funciona correctamente. Es una confirmación declarada por el usuario: este registro no incluye capturas ni el detalle de cada columna revisada. Esto cubre los pendientes de la sección anterior.
