# Demo del taller en la notebook servidor (Linux)

Estado (2026-11-14): **instalada y verificada en la notebook**. Es la instalación activa de la demo.
La guía [servidor-notebook.md](servidor-notebook.md) describe una instalación Windows (NSSM, scripts
`.ps1`, tareas programadas) que **no se usó**: la notebook es Linux y se configuró a mano con systemd y
cron.

## Máquina
| Dato | Valor |
|---|---|
| Equipo | `nio-HP-15-Notebook-PC`, Linux Mint 22.3 (base Ubuntu 24.04), usuario `nio` |
| Acceso | SSH `nio@192.168.0.235` (LAN) o Tailscale `nio-hp-15-notebook-pc` |
| Energía | Tapa cerrada sin suspender: `HandleLidSwitch=ignore` y `HandleLidSwitchExternalPower=ignore` en `/etc/systemd/logind.conf` |
| Otros servicios | KietoAgenteIA (Docker, 127.0.0.1:3008, ngrok), n8n (Docker, 127.0.0.1:5678), Uptime Kuma (Docker, 127.0.0.1:3001) |

## Qué corre
| Pieza | Cómo | Notas |
|---|---|---|
| Web | systemd `taller-web.service`: `.venv/bin/python -m waitress --listen=127.0.0.1:8000 taller.wsgi:application` | `User=nio`, `DJANGO_DEBUG=false`, `Restart=always` |
| Bot | systemd `taller-bot.service`: `.venv/bin/python manage.py runbot` | Long polling: no necesita túnel ni puerto abierto |
| Acceso web | `tailscale serve --bg 8000` → `https://nio-hp-15-notebook-pc.tail4d1b4b.ts.net/` | Solo dentro de la tailnet; no es público |
| Backup | cron diario 03:30: `scripts/backup.py` | Log en `/home/nio/backup.log` |

Ambos servicios tienen `WorkingDirectory=/home/nio/TallerAgenteIA` y `WantedBy=multi-user.target`.
Arrancan solos al reiniciar (verificado con `sudo reboot` el 2026-11-14).

## Archivos en la notebook
- Código y datos: `/home/nio/TallerAgenteIA`, copiado del PC con `scp`. `.venv` recreado en Linux
  (el de Windows no sirve). `db.sqlite3` y `media/` de la notebook son los datos vigentes.
- `.env` (permisos 600). Además de las variables de `.env.example`, contiene:
  - `DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,nio-hp-15-notebook-pc.tail4d1b4b.ts.net`
  - `DJANGO_CSRF_TRUSTED_ORIGINS=https://nio-hp-15-notebook-pc.tail4d1b4b.ts.net`
  - `DJANGO_HTTPS=true`
  - `TALLER_BACKUP_DIR=/home/nio/backups` y `TALLER_BACKUP_KEY_FILE=/home/nio/claves/taller.key`
  - Cada variable en su propia línea: dos líneas pegadas en una rompieron el backup y `ALLOWED_HOSTS`.
- Backups: `/home/nio/backups/TallerAgenteIA-backups/taller-AAAAMMDD-HHMMSS.zip.enc` (retención 14).
- Clave de backup: `/home/nio/claves/taller.key` (Fernet, 44 bytes, permisos 600). Fuera del destino de
  backups, como exige el script.

## Comandos habituales (en la notebook)
```bash
systemctl status taller-web taller-bot --no-pager
sudo systemctl restart taller-web taller-bot
journalctl -u taller-web -n 30 --no-pager
journalctl -u taller-bot -n 30 --no-pager | grep -i conflict   # vacío = sin bot duplicado
curl -I http://127.0.0.1:8000/accounts/login/                  # 200 esperado
tailscale serve status
crontab -l
tail -n 20 ~/backup.log && ls -la ~/backups/TallerAgenteIA-backups
```
Restauración de prueba, siempre en carpeta nueva:
`.venv/bin/python scripts/backup.py --restore <archivo>.zip.enc --to ~/restore-prueba`.

## Actualizar el código
1. Copiar los cambios desde el PC con `scp` (desde PowerShell del PC, no desde la sesión SSH). **No copiar
   `db.sqlite3` ni `media/` del PC**: pisarían los datos vigentes de la notebook. Tampoco `.venv`.
2. En la notebook, en `~/TallerAgenteIA`:
   ```bash
   .venv/bin/pip install -r requirements.txt
   .venv/bin/python manage.py migrate
   .venv/bin/python manage.py collectstatic --noinput
   sudo systemctl restart taller-web taller-bot
   ```
   Antes de una migración, hacer un backup manual: `.venv/bin/python scripts/backup.py`.
