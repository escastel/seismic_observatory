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
- **Pendiente de la usuaria**: abrir el HTML en el navegador **con la red desactivada** y confirmar a ojo que se ven las tres vistas. En este equipo no hay ningún renderizador de imágenes disponible para la sesión, así que esa comprobación visual no la puede hacer el agente.
