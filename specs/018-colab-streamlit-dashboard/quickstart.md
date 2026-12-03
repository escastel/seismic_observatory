# Quickstart: verificar el cuadro de mando publicable (spec 018)

Guía de validación con el sistema real. La evidencia de cada escenario (esperado, observado, salida) va en `docs/evidence/018/`, con el método de la skill `verify-stack`. En Git Bash, anteponer `MSYS_NO_PATHCONV=1` a las órdenes con rutas de contenedor.

## Requisitos previos

- Modo remoto en marcha y sano (la base de la nube es la que está en uso): `db-tunnel` en `healthy`. Si queda reintentando con `Connection refused`, lo primero es comprobar si la IP doméstica cambió y actualizar la regla del NSG.
- El servicio `jupyter` levantado con `./dashboard` montado (esta feature añade ese volumen de solo lectura): `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter`.
- Para las pruebas: modo **local** (`compose.yaml` + `compose.dev.yaml`); nunca dos ejecuciones de `tests/db` a la vez.
- Para publicar: `gh` autenticado en el equipo de la autora, y **la enmienda 2.3.0 aprobada** (S16).
- Para el panel desplegado y para Colab: una cuenta de Streamlit y una cuenta de Google de la autora.

Abreviaturas:

```text
REMOTE = docker compose -f compose.yaml -f compose.remote-db.yaml
NB     = $REMOTE --profile notebook exec -T -w /opt/observatory jupyter
TESTS  = docker compose -f compose.yaml -f compose.dev.yaml run --rm tests
```

## Escenarios

### Las consultas y la instantánea

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| S1 | Los parámetros no cambian la 017 | `$TESTS pytest tests/db/test_dashboard_queries.py -v` | Verde con los mismos datos y con 22 nombres; sin parámetros las 19 de la 017 dan lo mismo | US7, FR-024 |
| S2 | Filtros frente a recuentos independientes | `$TESTS pytest tests/db/test_dashboard_queries.py tests/dashboard/test_filters.py -v` (la primera usa la base de pruebas: no en paralelo con otras de `tests/db`) | En SQL, todas las combinaciones de ventana, magnitud, país, selecciones y finales coinciden con recuentos independientes; cada reparto suma el total filtrado por los demás; comparación en M ≥ 4; la cobertura marca los días con hueco. En Python, las transiciones del clic y las posiciones del control temporal | US4, US5, FR-016 a FR-018, FR-022 a FR-025 |
| S3 | Generar la instantánea de la base real | `$NB python -m dashboard snapshot generate` y `... snapshot verify <archivo>` | Archivo en `/tmp/snapshots/` del contenedor, copiado a `data/snapshots/`, sin sintéticos ni columnas prohibidas, con manifiesto, huella y `expected.json`; menos de 10 MB; la generación y la verificación terminan en menos de 15 minutos con la publicación (SC-003) | US3, FR-001 a FR-004 |
| S4 | Verificaciones negativas | `$TESTS pytest tests/dashboard/test_snapshot.py -v` | Cada fallo de la tabla de verificación (huella, entradas, versión de esquema, columnas, sintéticos, integridad, resultados) detiene con su mensaje y no muestra cifras | US1-5, US3-6 |
| S5 | Paridad base e instantánea con datos reales | cargar la instantánea de S3 y comparar con `expected.json` | 22 de 22 consultas idénticas, incluidos `NULL` y `ND` | US2, FR-008, SC-002 |
| S6 | Paridad con datos conocidos y hora de referencia anterior a la real | `$TESTS pytest tests/db/test_dashboard_snapshot_parity.py -v` | Verde; detecta cualquier fuente de tiempo distinta de `now()` | US2, FR-007, FR-008 |
| S7 | El motor real arranca donde se despliega | `$TESTS pytest tests/dashboard/test_engine.py -v` | Arranca como root y como usuario sin privilegios; pasa la autocomprobación; versión de Python no soportada: mensaje claro | R1, FR-010 |

