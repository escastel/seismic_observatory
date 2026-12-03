# Evidencia de la spec 018: índice de escenarios S1 a S20

Índice de los escenarios de [quickstart.md](../../../specs/018-colab-streamlit-dashboard/quickstart.md). Cada fila se rellena solo con lo que consta en los ficheros de esta carpeta; si una cifra no está en un fichero, no aparece aquí.

Resultados:

- **Superado**: la evidencia guardada cumple el esperado.
- **Parcial**: parte del esperado tiene evidencia; el resto se indica en la fila.
- **Pendiente**: no hay evidencia guardada todavía.
- **Pendiente de la autora**: requiere su acción o su confirmación (Colab, navegador en el alojamiento, publicación, despliegues).

Las horas de «Observado» son UTC y las toma cada fichero de su cabecera.

## Las consultas y la instantánea

| Id | Esperado | Observado | Resultado | Enlace |
|----|----------|-----------|-----------|--------|
| S1 | Verde con 22 nombres; las 19 de la 017 dan lo mismo | 19/19 idénticas sin parámetros; 0 discrepancias en 13 combinaciones; 0 diferencias de cobertura en 701 días; `tests/db/test_dashboard_queries.py` con 202 pasando tras la corrección de T009 | Superado | [s1-defaults-unchanged.md](s1-defaults-unchanged.md) |
| S2 | Filtros frente a recuentos independientes en SQL y en Python | SQL: 0 discrepancias en 13 combinaciones (el mismo fichero de S1). Python (`tests/dashboard/test_filters.py`): 41 pruebas pasan | Superado | [s1-defaults-unchanged.md](s1-defaults-unchanged.md), [s2-s4-unit-tests.md](s2-s4-unit-tests.md) |
| S3 | Instantánea en `data/snapshots/`, sin sintéticos, con manifiesto y huella, menos de 10 MB, generación y verificación en menos de 15 minutos con la publicación | Generación y verificación en 6,9 s; `verify` en 1,3 s; archivo de 849.134 B (0,85 MB); las 7 entradas del contrato; pasos 1 a 6 correctos. Regenerada a las 22:35 (`expected.json` con 22 de 22). La publicación no consta | Parcial (falta la publicación, S18) | [s3-snapshot-generation.md](s3-snapshot-generation.md) |
| S4 | Cada fallo de la verificación detiene con su mensaje y sin cifras | `tests/dashboard/test_snapshot.py`: 27 pruebas pasan, una por cada fallo de la tabla (huella, entradas, ruta, versión, columnas, sintéticos, integridad), el orden de los pasos, la CLI y `download` | Superado | [s2-s4-unit-tests.md](s2-s4-unit-tests.md) |
| S5 | 22 de 22 consultas idénticas a `expected.json`, con `NULL` y `ND` | 22 de 22 idénticas (`selfcheck`) sobre la instantánea `20261202-2235`; carga y arranque 4,4 s | Superado | [s5-parity-real.md](s5-parity-real.md) |
| S6 | Verde; detecta cualquier fuente de tiempo distinta de `now()` | 24 pruebas de paridad pasan (2 escenarios); con un cambio deliberado de `current_timestamp` fallan 4 pruebas | Superado | [s6-s7-engine-parity.md](s6-s7-engine-parity.md) |
| S7 | El motor arranca como root y sin privilegios; autocomprobación; Python no soportado rechazado con mensaje claro | 14 pruebas del motor pasan (incluye Python 3.13 y 3.9 rechazados); 22 de 22 como usuario uid 65534 | Superado | [s6-s7-engine-parity.md](s6-s7-engine-parity.md) |

## Cuaderno y Colab

| Id | Esperado | Observado | Resultado | Enlace |
|----|----------|-----------|-----------|--------|
| S8 | Modo instantánea en contenedor limpio, sin variables de la base; criterios de la 017; cifras iguales a `expected.json` | Código 0 en unos 11 s, sin red; KPI 4, 7 y 4 iguales a `expected.json`; gráficos 3, 2 y 2; sin secretos. Modo base contra la nube sin regresión (8,7 s) | Superado | [s8-notebook-snapshot-mode.md](s8-notebook-snapshot-mode.md) |
| S9 | Colab: ejecución completa en una sesión nueva, sin credenciales; tiempo y versión de Python anotados | Sin evidencia: lo hace la autora | Pendiente de la autora | — |

## Panel

