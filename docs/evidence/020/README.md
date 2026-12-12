# Evidencia de la spec 020 · Cuaderno de entrega

Escenarios de [specs/020-delivery-notebook/quickstart.md](../../../specs/020-delivery-notebook/quickstart.md). Cada fichero lleva lo
esperado, lo observado y la salida. Todo se ejecuta contra la **base local** o la **instantánea**; lo que va contra la base en uso
(Azure) lo ejecuta y anota la autora.

**Datos de partida en la base local (2026-12-12)**: 36 730 eventos reales desde 2024 (2024 solo en parte: 1 122 eventos, de las
pruebas de la 019), 34 516 con M ≥ 4 y 27 083 sin país. La base en uso tiene 2024, 2025 y 2026 completos con M ≥ 4.

| Id | Qué prueba | Estado | Evidencia |
|---|---|---|---|
| N1 | Consultas nuevas | superado | `n01-sql-validation.txt`, `n01-delivery-queries.txt` |
| N2 | Componente y contorno | superado | `n02-unit.txt`, `n02-db-suite.txt` |
| N3 | Cuaderno sin salidas (sustituido por N17 tras la enmienda 2.5.0) | superado | `n03-no-outputs.txt` |
| N4 | Modo instantánea de principio a fin | superado | `n04-snapshot-mode.txt` |
| N5 | Equivalencia JS / pandas / SQL | superado | `n05-equivalence.txt` |
| N6 | Reglas de visualización | superado | `n06-chart-rules.txt` |
| N7 | Modo base local de principio a fin | superado | `n07-local-mode.txt` |
| N8 | Coordenadas del JSON y recuento | superado | `n08-extraction.txt` |
| N9 | Solo lectura y conexión liberada | superado | `n09-read-only.txt` |
| N10 | Sin secretos en la copia | superado | `n10-export-local.txt` |
| N11 | Una pantalla 1920×1080 | superado | `n11-one-screen.png`, `n11-one-screen.txt` |
| N12 | Filtros en el HTML autónomo | superado | `n12-filters-*.png`, `n12-responsive-*.png`, `n12-filters.txt`, `n12-browser-report.json` |
| N13 | Copia de entrega contra la base en uso | superado (palabras prohibidas pendientes de la autora) | `n13-author-export.md` |
| N14 | Un solo cuaderno | superado | `n14-single-notebook.txt` |
| N15 | Colab | superado | `n15-colab.md` |
| N16 | Cumplimiento de la rúbrica | hecho | `n16-rubric.md` |
| N17 | Copia ejecutada publicada en el repositorio (enmienda 2.5.0) | superado | `n17-published-copy.txt` |

## Resumen de la suite (2026-12-12, una sola ejecución)

- `tests/unit` y `tests/dashboard` (`--no-deps`): 595 superadas, 3 saltadas (2 por SQLAlchemy ausente en la imagen tests,
  1 que va en su propia imagen). `n02-unit.txt`.
- `tests/db` (`PGHOST=postgres`): 542 superadas en 5 min. `n02-db-suite.txt`.
- Checker del cuaderno: modo base local (7 s) y modo instantánea sin red (15 s), código 0 en ambos.

La guía local para la autora (`author-steps.md`) no se versiona.
