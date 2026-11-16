# Demo local del taller

Aplicación local de demo: Django 5.2, SQLite persistente, bot de Telegram con `python-telegram-bot` en *long polling* y presupuestos PDF. La web y el bot se ejecutan en procesos separados en la computadora del taller; Telegram requiere conexión a Internet. La base de datos `db.sqlite3` conserva la información entre reinicios y los PDF confirmados se guardan en `media/presupuestos/`.

> **Instalación activa:** desde el 2026-11-14 la demo corre en la notebook servidor Linux, no en este PC.
> Ver [docs/servidor-notebook-linux.md](docs/servidor-notebook-linux.md). Las instrucciones de abajo sirven
> para desarrollo local en Windows.

## Requisitos

- Windows 10/11 y Python 3.12 o compatible.
- Internet para instalar dependencias y para conectar el bot a Telegram.

## Preparación inicial

En PowerShell, desde esta carpeta:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env` localmente. `DJANGO_SECRET_KEY` debe ser un valor aleatorio privado; para generarlo:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
```

Copia ese resultado a `DJANGO_SECRET_KEY`. Nunca publiques `.env` ni compartas el token del bot o la clave. El archivo está excluido por `.gitignore`.

## Crear el acceso del administrador

Ejecuta una sola vez para crear la base de datos y el administrador:

```powershell
$env:DJANGO_SECRET_KEY = (Select-String '^DJANGO_SECRET_KEY=' .env).Line.Split('=', 2)[1]
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
```

El usuario y contraseña se guardan en SQLite como credenciales con contraseña hasheada. La base de datos permanece en esta carpeta y no se debe borrar para conservar el acceso. Para crear otro administrador en el futuro, repite `createsuperuser`.

## Iniciar y detener la web

En una ventana de PowerShell:

