# Quickstart: validación de la 019

La evidencia de cada escenario (esperado, observado y salida) va a `docs/evidence/019/`. V1–V12 se ejecutan en **modo local**; V13–V14 los ejecuta la autora contra la base en uso (Azure).

**Requisitos**: stack local arrancado y sano (`docker compose up --build -d`), con el catálogo de 2025 cargado en el volumen local; Git Bash con `MSYS_NO_PATHCONV=1` en las órdenes con rutas de contenedor.

| # | Escenario | Orden o acción | Esperado |
|---|-----------|----------------|----------|
| V1 | Diagnóstico de profundidades negativas | consulta `negative-depth-diagnosis` (local) y script sobre la instantánea del 2026-12-02 | Instantánea: 36 negativas, 31 marcadas y 5 sin marca, todas ingeridas antes del 2026-11-16 08:18 UTC |
| V2 | `quality-reflag` en simulación | `run --rm consumer python -m app.reflag` | Informa los eventos que ganarían `negative_depth`; la base no cambia (recuento de marcas igual antes y después) |
| V3 | `quality-reflag --apply` e idempotencia | `--apply` dos veces | 1.ª: N eventos ganan la marca, 0 valores cambiados (comparación de columnas antes y después); 2.ª: 0 cambios |
| V4 | Cargar un mes de 2024 en local | `catalog-loader --start 2024-03-01 --end 2024-04-01` | Recuento en la base = recuento sobre los ficheros descargados; `core.extraction` registra cada intervalo |
| V5 | Repetir la carga | la misma orden | Recuentos sin cambios; ficheros reutilizados |
| V6 | 2024 no altera las referencias de 2025 | `pytest tests/db/test_2024_does_not_change_2025_queries.py` | Resultados idénticos antes y después |
| V7 | Cobertura por día | consulta `catalog-coverage-by-day` para marzo de 2024 | 0 días sin cubrir |
| V8 | `--since-last` | `catalog-loader --since-last --dry-run` y luego sin `--dry-run` | Ventana = último fin − 3 días → hoy 00:00 UTC; segunda ejecución sin cambios de recuento |
| V9 | Instantánea v2 | `generate` y `verify` en local | `schema_version` 2; 3 columnas nuevas; 100 % en rango; mismo lugar que en la base; 22/22 consultas idénticas; tamaño medido < 10 MB |
| V10 | Rechazo de la versión 1 | cargar la instantánea del 2026-12-02 con el código nuevo | `Esta instantánea es de la versión 1 y este cuaderno espera la 2` |
| V11 | Tarea con el stack arrancado | `DAILY_REFRESH_DRY_PUBLISH=1 bash deploy/daily/refresh.sh` | Pasos `ok`, publicación simulada en orden (copia con fecha, archivo, manifiesto), poda simulada; código 0; < 20 min |
| V12 | Tarea con el stack parado, instantánea corrupta y secretos | `tests/daily/run_refresh_checks.sh` | Stack parado: código 11 y mensaje claro, 0 publicaciones; corrupta: código 41, 0 publicaciones; registro sin ningún valor de `.env` |
| V13 | (autora, Azure) Datos | carga de 2024 completa, `catalog-coverage-by-day` para 2024, `quality-reflag` y `--apply` | 366 días cubiertos; recuento igual al de los ficheros; 0 profundidades negativas sin marca |
| V14 | (autora) Tarea real | instalar `gh` y `gh auth login`, `gh release create snapshot-v2 --prerelease`, `install-task.ps1`, ejecutar la tarea a mano desde el Programador de tareas | Código 0; recursos en `snapshot-v2`; `snapshot-latest` sin cambios; registro sin secretos; al día siguiente, ejecución programada correcta |
