# Research: Datos actualizados y comparables

**Feature**: `019-fresh-comparable-data` · **Fecha**: 2026-12-11

Cada decisión se tomó leyendo el código actual y, cuando hacía falta, con datos de la instantánea
local `data/snapshots/20261202-2235/` (sin tocar la base de Azure).

## R1. Causa de las profundidades negativas sin marca (FR-020, FR-021)

**Medido** sobre la instantánea del 2026-12-02 (35.294 eventos reales): 36 eventos con
`depth_km < 0`; 31 con la marca `negative_depth` y **5 sin ella**. Los 5 son del feed
(`ci41362271`, `uu80164581`, `hv75070747`, `uw714139391`, `nc75466932`), de magnitud < 2,5, y su
`first_ingested_at` va del 2026-11-15 00:47 UTC al 2026-11-16 07:53 UTC.

La regla `negative_depth` entró en el consumidor en el commit `25ca613` (spec 004), el
**2026-11-16 a las 08:18 UTC**. Los cinco eventos se escribieron **antes** con el consumidor de la
spec 003, que no calculaba marcas, y no han recibido después ninguna versión con `updated` posterior
(principio II: el estado actual solo cambia con una versión nueva). Por eso nunca se recalcularon.
La regla es correcta; lo que falta es **reaplicar las reglas actuales a filas antiguas**. El
reproceso de la spec 004 solo cubre la cuarentena.

- **Decisión**: un comando nuevo del consumidor, `quality-reflag`, que recalcula las marcas de cada
  fila de `core.event_current` aplicando el validador actual al `payload` de su versión vigente
  (`core.event_version` con el mismo `updated_at`). Solo **añade** las marcas que faltan: nunca
  quita marcas, nunca cambia valores, `updated_at` ni recuentos. Por omisión es una simulación que
  informa por marca; `--apply` escribe en una sola transacción y registra cuántas filas cambió por
  marca (principio III). Es idempotente.
- **Razón**: corrige la causa de forma general (sirve para cualquier regla que se añada después),
  reutiliza el validador sin bifurcarlo y deja evidencia antes y después.
- **Alternativas**: un `UPDATE ... WHERE depth_km < 0` en SQL (más corto, pero duplica la regla fuera
  del consumidor y no cubre otras marcas que puedan faltar por la misma causa); reinyectar los mensajes
  por Kafka (no cambia nada: el `updated` es igual y la versión no es posterior).
- **Dónde se ejecuta**: en la base en uso (Azure) lo lanza la autora; en local lo prueba la sesión.

## R2. Carga del catálogo de 2024 (FR-001 – FR-004)

El cargador (`producer/app/catalog_load.py`) ya hace todo lo que pide el principio V: subdivide los
intervalos que superan el máximo de USGS, deduplica entre intervalos, guarda cada respuesta con su
huella en `data/usgs/catalog/` y registra cada consulta en `core.extraction`. Por omisión carga
`M ≥ 4` y `earthquake`.

- **Decisión**: ninguna línea de código nueva para 2024. La orden es
  `docker compose run --rm catalog-loader --start 2024-01-01 --end 2025-01-01` (con el override
  remoto en modo Azure). La cobertura diaria se comprueba con una consulta nueva
  `catalog-coverage-by-day` de `db/queries/quality.sql` sobre `core.extraction` (días sin una
  consulta correcta del catálogo que los cubra).
- **FR-003**: las consultas de `dashboard.sql` que usan 2025 como referencia lo acotan con
  `timestamptz '2025-01-01'` (líneas 122 y 689), así que 2024 no las altera. Se prueba cargando un
  mes sintético de 2024 en la base de pruebas y comparando los resultados antes y después.
- **Volumen esperado**: del orden de 15.000 a 20.000 eventos (el supuesto de la spec); se mide.

## R3. Recuperación diaria de M ≥ 4 (FR-019)

Los huecos de `producer/app/gaps.py` se definen respecto al **feed** (todas las magnitudes) y
`--purpose gap_recovery` descarga por omisión todas las magnitudes y tipos. Rellenar solo M ≥ 4 con
`gap_recovery` daría huecos del feed por «recuperados» sin estarlo para M < 4.