```powershell
$env:DJANGO_SECRET_KEY = (Select-String '^DJANGO_SECRET_KEY=' .env).Line.Split('=', 2)[1]
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Abre <http://127.0.0.1:8000/>. Se redirige al inicio de sesión; las páginas del panel requieren una sesión válida. Usa el botón **Cerrar sesión** para salir. Detén el servidor con `Ctrl+C`.

## Configurar e iniciar Telegram

1. En Telegram, abre el chat oficial `@BotFather`, crea un bot con `/newbot` y copia el token que entrega.
2. Obtén el identificador numérico de la cuenta autorizada (por ejemplo, consultándolo con `@userinfobot`). No uses el nombre de usuario: se compara el identificador numérico de Telegram.
3. Completa `TELEGRAM_BOT_TOKEN` y `TELEGRAM_ALLOWED_USER_ID` en `.env`; conserva ambos valores privados.
4. En otra ventana de PowerShell, desde esta carpeta, inicia el bot:

```powershell
$env:DJANGO_SECRET_KEY = (Select-String '^DJANGO_SECRET_KEY=' .env).Line.Split('=', 2)[1]
.\.venv\Scripts\python.exe manage.py runbot
```

5. Desde la cuenta autorizada, abre el bot y envía `/start`; debe responder que está conectado. Envía `/start` o un mensaje de texto desde otra cuenta; debe responder que no está autorizada. Detén el proceso con `Ctrl+C`.

La interpretación IA de mensajes directos se configura con `OPENAI_API_KEY`, `OPENAI_MODEL` y `OPENAI_ENABLED` en `.env`. Permanece deshabilitada por defecto. Cada solicitud transmite las instrucciones y el schema de extracción, más únicamente el texto del mensaje entrante; no transmite el borrador, sus datos personales, importes ni historial. El propio mensaje puede contener datos personales si quien opera los escribe. El borrador estructurado se guarda localmente en SQLite y caduca a los 30 días desde su última modificación; al iniciar o reanudar la interacción se ofrecen las opciones de continuarlo o descartarlo. Descartar lo elimina inmediatamente. No se crea vehículo, presupuesto ni cambio de catálogo hasta la confirmación explícita por el flujo guiado `/presupuesto`. Los comandos y botones existentes siguen disponibles.

Antes de habilitar solicitudes reales deben definirse y verificarse la retención del proveedor y límites operativos de uso/costo. Este proyecto no configura ni garantiza la retención de OpenAI ni aplica límites de gasto; por tanto, mantén `OPENAI_ENABLED=False` hasta acordar esos controles y revisar qué datos se incluyen en los mensajes de operación.

Con `/vehiculo`, el mecánico autorizado puede registrar vehículos o consultar uno existente por patente. Para un vehículo nuevo, el bot solicita marca, modelo, tipo de cliente, nombre y teléfono; los campos vacíos se pueden corregir enviando el dato de nuevo. Los vehículos y clientes asociados se conservan en SQLite y aparecen en el listado protegido de la web. Las patentes se comparan sin distinguir mayúsculas, espacios ni guiones.

Con `/presupuesto`, el mecánico inicia un presupuesto para un vehículo existente, describe el trabajo e ingresa uno o más repuestos con cantidad y precio unitario en ARS. Envía `/listo` al terminar la lista de repuestos, carga la mano de obra y revisa el resumen. Si un repuesto ya figura en el catálogo de precios, el bot muestra el precio guardado como sugerencia (no como cotización actual) y permite usarlo o ingresar otro; el precio elegido queda disponible para presupuestos futuros. Los botones permiten corregir descripción, repuestos o mano de obra antes de confirmar. Para importes con centavos se acepta coma o punto decimal, sin separador de miles. `/cancelar` abandona la operación. Al confirmar, se genera y conserva un PDF con identidad ficticia de demo y se intenta entregarlo al mecánico por Telegram. Si falla, el presupuesto no se pierde: reintenta con `/reenviar P-000001`. El mismo PDF se descarga desde el historial web protegido. La confirmación repetida no crea otro presupuesto.

Con `/corregir`, selecciona un presupuesto pendiente y revisa o edita descripción, repuestos y mano de obra antes de confirmar. La confirmación genera otra versión con número y PDF propios; no modifica el documento anterior. El historial web muestra cada versión como vigente o histórica y permite descargar su PDF. Solo puede corregirse la versión vigente mientras esté pendiente.

Los PDF son presupuestos (no facturas) y quedan guardados bajo `media/`; conserva esta carpeta junto con `db.sqlite3` al respaldar la demo. Los PDF nuevos llevan la identidad real de FT MOTORS ([ampliación Identidad FT MOTORS](.scratch/identidad-ft-motors/spec.md)); los PDF ya emitidos no se modifican.

Si el proyecto ya tenía una base local previa, aplica la migración al actualizar con `.\.venv\Scripts\python.exe manage.py migrate`. No compartas el token con el proyecto ni con terceros. Si se expone, revócalo desde BotFather y configura el nuevo valor.

## Comprobaciones locales

```powershell
$env:DJANGO_SECRET_KEY = 'clave-temporal-solo-para-pruebas'
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
```

Las pruebas locales validan acceso web, autorización de Telegram, registro de vehículos, cálculos y correcciones de presupuestos, confirmación idempotente e historial web. No sustituyen la prueba en Telegram real.

## Ampliaciones documentadas

Implementadas (distintas del trabajo base de `.scratch/demo-taller/`):

- [Asistente IA de Telegram para preparar presupuestos](.scratch/asistente-ia-presupuestos/spec.md): mensajes directos en texto, API de OpenAI, preguntas por datos faltantes, borrador recuperable y confirmación explícita. Se corrigió en [correcciones de revisión final](.scratch/correcciones-revision-final/spec.md).
- [Rediseño profesional de la web](.scratch/rediseno-web/spec.md): presentación adaptable de acceso, inicio/listado, historial y resumen mensual, con identidad ficticia "Taller Norte" y paleta azul/naranja.

- [Identidad FT MOTORS y modo oscuro](.scratch/identidad-ft-motors/spec.md): identidad real de FT MOTORS en la web y en los PDF nuevos, estética negro/grafito, cromo y rojo, y botón para alternar entre modo híbrido y modo oscuro. **Reemplaza** la dirección visual del rediseño web anterior. Verificada en el PC y desplegada en la notebook el 2026-11-15, con verificación parcial (ver su ticket 04).

- [Exportación de datos a CSV](.scratch/exportacion-csv/spec.md): el botón "Exportar datos (CSV)" de la pantalla de inicio descarga un ZIP con seis CSV (vehículos, presupuestos vigentes, repuestos presupuestados, trabajos terminados, repuestos utilizados y catálogo de precios), con formato para Excel en español (`;`, coma decimal, UTF-8 con BOM). Incluye color, dirección y CUIT del cliente, además de las observaciones de mano de obra y repuestos; siempre exporta todo, sin tener en cuenta los filtros. **El archivo contiene datos personales y detalles de trabajos**: trátalo como información sensible, no lo compartas ni lo guardes en carpetas públicas. La exportación base fue implementada y desplegada en la notebook el 2026-11-15; la ampliación de columnas está implementada localmente y pendiente de despliegue. Distinta de la demo base, que excluyó la exportación de datos.

- [Presupuesto profesional, observaciones y gestión de repuestos](.scratch/presupuesto-profesional-y-repuestos/spec.md): implementado localmente. Incluye PDF nuevo con formato profesional FT MOTORS, observaciones por renglón, datos opcionales de cliente y vehículo, gestión web del catálogo y operaciones desde Telegram (lenguaje natural o `/repuesto`). La firma escaneada se configura fuera del repositorio con `TALLER_SIGNATURE_PATH`; si no está configurada, los PDF nuevos llevan una línea para firmar. La exportación agrega al final color, dirección y CUIT del cliente, observaciones de mano de obra y de repuestos. La aceptación visual y el despliegue en la notebook se registran en los tickets de esta ampliación.

La demo activa se ejecuta en la notebook servidor descrita arriba. El despliegue en VPS para clientes queda para una etapa futura separada.
