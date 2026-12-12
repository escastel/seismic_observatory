# Contrato: componente del cuadro de mando (`dashboard/delivery.py` y `dashboard/assets/`)

## Ficheros

| Fichero | Contenido |
|---|---|
| `dashboard/delivery.py` | `pack(events, reference_time, origin) -> dict` (sección 6 del modelo de datos), `periods(reference_time) -> list`, `default_filters(reference_time) -> dict`, `render(payload, *, standalone) -> str` (HTML), `make_engine(mode, snapshot_engine=None)` (R3). Importa SQLAlchemy solo dentro de `make_engine`. Sin acceso a red. |
| `dashboard/assets/delivery_aggregate.js` | Agregación pura, sin DOM: `aggregate(payload, filters) -> object` con las mismas claves y reglas que la función de pandas (modelo de datos, sección 5). Exporta con `module.exports` en Node y como `window.DeliveryAggregate` en el navegador. |
| `dashboard/assets/delivery.js` | Lateral de filtros, KPI, minigráficas y 5 gráficas con `Plotly.react`; escucha los filtros y redibuja todo. |
| `dashboard/assets/delivery.css` | Estilos con prefijo `dlv-`. |
| `dashboard/assets/world_outline.json` | Contorno de países (R2), generado por `dashboard/build_world_outline.py`. |

## `render(payload, standalone)`

- Devuelve un fragmento (`standalone=False`, para `IPython.display.HTML`) o un documento completo (`standalone=True`, con
  `<!DOCTYPE html>`, `<html lang="es">` y `<title>`).
- Incrusta en línea: plotly.js de `plotly.offline.get_plotlyjs()` (una vez), el CSS, los dos JS, el contorno y `payload` como
  `<script type="application/json" id="dlv-data-<uid>">`. Ningún `src` ni `href` externo; ninguna petición de red al abrirlo.
- `uid` aleatorio por llamada para que dos salidas en el mismo cuaderno no choquen.
- El texto que procede de los datos (`place`, nombres de país) se inserta como texto, nunca como HTML.

## Estructura visible (mockup de Fenómeno)

1. **Lateral izquierdo** «Filtros»: Periodo (UTC) · Magnitud desde / hasta · País o mar · «Quitar filtros». Al pie, el origen:
   «Datos: base del observatorio, consultada el …» o «Datos: instantánea pública del …», y «Fuente: USGS · Natural Earth».
2. **Título**: «Terremotos de magnitud ≥ X · <periodo>». **Declaración**: periodo UTC · N eventos · comparados con <referencia> ·
   filtros · unidad · sin valor; y «El periodo reciente puede estar incompleto. Datos descriptivos: no es una predicción ni una
   evaluación de riesgo».
3. **KPI** (4): Terremotos · Fuertes (M ≥ 6) · Magnitud máxima · En el mar (sin país). Cada uno: valor grande, variación con flecha y
   valor del año anterior, minigráfica (azul el periodo, gris el año anterior; M ≥ 6 acumulado en naranja).
4. **Centro**: «Dónde: cada terremoto en el mapa» (puntos azules, M ≥ 6 en naranja, tamaño por magnitud; tooltip: lugar, fecha y hora
   UTC, magnitud, profundidad o ND) · «Cuándo: terremotos por día» (línea azul frente a gris, etiqueta directa en el máximo).
5. **Detalle**: «Países con más terremotos» (8 primeros por valor, barras horizontales desde 0, año anterior en gris debajo; texto
   «Además, N en el mar») · «Magnitud (histograma)» (tramos de 0,5; año anterior como línea escalonada gris) · «Profundidad» (tres
   bandas, barras desde 0, año anterior en gris).

Sin vacíos: con 0 eventos, KPI a 0 / ND y cada gráfica muestra «Sin eventos con estos filtros».

## Reglas de agregación (iguales en pandas y JS)

Las de la sección 5 del modelo de datos y R5 de la investigación. Variaciones: `pct = (current − previous) / previous × 100`,
ND si `previous = 0`; `abs = current − previous`, ND si alguno es ND; `pp = current − previous` en puntos, ND si alguno es ND.
Redondeo solo al mostrar (formato español: coma decimal y punto de miles).

## Comprobables

- `aggregate.js` en Node con la carga y 6 combinaciones da exactamente los mismos recuentos que pandas, y valores reales con
  diferencia ≤ 1e-9.
- El documento autónomo no contiene `src="http`, `href="http` (salvo enlaces de texto a USGS y Natural Earth, que no cargan nada) ni
  `@import`.
