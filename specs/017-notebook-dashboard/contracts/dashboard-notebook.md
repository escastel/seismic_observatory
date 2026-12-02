# Contrato: `notebooks/02-dashboard.ipynb`

Cuaderno del cuadro de mando, ejecutado en el servicio `jupyter` de la 016. Lee las métricas de `/queries/dashboard.sql` (montado en solo lectura desde `./db/queries`) y solo les da forma (FR-004).

## Estructura

| Orden | Celda | Contenido |
|-------|-------|-----------|
| 1 | Markdown | Título; público por vista; las tres familias y el test «¿de quién es la culpa?»; por qué barras y bullet graph y no tarta ni velocímetro (FR-021, research R11); fuera de alcance (móvil, interactividad con núcleo, Metabase); aviso de que no es predicción ni evaluación de riesgo |
| 2 | Código | Conexión, idéntica en comportamiento a la de `01-current-state.ipynb`: variables `DB_HOST`, `DB_PORT`, `POSTGRES_DB`, `DB_READER_PASSWORD`; rol `observatory_reader`; modo mostrado como «local» o «remoto, a través del túnel», nunca la dirección; error claro y parada si falta algo o la base no responde |
| 3 | Código | Carga de `/queries/dashboard.sql` por marcas `-- name:`; comprobación de que están todos los nombres del contrato; `run(name)` devuelve un DataFrame y para con error si una consulta de una fila no devuelve exactamente una |
| 4 | Código | Plantilla visual común y función `show(fig)` que muestra la figura con `fig.to_html(full_html=False, include_plotlyjs=<solo la primera vez>, include_mathjax=False)` dentro de `display(HTML(...))` (research R2, R11). Ninguna figura se muestra con `fig.show()` |
| 5–6 | Markdown + código, etiqueta `view-1` | Vista 1: línea de declaración y una figura |
| 7–8 | etiqueta `view-2` | Vista 2: ídem |
| 9–10 | etiqueta `view-3` | Vista 3: ídem |
| 11 | Markdown | Cómo exportar a HTML y dónde queda (`data/exports/`, sin versionar) |

## Cada vista

```text
┌───────────────────────────────────────────────────────────────┐
│ Periodo · Filtros · Unidad · Sin valor · Público   (Markdown) │  ← arriba a la izquierda (D8, D9)
├──────────────┬──────────────┬──────────────┬──────────────────┤
│ KPI 1        │ KPI 2        │ KPI 3        │ KPI 4            │  ← fila de KPI (≤ 4)
├──────────────┴──────────────┼──────────────┴──────────────────┤
│ Gráfico 1                   │ Gráfico 2                       │  ← gráficos (≤ 3)
├─────────────────────────────┴─────────────────────────────────┤
│ Gráfico 3 (si lo hay)                                         │
└───────────────────────────────────────────────────────────────┘
```

| Vista | Público | KPI | Gráficos |
|-------|---------|-----|----------|
| 1. Fenómeno | Evaluación y análisis | Eventos del periodo; eventos M ≥ 4 frente a la media diaria de 2025 (bullet graph con la media como marca de **referencia**, sin color de estado; texto `ratio_display`); magnitud máxima; % sin país asignado | Eventos por ventana horaria (24 barras, vacías incluidas); eventos por país (barras horizontales ordenadas, «Sin país asignado» con su tono propio); distribución de magnitudes (barras por intervalo de 0,5, con «Sin magnitud: N» anotado) |
| 2. Tubería | Operación (la persona autora) | Frescura; ciclos (% de los esperados); fallos definitivos; cuarentena nueva — cada uno con objetivo y estado | Ciclos por hora frente a los esperados (barras con la línea del esperado; la hora en curso marcada como parcial); bullet graphs de mediana del retardo, p95 de la duración de la consulta y reintentos medios, cada uno con su objetivo |
| 3. Fuente | Calidad del dato | % profundidad = 10 km (M ≥ 4) frente a 2025; % sin magnitud (feed); % revisados (feed); % con profundidad negativa (feed) — cada uno con su línea base y `diff_pp`, sin estado | Tipos de magnitud, reciente frente a línea base (barras agrupadas, dos grises); % de profundidad = 10 km por banda de magnitud |

## Reglas de presentación

- Solo trazas `go.Bar` y `go.Indicator`; un `go.Indicator` con `gauge` lleva `shape = "bullet"`. Nada de `go.Pie`, `go.Scatterpolar`, `go.Scatter`, 3D ni `gauge.shape = "angular"`.
- Ejes de barras desde 0; etiqueta directa en cada barra; categorías ordenadas por valor (las ventanas horarias y los intervalos de magnitud, por su orden natural).
- Color: gris neutro para los datos; un único color de alerta para `meets = false` en la vista 2; `meets = true` en tono discreto; `meets = NULL` en gris con el texto «sin datos». Ningún color de estado en las vistas 1 y 3.
- Sin `ipywidgets`, sin `FigureWidget`, sin `display` de controles. Si en el futuro hace falta interactividad, `updatemenus` dentro de la figura.
- Ninguna salida muestra la dirección de la base, contraseñas, tokens ni nombres de cuentas.

## Comprobación automática del cuaderno ejecutado

`tests/notebook/check_dashboard.py`, ejecutado dentro del contenedor `jupyter` (research R9):

```text
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -e CHECK_FORBIDDEN_WORDS='<cuenta de administración>' jupyter python -I - < tests/notebook/check_dashboard.py
```

Sale con 0 solo si: tipos de traza permitidos; ≤ 4 KPI y ≤ 3 gráficos por etiqueta `view-N` (KPI = `indicator` en la fila superior de la figura; gráfico = cada eje `xy` y cada bloque de `indicator` bajo la fila de KPI que comparte celda, así los tres bullet graph de la vista 2 son un gráfico); ningún secreto del entorno, IPv4 literal ni la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar) en las salidas; el HTML exportado no carga scripts externos. Imprime un resumen por vista sin ningún valor sensible.

## Exportación

```text
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T jupyter jupyter nbconvert --to html --execute --no-input --stdout \
    --HTMLExporter.mathjax_url= --HTMLExporter.require_js_url= 02-dashboard.ipynb \
    > data/exports/02-dashboard-<AAAAMMDD-HHMM>.html
```

`--no-input` oculta el código: un cuadro de mando no enseña su fuente. Las dos opciones de `HTMLExporter` vacían los scripts de CDN que añade la plantilla de `nbconvert`.

El cuaderno se versiona sin salidas (`jupyter nbconvert --clear-output --inplace 02-dashboard.ipynb` antes de cada commit); la exportación no se versiona (research R2).
