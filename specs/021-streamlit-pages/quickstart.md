# Quickstart: validación del panel en tres páginas

Evidencia de cada escenario en `docs/evidence/021/pNN-*.md` (esperado, observado, orden y salida o captura). Todo en local:
nada contra Azure. Git Bash en Windows: `MSYS_NO_PATHCONV=1` en órdenes con rutas de contenedor; `py` en lugar de `python3`.

## Requisitos

- Docker Desktop en marcha (no hace falta el stack: el panel no usa la base).
- Instantánea v2 local en `data/snapshots/<carpeta>/` (`dashboard-snapshot.tar.gz` + `dashboard-snapshot.manifest.json`).
- Para capturas: Chrome instalado y `npm i playwright-core` en el scratchpad (nunca la imagen Docker de Playwright).

## Órdenes

```bash
# Pruebas del panel (imagen propia, sin red, con node; monta data/snapshots en solo lectura si existe)
bash tests/dashboard/run_app_tests.sh

# Servir el panel con la instantánea local (contenedor de un solo uso)
MSYS_NO_PATHCONV=1 docker run --rm -p 8501:8501 -v "$(pwd -W):/repo:ro" -w /repo \
  -e DASHBOARD_SNAPSHOT_BASE_URL=file:///repo/data/snapshots/<carpeta>/ \
  observatory-panel-tests:clean streamlit run streamlit_app/app.py --server.headless true

# Capturas y medidas (desde el scratchpad con playwright-core instalado)
node docs/evidence/021/capture.mjs http://localhost:8501 docs/evidence/021/screens
```

## Escenarios

| Id | Escenario | Esperado | Requisitos |
|---|---|---|---|
| P1 | Pruebas del panel | `run_app_tests.sh` sale con 0 y 0 fallos (incluida la paridad con node) | FR-038, SC-008 |
| P2 | Tres páginas y navegación | Lateral con Fenómeno (por defecto), Calidad del dato y Tubería; cada una abre sin errores con la instantánea local | FR-001, SC-005 |
| P3 | Mismas cifras que el cuaderno | Paridad Python/JS en el periodo por defecto y ≥ 6 combinaciones sobre la instantánea real: 0 discrepancias | FR-009, FR-032, SC-001 |
| P4 | KPI de Fenómeno | 4 KPI con referencia del año anterior, variación o ND y minigráfica; ND con referencia 0 | FR-010, FR-011 |
| P5 | Visualizaciones de Fenómeno | Mapa con tooltip (lugar, fecha UTC, magnitud, profundidad), línea diaria con año anterior, países por valor, histograma y bandas desde cero; 0 sectores ni 3D | FR-013 a FR-016, SC-002 |
| P6 | Filtros | Cambiar periodo, magnitud y país/mar actualiza toda «Fenómeno» en < 3 s; título y declaración cambian; «Quitar filtros» repone; combinación sin eventos da 0/ND sin errores | FR-006, FR-007, SC-005 |
| P7 | Filtros entre páginas | Los filtros siguen al volver; en Calidad y Tubería los que no aplican dicen «No aplica en esta página» | FR-008, FR-020a, FR-031 |
| P8 | Una pantalla a 1920×1080 | Captura de Fenómeno; `scrollHeight ≤ innerHeight` | FR-017, FR-035, SC-003 |
| P9 | Tableta y móvil | Capturas de las 3 páginas a 1024×768 y 390×844; `scrollWidth ≤ innerWidth`; orden de lectura; filtros accesibles | FR-036, FR-037, SC-004 |
| P10 | Calidad: KPI y gráficos | 4 KPI con su referencia (año anterior o periodo anterior, escrita) y minigráfica; línea semanal del 10 km, tipos de magnitud, 10 km según magnitud | FR-021, FR-022 |
| P11 | Calidad: perfil y recuentos | Tabla con tipo, ausentes, rango, anomalías con denominador y decisión; recuentos = recuento independiente sobre la instantánea (0 diferencias); línea de hallazgo con cifras calculadas | FR-023 a FR-026, SC-006 |
| P12 | Tubería | Diagrama con cifras donde las hay y «no disponible sin conexión a la base» en Kafka y consumidor; frescura; KPI y consultas por día = recuento independiente; sin `replay_selection` | FR-027 a FR-031 |
| P13 | Instantánea antigua y errores | Con una instantánea de > 7 días, aviso en las 3 páginas; con una URL que no existe, mensaje claro en español | FR-003, casos límite |
| P14 | Paleta y textos | 4 colores con significado, iguales en las 3 páginas; textos en español; sin identificadores de evento | FR-004, FR-018, FR-034, SC-007 |
| P15 | Sin secretos ni ficheros prohibidos | `CHECK_FORBIDDEN_WORDS` / búsqueda de IP y claves en los ficheros versionados de la spec: 0; mockups y rúbrica sin versionar | SC-010 |
| P16 | Rúbrica y despliegue | Tabla de los 7 criterios con nivel y evidencia; guía local de despliegue; la autora despliega y anota la URL | FR-040, FR-041, SC-009 |

La suite general del proyecto (`tests` y `tests/db`) la ejecuta la sesión principal una vez al final para confirmar que no
empeora (SC-008).