- **Decisión**: la tarea mantiene **continuo el catálogo de M ≥ 4** con una carga normal
  (`historical_load`, M ≥ 4, terremotos) de una ventana deslizante. Se añade al cargador la opción
  `--since-last`: el inicio es el final de la última consulta correcta del catálogo con esos mismos
  filtros **menos 3 días** de solape (captura revisiones de USGS) y el final es hoy a las 00:00 UTC
  (el día anterior completo; USGS ya lo ha publicado casi entero). Es idempotente: lo que no cambia
  reutiliza el fichero con la misma huella y no altera el estado actual.
- **Razón**: deja la comparación con el año anterior (M ≥ 4) sin huecos aunque el equipo pase días
  apagado, y no mezcla el significado de los huecos del feed.
- **Alternativas**: `gap_recovery` por cada hueco del feed (mezcla significados y tiene que pedir
  todas las magnitudes); recargar el año entero cada día (lento e innecesario).
- La decisión del 2026-11-15 «la recuperación nunca es automática» (spec 003) queda sustituida para el
  catálogo de M ≥ 4 por la enmienda 2.4.0; los huecos del feed siguen avisándose igual.

## R4. Esperar al consumidor antes de la instantánea

El cargador publica en Kafka y el consumidor escribe en la base de forma asíncrona. Generar la
instantánea sin esperar puede dejar fuera parte de lo descargado.

- **Decisión**: tras la carga, la tarea espera a que el **lag** del grupo del consumidor en el topic
  del catálogo sea 0 (`kafka-consumer-groups --describe` dentro del contenedor de Kafka), comprobándolo
  cada 10 s con un límite de 15 minutos. Si se agota, no genera ni publica y lo registra.
- **Alternativas**: dormir un tiempo fijo (frágil); comparar recuentos en la base (no sabe qué falta
  por llegar).

## R5. Instantánea versión 2 (FR-005 – FR-009)

- **Decisión**: `SCHEMA_VERSION = 2` en `dashboard/schema.py`; `core.event_current` gana `latitude`,
  `longitude` (`double precision`, no nulas) y `place` (`text`, nulo permitido), en ese orden al final
  de la tabla. `verify` añade: latitud en [−90, 90], longitud en [−180, 180], sin nulos. El tope de
  10 MB comprimidos se comprueba al generar y al verificar. El destino por omisión pasa a
  `releases/download/snapshot-v2/` (sigue valiendo `DASHBOARD_SNAPSHOT_BASE_URL`).
- **Tamaño estimado**: 0,84 MB comprimida hoy (35.294 eventos); con unos 17.000 eventos de 2024 y unos
  60 bytes más por fila en bruto, entre 1,5 y 2,5 MB. Se mide.
- **Compatibilidad** (Clarifications Q1): `snapshot-latest` y la etiqueta `dashboard-colab-2` no se
  tocan; leen la versión 1 con su propio código. El panel de Streamlit Cloud se despliega desde `main`:
  **`snapshot-v2` MUST estar publicado antes de mergear esta rama**, o el panel fallaría con el mensaje
  de versión.
- Las consultas no leen las columnas nuevas todavía (las usarán las specs B y C), así que la paridad de
  las 22 consultas no cambia; la prueba de paridad se amplía para comparar las tres columnas nuevas
  evento a evento con la base.

## R6. Publicación automática y credencial (FR-013, FR-013a, FR-015)

`gh` no está instalado en el equipo de la autora (spec 018).

- **Decisión**: GitHub CLI. La autora lo instala (`winget install --id GitHub.cli`) y hace `gh auth
  login` una vez; en Windows `gh` guarda el token en el **Administrador de credenciales** del sistema,
  nunca en un fichero del repositorio. La tarea usa `gh release upload snapshot-v2 ... --clobber`,
  `gh release view snapshot-v2 --json assets` y `gh release delete-asset`. Si `gh auth status` falla,
  la tarea termina sin publicar con un error claro.
