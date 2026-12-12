# Quickstart: validación del cuaderno de entrega (spec 020)

Cada escenario deja su evidencia (esperado, observado, salida) en `docs/evidence/020/`. Órdenes desde la raíz del repositorio, en Git
Bash (`MSYS_NO_PATHCONV=1` en las que llevan rutas de contenedor). **Nada se ejecuta contra Azure salvo N13, que lanza la autora.**

## Requisitos previos

- Instantánea v2 local en `data/snapshots/<AAAAMMDD-HHMM>/` (descargada de `snapshot-v2` o generada en local).
- Para N7–N9: stack en **modo local** con datos (permiso de la autora para cambiar de modo; al terminar, volver a remoto).
- Imágenes: `python:3.12-slim` (modo instantánea) fuera del repositorio; la captura (N11, N12) usa `playwright-core` con el Chrome del equipo, también fuera del repositorio.

## Escenarios

| Id | Qué prueba | Orden (resumen) | Esperado | Evidencia |
|---|---|---|---|---|
| N1 | Consultas nuevas (FR-006, FR-007, FR-008) | `compose.dev.yaml run --rm --no-deps tests pytest tests/db/test_delivery_queries.py` | Todas pasan: columnas exactas, LEFT JOIN conserva sin país, sin sintéticos, JSON = columnas, resumen coherente | `n01-delivery-queries.txt` |
| N2 | Componente y contorno (FR-024, FR-029) | `… tests pytest tests/unit/test_delivery_page.py tests/unit/test_world_outline.py` | Pasan: HTML sin recursos externos, carga válida, periodos correctos | `n02-unit.txt` |
| N3 | Cuaderno sin salidas (FR-034) | `check_delivery.py` punto 1 | 0 salidas, 0 `execution_count` | `n03-no-outputs.txt` |
| N4 | Modo instantánea de principio a fin (FR-033, historia 5) | `bash tests/notebook/run_snapshot_mode.sh` | Código 0; origen «instantánea»; sin variables de la base | `n04-snapshot-mode.txt` |
| N5 | Equivalencia JS / pandas / SQL (FR-027, FR-031, SC-005) | Dentro de N4 (`CHECK_REQUIRE_NODE=1`) | 7 combinaciones iguales | `n05-equivalence.txt` |
| N6 | Reglas de visualización (FR-021, FR-023, SC-006) | Dentro de N4, punto 6 | 5–7 figuras, sin sectores ni 3D, barras desde 0 | `n06-chart-rules.txt` |
| N7 | Modo base local de principio a fin (FR-033, historia 1) | `docker compose --profile notebook exec -T jupyter python -I - < tests/notebook/check_delivery.py` | Código 0; «modo local» | `n07-local-mode.txt` |
| N8 | Coordenadas del JSON y recuento (SC-002, SC-003) | Salida de N7 | `mismatches = 0`; filas = recuento SQL | `n08-extraction.txt` |
| N9 | Solo lectura y conexión liberada (FR-009, FR-010) | Salida de N7 | «Comprobación SUPERADA … InsufficientPrivilege»; `dispose` ejecutado | `n09-read-only.txt` |
| N10 | Sin secretos en la copia (FR-034, SC-008) | `bash deploy/export-delivery.sh` (modo local) y comprobador sobre los ficheros | 3 ficheros en `data/exports/`; 0 secretos, 0 IP, 0 scripts externos | `n10-export-local.txt` |
| N11 | Una pantalla 1920×1080 (FR-025, SC-007) | Captura del HTML autónomo con Chromium sin interfaz | Todo visible sin desplazamiento; `scrollHeight ≤ 1080` | `n11-one-screen.png` + `.txt` |
| N12 | Filtros en el HTML autónomo (historia 4) | Misma imagen: cambiar periodo, magnitud, país y mar; capturas | Todas las visualizaciones cambian; título y declaración actualizados; «Quitar filtros» vuelve al defecto | `n12-filters-*.png` + `.txt` |
| N13 | Copia de entrega contra la base en uso (historia 6) | **La autora**: guía local, `bash deploy/export-delivery.sh --remote` | Código 0; 3 ficheros; «modo remoto, por el túnel» | `n13-author-export.md` (la anota la autora) |
| N14 | Un solo cuaderno (FR-001, SC-009) | `ls notebooks/` y `grep -rn "01-current-state\|02-dashboard"` fuera de specs/evidencias 016–019 | Solo `03-entrega.ipynb` y `README.md`; solo notas de «retirado en la spec 020», ningún enlace ni instrucción | `n14-single-notebook.txt` |
| N15 | Colab (historia 5, FR-036) | Tras el permiso y la etiqueta: abrir el enlace en una sesión nueva y ejecutar todo | Termina sin errores con la instantánea | `n15-colab.md` (la anota la autora) |
| N16 | Cumplimiento de la rúbrica (SC-011) | Revisión criterio a criterio con la evidencia anterior | 7/7 Excelente con evidencia | `n16-rubric.md` |