| Id | Esperado | Observado | Resultado | Enlace |
|----|----------|-----------|-----------|--------|
| S10 | Cada lista y el deslizador cambian la vista; cifras según recuento independiente | 35 pruebas de la aplicación pasan (`run_app_tests.sh`); las tres pestañas con las mismas métricas que el cuaderno; capturas de los filtros | Superado (en local, contenedor Linux) | [s10-s11-panel-local.md](s10-s11-panel-local.md) |
| S11 | Sin código, SQL, rutas ni trazas; un fallo forzado muestra un mensaje genérico | Sin SQL, `pre` ni `code` en la página tras todas las interacciones y sin «Traceback». El fallo forzado (instantánea corrupta) lo cubre `test_app.py::test_corrupt_snapshot_shows_the_spanish_message_without_a_trace` (35 pruebas pasan) | Superado (en local) | [s10-s11-panel-local.md](s10-s11-panel-local.md) |
| S12 | Clic fija o quita su filtro; «Otros países» no se selecciona; resalte y rayado; deslizador | En navegador automatizado y en local: resalte, etiqueta del filtro, recálculo, segundo clic que quita el filtro y control temporal. La comprobación en el alojamiento es de la autora | Parcial (local); pendiente de la autora (alojamiento) | [s13-timings-local.md](s13-timings-local.md) |
| S13 | Arranque en frío < 20 s; cada clic o movimiento < 3 s; paso de reproducción < 1 s | Local: arranque en frío 3,1 s y 7,6 s (sin descarga); clics y ventanas entre 0,71 y 0,98 s; paso del control 0,74 a 0,77 s. Desplegado: sin medir | Parcial (local); pendiente (desplegado) | [s13-timings-local.md](s13-timings-local.md) |

## Sin regresión y seguridad

| Id | Esperado | Observado | Resultado | Enlace |
|----|----------|-----------|-----------|--------|
| S14 | Cuaderno de la 017 y su comprobación igual que antes; 0 fallos nuevos en la suite; servicios y puertos sin cambios; único cambio de Compose: el volumen de `jupyter` | Cuaderno contra la nube con código 0 y mismas cifras; figuras idénticas; exposición igual; `git diff` solo en `compose.yaml` (3 líneas). Pendientes: la suite completa (T040) y la comprobación con `CHECK_FORBIDDEN_WORDS` | Parcial | [s14-no-regression.md](s14-no-regression.md), [s14-baseline.md](s14-baseline.md), [s14-exposure-before.md](s14-exposure-before.md), [s14-exposure-after.md](s14-exposure-after.md) |
| S15 | Cero coincidencias de contraseñas, tokens, direcciones y nombres de cuenta; `data/snapshots/` ignorada | Primera pasada: 0 coincidencias en 67 ficheros, 0 en el historial, ninguna IPv4 y ningún campo prohibido en la instantánea; `data/snapshots/` ignorada. Pendiente: el nombre de la cuenta de administración y la segunda pasada (T041) | Parcial | [s15-public-repo.md](s15-public-repo.md) |
| S16 | Enmienda 2.3.0 con el componente y la excepción acotada; principio I intacto; aprobación registrada con fecha | Aprobada el 2026-12-02; constitución en 2.3.0; principios I y VI sin cambios | Superado | [s16-amendment-approval.md](s16-amendment-approval.md) |

## Despliegue (solo tras S16)

| Id | Esperado | Observado | Resultado | Enlace |
|----|----------|-----------|-----------|--------|
| S17 | Spike: el motor embebido arranca en Streamlit Cloud con Python 3.12 y dentro de la memoria | Sin evidencia guardada | Pendiente | — |
| S18 | Release `snapshot-latest` publicado; los dos recursos se descargan sin credenciales | Sin evidencia guardada. Requiere la confirmación de la autora | Pendiente de la autora | — |
| S19 | Panel desplegado: pestañas, filtros, clic, deslizador, aviso de origen y antigüedad; sin código ni trazas | Sin evidencia guardada. Lo hace la autora desde la URL pública | Pendiente de la autora | — |
| S20 | Refresco: el panel recarga en 15 minutos como máximo y Colab usa la nueva instantánea | Sin evidencia guardada. Depende de S18 | Pendiente | — |

## Notas

- No se indexan en esta tabla los ficheros que no son escenarios: `dashboard-benchmark.md` (medición de consultas, T036), `figure_structure.py`, `s14-figure-structure-*.txt`, la carpeta [plan-experiments/](plan-experiments/README.md) y las capturas de [screens/](screens/).
- Las cifras del panel y de Colab dependen de la instantánea: cada fichero indica su hora de referencia y su huella o nombre.
- Los experimentos de `plan-experiments/` demuestran la viabilidad en Docker, no en Colab ni en Streamlit Cloud; no sustituyen S9, S17 ni S19.