- **Orden de subida**: copia con fecha → archivo actual → manifiesto **al final**. El manifiesto lleva
  la huella del archivo; si la subida se corta antes del manifiesto, quien descarga detecta que la
  huella no coincide y no usa una instantánea a medias (comprobación 1 del contrato de la 018). La
  siguiente ejecución vuelve a publicar.
- **Retención** (Clarifications Q2): copias con fecha `dashboard-snapshot-AAAAMMDD.tar.gz` de los
  últimos 14 días; las citadas por evidencias están en `deploy/daily/keep-snapshots.txt` (versionado)
  y no se borran. Cada borrado queda en el registro.
- **Alternativas**: API REST con un token en `.env` (secreto en disco, en contra de la 2.4.0); módulo
  `keyring` de Python (dependencia nueva para lo que `gh` ya resuelve).

## R7. Tarea programada en Windows (FR-011, FR-012, FR-017, FR-018)

- **Decisión**: la lógica vive en un script de Bash, `deploy/daily/refresh.sh`, ejecutable en Git Bash
  (y en Linux con cron, sin coste extra). Un script de PowerShell, `deploy/daily/install-task.ps1`,
  registra o elimina la tarea con `Register-ScheduledTask`: diaria a las 06:30 hora local, «ejecutar en
  cuanto sea posible si se omitió» (`StartWhenAvailable`), «no iniciar una nueva instancia» si ya hay
  una (`MultipleInstances IgnoreNew`), límite de 1 hora, solo con la sesión de la autora iniciada (no
  guarda contraseña de Windows). La acción llama a `C:\Program Files\Git\bin\bash.exe` con el script.
- **Exclusión mutua**: además del ajuste de la tarea, el script toma un cerrojo (`mkdir` atómico de
  `data/logs/daily-refresh/.lock`) para que una ejecución a mano y otra programada no se solapen.
- **Comprobación previa**: `docker info` (Docker Desktop arrancado) y el estado de salud de `postgres`
  o `db-tunnel`, `kafka`, `consumer` y `producer` con `docker compose ps --format json`. Si algo no está
  `healthy`, termina con un mensaje que dice qué falta y la orden para arrancarlo.
- **Modo de base**: se detecta sin configuración: si el servicio `db-tunnel` está en marcha, la tarea
  usa `-f compose.yaml -f compose.remote-db.yaml`; si no, `compose.yaml`. Así no hay que editar nada
  para cambiar de modo (principio I). El registro dice «local» o «remoto», nunca la dirección.
- **Generación**: `docker compose --profile notebook run --rm` del servicio `jupyter` con
  `python -m dashboard snapshot generate` y un volumen añadido en la orden a `data/snapshots/` (no cambia
  ningún fichero de Compose). El contenedor de un solo uso no deja servicios publicados.
- **Registro**: `data/logs/daily-refresh/AAAAMMDD-HHMMSS.log` (ignorado por Git), con un resumen final
  de una línea por paso; retención de 30 días, que el propio script aplica a sus registros. Las salidas
  de las órdenes pasan por un filtro que elimina valores de las variables de `.env` antes de escribirse.
- **Alternativas**: un contenedor con cron (tendría que llevar el token de GitHub y el socket de Docker:
  más superficie); toda la lógica en PowerShell (no funcionaría en el equipo Linux).

## R8. Pruebas (FR-023)

- Unidad (pytest, contenedor `tests`): `--since-last` (cálculo de la ventana), `quality-reflag` (añade
  y no quita, no toca valores, idempotente), esquema v2 y `verify` (rangos, columnas, versión, tope).
- Base (`tests/db`): reflag sobre filas sin marca; 2024 no altera las consultas con referencia 2025.
- Tarea: `tests/daily/run_refresh_checks.sh` ejecuta `refresh.sh` con `DAILY_REFRESH_DRY_PUBLISH=1`
  (no llama a `gh`, escribe lo que subiría) contra el stack local: con el stack arrancado, con el stack
  parado y con una instantánea corrupta; y busca secretos en el registro con los valores de `.env`
  sin imprimirlos.