3. Comprobar `curl -I` del login, la URL de Tailscale y `/start` en el bot.

## Reglas
- No arrancar el bot ni `runserver` en el PC: Telegram da `Conflict` si dos procesos usan el mismo token,
  y los datos del PC ya no se actualizan.
- Usar la web siempre por la URL de Tailscale. El dispositivo que la abre necesita Tailscale conectado con
  la misma cuenta; el PC no tiene que estar encendido.
- Para mostrarla a terceros: invitarlos a la tailnet (compartir solo esta máquina) en vez de hacerla
  pública. Tailscale Funnel la expondría a Internet.
- En terminales SSH, pegar los comandos de a uno: el pegado con corchetes (`[200~`) rompió comandos.

## Incidencias
- `tailscale serve --bg 8000` quitó un Funnel público que había en el puerto 443. La ruta `/webhook` de n8n
  (→ 127.0.0.1:5678) quedó solo para la tailnet. Si un flujo de n8n con disparador webhook o un servicio
  externo deja de recibir llamadas, esta es la causa: hay que publicarlo en otro puerto de Funnel sin
  exponer la web del taller.

## Pendiente
- Backup fuera de la notebook: hoy los backups están en el mismo disco. Conectar un USB o copiarlos al PC.
- Confirmar que la clave `taller.key` está guardada fuera de la notebook (gestor de contraseñas o USB).
  Sin ella los backups no se recuperan.
- Revisar `~/backup.log` para confirmar que el cron de las 03:30 corre.
- Ampliación presupuesto profesional desplegada el 2026-11-16 (migraciones 0009 y 0010 aplicadas; backup previo `taller-20261116-042637.zip.enc`; código anterior en `~/codigo-previo/codigo-20261116.tgz`). Los PDF salen con la firma de reemplazo hasta que se configure la real. Verificada con el bot y la web reales el mismo día; quedaron datos de prueba (presupuesto P-000003, vehículo TEST123, repuestos de prueba en el catálogo).
- Correcciones de la revisión de código (tickets 09 a 16 y 18) desplegadas el 2026-11-17, sin migraciones nuevas. Backup previo `taller-20261117-225944.zip.enc`; código anterior en `~/codigo-previo/codigo-20261117.tgz`. Servicios reiniciados a las 23:04: activos, sin `Conflict` ni errores; login 200 en local y por Tailscale. La suite (234 pruebas) pasó en la notebook con una base temporal. No se probaron con el bot ni la IA reales los flujos corregidos (ver ticket 17).
- Sección «Indicadores» (`/indicadores/`, botón «Ver cómo va el taller» en el inicio) desplegada el 2026-11-19, sin migraciones. Backup previo `taller-20261119-021004.zip.enc`; código anterior en `~/codigo-previo/codigo-20261119-indicadores.tgz`. Se reinició solo `taller-web` (el reinicio pide la contraseña de `sudo`): activo, login 200 en local y por Tailscale, `/indicadores/` sin sesión redirige al login, sin errores ni `Conflict`. La base vigente tiene los 50 presupuestos ficticios `DEMO-001` a `DEMO-050`.
- Logo FT MOTORS (imagen) y firma real en los PDF, desplegados el 2026-11-27 sin migraciones. Backup previo `taller-20261127-183742.zip.enc`; código anterior en `~/codigo-previo/codigo-20261127-logo-firma.tgz` y PDFs anteriores en `~/codigo-previo/pdfs-20261127-antes-logo-firma.tgz`.
  - Firma: `/home/nio/taller-privado/firma.png` (carpeta 700, archivo 600), fuera del repo y de las rutas servidas. `.env` tiene `TALLER_SIGNATURE_PATH=/home/nio/taller-privado/firma.png`. **El backup no la cubre**; la copia aparte está en el PC (`C:\Users\nioqu\taller-privado\firma.png`) y el escaneo original en `imagenes/` del repo del PC (ignorado por git).
  - Logo del PDF: `tallerweb/static/tallerweb/logo-ft-motors-pdf.png` (`identity.PDF_LOGO_STATIC_PATH`). La web sigue con el logo de texto.
  - Por pedido del usuario se regeneraron en el lugar los 53 PDFs existentes (DEMO-001 a DEMO-050 y los P-…) con el logo y la firma nuevos. Esto rompe a propósito, por única vez, la regla de que un PDF emitido no cambia.
