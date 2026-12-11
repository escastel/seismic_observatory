# Contrato: la tarea diaria (`deploy/daily/refresh.sh`)

## Invocación

```text
bash deploy/daily/refresh.sh            # desde la raíz del repositorio (lo hace la tarea de Windows)
DAILY_REFRESH_DRY_PUBLISH=1 bash deploy/daily/refresh.sh   # todo menos llamar a gh (pruebas)
```

Instalación en Windows (PowerShell, sin administrador, desde la raíz):

```text
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1             # registra «ObservatorioSismico-ActualizacionDiaria»
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -At 07:00   # otra hora
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -Uninstall
```

Ajustes de la tarea: diaria a las 06:30 por omisión; `StartWhenAvailable`; `MultipleInstances IgnoreNew`; límite de ejecución de 1 h; se ejecuta solo con la sesión de la usuaria iniciada; acción `bash.exe` de Git con `deploy/daily/refresh.sh` y el directorio de trabajo en la raíz del repositorio. El instalador no guarda ninguna contraseña.

## Pasos

| Paso | Qué hace | Si falla |
|------|----------|----------|
| `preflight` | Cerrojo `data/logs/daily-refresh/.lock`; `docker info`; servicios sanos (`postgres` o `db-tunnel`, `kafka`, `consumer`, `producer`); modo de base; `gh auth status` (salvo en simulación) | Sale con 10 (otra ejecución), 11 (Docker o stack) o 12 (`gh`), sin hacer nada más |
| `catalog` | `catalog-loader --since-last` (M ≥ 4, terremotos) | Se registra (código interno 20) y se sigue |
| `wait_consumer` | Lag 0 del grupo del consumidor en `earthquakes.catalog`; cada 10 s, máximo 15 min | Sale con 30, sin publicar |
| `generate` | `docker compose --profile notebook run --rm` de `jupyter` con `python -m dashboard snapshot generate` hacia `data/snapshots/<AAAAMMDD-HHMM>/` | Sale con 40, sin publicar |
| `verify` | `python -m dashboard snapshot verify` del archivo y su manifiesto | Sale con 41, sin publicar |
| `publish` | `gh release upload snapshot-v2`: copia con fecha, archivo y **al final** el manifiesto, con `--clobber` | Sale con 50, sin podar |
| `prune` | Borra del release las copias con fecha de más de 14 días que no estén en `keep-snapshots.txt`; borra registros de más de 30 días | Se registra (código interno 60); sale con 0 si lo demás fue bien |

Código 0: todo correcto. Si `catalog` falló pero se publicó, sale con **2** (publicado con huecos pendientes).

## Mensajes con el stack parado (ejemplos)

- `Docker no responde. Abre Docker Desktop y espera a que esté en marcha; después vuelve a ejecutar la tarea.`
- `El servicio consumer no está sano. Arranca el stack con: docker compose up -d (o, en modo remoto, docker compose -f compose.yaml -f compose.remote-db.yaml up -d).`
- `No hay sesión de GitHub CLI. Ejecuta una vez: gh auth login. No se ha publicado nada.`

## Garantías

- Nunca ejecuta `docker compose down`, `down -v`, `rm` de volúmenes ni nada que escriba en la base, salvo lo que hace el cargador a través de Kafka.
- Nunca arranca ni reinicia servicios.
- Nunca escribe secretos en el registro (data-model, sección 4).
- Nunca toca el release `snapshot-latest`.
