# 09: Despliegue en la notebook

**Objetivo / Qué construir:** llevar la sección Presupuestos y los cambios del bot a la notebook servidor.

**Status:** hecho (2026-12-06), autorizado por el usuario. Detalle en `docs/servidor-notebook-linux.md`. Sin presupuesto de prueba emitido: la verificación fue solo de lectura.

**Blocked by:** tickets 01 a 08.

**Referencia:** `docs/servidor-notebook-linux.md`.

## Pasos

1. Backup de `db.sqlite3` y `media/` en la notebook (hay migración: patentes anteriores).
2. Copiar con `scp` solo los archivos de código cambiados (nunca `db.sqlite3`, `media/` ni `.venv`).
3. `pip install` si cambiaron dependencias, `migrate`, `collectstatic`.
4. Reiniciar `taller-web` y `taller-bot`.
5. Verificar: login, sección Presupuestos en las tres vistas, emitir un presupuesto de prueba (y decidir con el usuario si se deja o cómo se marca), `/start` en el bot.
6. Registrar el despliegue en `docs/servidor-notebook-linux.md`.

## Criterios de aceptación

- [ ] Servicios activos y sin errores en el log tras el reinicio.
- [ ] Datos previos intactos (cantidad de vehículos, presupuestos y repuestos igual que antes).
- [ ] Bot responde y crea presupuestos como antes.