- Precio de compra y margen de beneficio en Repuestos (ver `.scratch/margen-repuestos/spec.md`), desplegado el 2026-12-05 con la migración 0011. Backup previo `taller-20261205-014519.zip.enc`; código anterior en `~/codigo-previo/codigo-20261205-margen.tgz`. Se cargaron 11 repuestos ficticios con `python -m scripts.demo_repuestos --apply` ("filtro de aceite" ya existía y no se tocó). Las 52 pruebas de repuestos, margen y exportación pasaron en la notebook. El usuario reinició `taller-web` y `taller-bot` a las 02:16: activos, login 200 en local y por Tailscale, CSS nuevo servido, sin errores ni `Conflict`.
  - Desde PowerShell del PC: el nombre de Tailscale no tiene la clave de host registrada (`Host key verification failed`); se usó `nio@192.168.0.235`. Al pasar un script por la entrada estándar (`$script | ssh ... "bash -s"`), PowerShell agrega `\r` al final; usar `ssh ... "tr -d '\r' | bash -s"`.
- Sección «Presupuestos» en la web (ver `.scratch/presupuestos-web/spec.md`, tickets 01–08: emisión compartida bot/web, vistas Documento/Tablero/Lista, nuevo, corregir, duplicar, volver a pendiente, editar vehículo, patentes anteriores, unificar vehículos, accesos en la ficha, mensaje doble del bot), desplegada el 2026-12-06 con la migración 0012. Antes se comparó con sha256 el código de la notebook contra el del PC: no había cambios hechos solo en la notebook. Backup previo `taller-20261206-190059.zip.enc` (el script eliminó por retención el del 2026-11-25); código anterior en `~/codigo-previo/codigo-20261206-presupuestos-web.tgz`. Se copiaron con `scp` 53 archivos más `tallerweb/test_demo_presupuestos.py`, que faltaba. Después, el código de la aplicación es idéntico al del PC (98 archivos). `pip`, `migrate`, `collectstatic` y `check` sin problemas. El usuario reinició `taller-web` y `taller-bot` a las 19:03: activos, sin errores ni `Conflict`, login 200 en local y por Tailscale, `/presupuestos/` sin sesión redirige al login, CSS y JS nuevos servidos. Con una sesión de prueba se pidieron por GET 14 páginas nuevas y existentes: todas 200, sin cambios en los datos. No se emitieron presupuestos de prueba ni se probaron con el bot real los flujos nuevos (patentes anteriores, mensaje único tras la descripción).
- Ajustes de la sección Presupuestos desplegados el 2026-12-06 sin migraciones: PDF al 100 % en vez de ajustar al ancho, sección al 85 % de zoom, lista «Presupuestos encontrados» con scroll propio, filtro Estado como desplegable (Todos por defecto), editor con Vehículo y Cliente separados, «Editar vehículo» junto a la patente y textos de ayuda quitados. Backup previo `taller-20261206-190059.zip.enc`; código anterior en `~/codigo-previo/codigo-20261206-ajustes-presupuestos.tgz`. Se copiaron 10 archivos con `scp` (tras comprobar con sha256 que no había cambios propios en la notebook); `collectstatic` copió los estáticos nuevos. Las 26 pruebas de presupuestos pasaron en la notebook. El usuario reinició `taller-web` a las 21:50: activo, login 200 en local y por Tailscale, `/presupuestos/` sin sesión redirige al login, CSS y JS nuevos servidos, sin errores ni `Conflict`. `taller-bot` no se reinició porque no cambió.
- Limpieza visual de la web (commit `d983ef6`: sin franjas rayadas ni degradados, sin mayúsculas forzadas, sin sombras ni bordes de color, botones secundarios con contorno, logo real en el encabezado en vez del de texto) desplegada el 2026-12-07 sin migraciones. La notebook no respondía en la LAN (`192.168.0.235`, timeout); se usó Tailscale `nio@100.85.128.77` con `-o HostKeyAlias=192.168.0.235 -o StrictHostKeyChecking=yes`, que verifica la clave ya registrada. Se comprobó con sha256 que los 13 archivos de la notebook eran los del commit anterior (`identity.py` solo difería en saltos de línea CRLF). Código anterior en `~/codigo-previo/codigo-20261207-sin-ia-slop.tgz`. `collectstatic` copió 3 estáticos; `check` sin problemas. El usuario reinició `taller-web` a las 02:39: activo, login 200 en local y por Tailscale, `/presupuestos/` sin sesión redirige al login, CSS nuevo y logo servidos, sin errores ni `Conflict`. `taller-bot` no se reinició porque no cambió.
- `manage.py test` en la notebook escribe PDFs sueltos `P-000001_*.pdf` en `media/presupuestos/` (las pruebas usan el `MEDIA_ROOT` real). Después de correrlas, borrar los archivos nuevos que no estén referenciados por ningún presupuesto. Los de las 23:02 del 2026-11-17 siguen ahí.