### Cuaderno y Colab

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| S8 | El cuaderno en modo instantánea, en un contenedor limpio | `bash tests/notebook/run_snapshot_mode.sh` (contenedor sin variables de la base y con la instantánea por `file://`) | Se ejecuta de principio a fin; mismos criterios que la 017 (tipos de traza, ≤ 4 KPI y ≤ 3 gráficos, sin secretos); no usa ninguna variable de la base; las cifras coinciden con las del modo base | US1, US2, FR-009, FR-013, FR-014 |
| S9 | Colab: ejecución completa en una sesión nueva | **La autora**, desde el enlace del repositorio | Las tres vistas, sin pedir credenciales; tiempo total y versión de Python de Colab anotados; la figura se ve (con plotly.js incrustado) | US1, FR-010, SC-001 |

### Panel

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| S10 | El panel arranca y filtra | `$TESTS pytest tests/dashboard/test_app.py -v` (`AppTest` sobre una instantánea de prueba) | Cada lista y el deslizador cambian la vista; las cifras coinciden con el recuento independiente | US4, SC-005 |
| S11 | El panel no enseña código ni errores técnicos | la misma prueba más revisión a ojo del panel local | Ninguna pantalla con código, `SELECT`, rutas o trazas; un fallo forzado muestra un mensaje genérico sin traza | FR-015, SC-007 |
| S12 | Clic y control temporal | pruebas puras de `params.apply_click` y de las transiciones; después la autora en el navegador | Cada clic fija o quita su filtro; «Otros países» no se selecciona; el resalte y el rayado de cobertura se ven; el deslizador mueve la ventana | US5, FR-021 a FR-025 |
| S13 | Arranque en frío y tiempo de cada interacción | medición en el panel local y en el desplegado | Primera pantalla en frío < 20 s (SC-008); cada clic o movimiento < 3 s (SC-012); la reproducción automática solo si cada paso < 1 s | SC-008, SC-012 |

### Sin regresión y seguridad

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| S14 | No se rompe nada | cuaderno de la 017 y su comprobación contra la base; suite completa **una sola vez** en modo local; `bash tests/startup/check_exposure.sh` en los dos modos | Cuaderno y comprobación igual que antes; 0 fallos nuevos; servicios y puertos sin cambios; el único cambio de Compose es el volumen de solo lectura de `jupyter` | US7, SC-009 |
| S15 | Nada sensible en lo versionado ni en lo publicado | revisión de `git diff main --stat`, de la instantánea y del release; búsqueda de contraseñas, tokens, direcciones y nombres de cuenta | Cero coincidencias; `data/snapshots/` está en `.gitignore` | US6, SC-004 |
| S16 | La enmienda 2.3.0, aprobada **antes** de desplegar | revisar `constitution.md` y `CLAUDE.md` y la aprobación de la responsable | Versión 2.3.0 con el componente y la excepción acotada; el principio I intacto; aprobación registrada con fecha | US6, FR-027, SC-010 |

### Despliegue (solo tras S16)

| Id | Qué se comprueba | Orden | Esperado | Historia / requisito |
|----|------------------|-------|----------|----------------------|
| S17 | *Spike*: el motor embebido funciona en Streamlit Cloud | desplegar una aplicación mínima que arranque el motor y ejecute una consulta | Arranca como el usuario del alojamiento, sin errores, con su Python (3.12) y dentro de su memoria; si no, se activa el plan B de R1 antes de seguir | R1 |
| S18 | Publicación del release | `gh release create snapshot-latest --prerelease` y `gh release upload ... --clobber` (con confirmación de la autora) | Los dos recursos se descargan **sin credenciales** desde una máquina limpia con la URL del contrato | US3, FR-004 |
| S19 | El panel desplegado | **La autora**, desde la URL pública | Las tres pestañas, los filtros, el clic y el deslizador funcionan; el aviso de origen y la antigüedad se ven; no hay código ni trazas | US4, US5, SC-007 |
| S20 | Refresco | generar y publicar una instantánea nueva | El panel la recarga en ≤ 15 min y Colab usa la nueva en su siguiente ejecución | US3, FR-003 |

## Notas

- Las cifras del panel y de Colab dependen de la instantánea; la evidencia guarda su hora de referencia y el nombre de archivo con su huella.
- `S5`, `S9`, `S17` y `S19` son los que solo se pueden hacer con el sistema real o con el alojamiento: no se dan por superados por tener código que lo prevea (principio IX).
- Los experimentos del plan ([docs/evidence/018/plan-experiments/](../../docs/evidence/018/plan-experiments/README.md)) no sustituyen estas pruebas: demuestran la viabilidad en Docker, no en Colab ni en Streamlit Cloud.
