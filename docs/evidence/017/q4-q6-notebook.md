- Observado (UTC): 2026-12-01T10:52:36Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q4, Q5 y Q6 · El cuaderno ejecutado contra la nube, su comprobación y su exportación (T016)

## Q4 · De principio a fin

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T jupyter jupyter nbconvert --to notebook --execute --stdout 02-dashboard.ipynb > /tmp/02x.ipynb`
- **Esperado**: código de salida 0; menos de 60 s (objetivo del plan).
- **Observado**: código de salida **0**; **17 s**. El fichero versionado tiene 11 celdas y 0 salidas. **Superada.**

## Q5 · Forma y secretos del cuaderno ejecutado

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T jupyter python -I - < tests/notebook/check_dashboard.py`
- **Esperado**: salida 0; por vista ≤ 4 KPI y ≤ 3 gráficos; solo `bar` e `indicator` (con `gauge` solo `bullet`); ningún secreto del entorno, IPv4 ni la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar); ningún script externo; color de alerta solo donde `meets = false`.
- **Observado** (código de salida **0**):

```text
Cuaderno ejecutado: 02-dashboard.ipynb; HTML exportado en memoria (5.3 MB)
view-1: 1 figura(s), 4 KPI (máx. 4), 3 gráfico(s) (máx. 3); trazas: bar=3, indicator=4
view-2: 1 figura(s), 4 KPI (máx. 4), 2 gráfico(s) (máx. 3); trazas: bar=2, indicator=7
view-3: 1 figura(s), 4 KPI (máx. 4), 2 gráfico(s) (máx. 3); trazas: bar=3, indicator=4
OK: todas las comprobaciones superadas
```

Repetida tras la revisión de textos de la sesión principal (aviso de periodo incompleto en la vista 1 y aviso de ciclos en la vista 2): **0** de nuevo. El autor de la comprobación la probó con cuadernos desechables que tenían a propósito una tarta, un velocímetro, 5 KPI, el color de alerta sobre `meets = true`, una IPv4 y la cuenta de administración de la máquina remota (variable `CHECK_FORBIDDEN_WORDS`, pasada al ejecutar), y falló en todos. **Superada.**

## Q6 · Exportación estática

- **Orden**: `docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook exec -T jupyter jupyter nbconvert --to html --execute --stdout --HTMLExporter.mathjax_url= --HTMLExporter.require_js_url= 02-dashboard.ipynb > data/exports/02-dashboard-20261201-1049.html`
- **Esperado**: fichero en `data/exports/` (ignorado por Git), sin `<script src="http`, con las tres figuras.
- **Observado**: código de salida **0**; 5.258.761 bytes; SHA-256 `2ae0c4ec2eadcbf2dbea419122fe20f2cbfd24d07314e0d0f802ee922ec748b8`; scripts con `src`: solo 2 `<script src="">` vacíos; 3 llamadas `Plotly.newPlot`. `git check-ignore` confirma que `data/exports/` no se versiona.
- **Revisión visual sin red**: la autora abrió el HTML en el navegador con la red desactivada el 2026-12-02 y lo dio por bueno («ya lo comprobé»; no anotó más detalle). Esa comprobación se hizo sobre la exportación del 2026-12-01, anterior a los arreglos de la revisión visual de abajo; la captura posterior a los arreglos la hizo el agente con Chrome sin interfaz. **Superada.**

## Revisión visual del 2026-12-02 (posterior a Q5 y Q6)

Q5 comprueba estructura (tipos de traza, recuentos, secretos), no maquetación. Al capturar la exportación con Chrome sin interfaz (`--headless=new --screenshot`, ventana de 1300 px) y mirarla, aparecieron defectos que Q5 no detecta y que la autora ya había notado:

- **Vista 1**: el título del bullet «Eventos de magnitud ≥ 4» se montaba sobre el número del KPI contiguo.
- **Vista 2**: los títulos de los tres bullet graph caían sobre el borde del gráfico de barras.
- **Vista 3**: una entrada «trace 6» en la leyenda, del gráfico por bandas.
- **Exportación**: el HTML incluía todo el código de las celdas.

**Causa**: Plotly dibuja el título de un indicador `bullet` a la izquierda de la barra, fuera de su celda. **Arreglo**: `bullet()` pone la etiqueta en una anotación centrada encima de la barra (sin título propio); el gráfico por bandas lleva `showlegend=False`; la exportación usa `--no-input`.

**Comprobación tras el arreglo**: nueva captura con la misma orden: sin solapes en las tres vistas, leyenda correcta, sin código. `tests/notebook/check_dashboard.py` sigue saliendo con 0 (4 KPI y 3, 2 y 2 gráficos) y el cuaderno versionado sigue sin salidas.

**Gráfico de ciclos por hora (vista 2), cambiado a petición de la autora el 2026-12-02**: las barras «esperadas» tapaban a las registradas cuando el equipo estuvo apagado. Ahora solo se pintan las consultas registradas por hora y lo esperado es una raya negra por hora, tomada de la columna `expected` de `pipeline-cycles-hourly` (una forma del gráfico, no una traza ni un cálculo). La captura posterior muestra las horas sin ingesta como ceros bajo la raya y la hora en curso rayada. `check_dashboard.py` sigue saliendo con 0 (vista 2: 4 KPI y 2 gráficos). Sin arreglar: la etiqueta del bullet de la vista 1 queda algo más alta que las de los demás KPI.
