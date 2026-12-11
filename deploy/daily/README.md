# Actualización diaria (spec 019)

`refresh.sh` descarga el hueco del catálogo, espera al consumidor, genera y verifica la instantánea y
la publica en el release `snapshot-v2` de GitHub. Detalle en
`specs/019-fresh-comparable-data/contracts/daily-refresh.md`.

## Requisitos

- Docker Desktop en marcha y el stack arrancado y sano (`docker compose up -d`, o en modo remoto
  `docker compose -f compose.yaml -f compose.remote-db.yaml up -d`). La tarea nunca arranca servicios.
- GitHub CLI: `winget install --id GitHub.cli`; después, una vez, `gh auth login`. El token queda en el
  Administrador de credenciales de Windows, no en el repositorio.
- El release `snapshot-v2` debe existir (créalo una vez: `gh release create snapshot-v2 --title snapshot-v2 --notes "Instantánea diaria"`).
- Git para Windows (usa su `bash.exe`).

## Instalar, ejecutar y desinstalar

Desde la raíz del repositorio, en PowerShell (sin administrador):

```text
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1             # diaria a las 06:30
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -At 07:00   # otra hora
powershell -ExecutionPolicy Bypass -File deploy/daily/install-task.ps1 -Uninstall
```

Para probarla a mano: Programador de tareas, tarea `ObservatorioSismico-ActualizacionDiaria`, «Ejecutar».
También desde Git Bash: `bash deploy/daily/refresh.sh` (con `DAILY_REFRESH_DRY_PUBLISH=1` hace todo menos
llamar a `gh`). La tarea solo se ejecuta con tu sesión iniciada y, si el equipo estaba apagado, en cuanto sea posible.

## Registro

`data/logs/daily-refresh/AAAAMMDD-HHMMSS.log` (ignorado por Git, se borran a los 30 días). Termina con un
resumen de una línea por paso y el código de salida. Los valores de `.env` y los tokens de GitHub se
sustituyen por `***`.

## Códigos de salida

| Código | Significado |
|--------|-------------|
| 0 | Todo correcto |
| 2 | Publicado, pero falló la descarga del catálogo (huecos pendientes) |
| 10 | Ya había otra ejecución en curso |
| 11 | Docker parado o servicios del stack no sanos |
| 12 | Sin sesión de GitHub CLI (`gh auth login`) |
| 30 | El consumidor no vació el topic del catálogo en 15 min |
| 40 | Falló la generación de la instantánea |
| 41 | Falló la verificación |
| 50 | Falló la publicación (no se poda) |

La poda borra del release las copias con fecha de más de 14 días que no estén en `keep-snapshots.txt`.
