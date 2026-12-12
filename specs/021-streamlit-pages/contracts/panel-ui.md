# Contrato: páginas, lateral y composición del panel

## Rutas

«Fenómeno» en `/` (por defecto), «Calidad del dato» en `/calidad`, «Tubería» en `/tuberia` (`url_path` de `st.Page`).

## Lateral (todas las páginas)

De arriba abajo: «Observatorio Sísmico» · navegación (Fenómeno, Calidad del dato, Tubería; la activa resaltada) · separador
· «Filtros» · «Periodo (UTC)» (desplegable con los periodos de `delivery.periods()`, etiquetas «noviembre de 2026», «2025»,
«2026 hasta el 11 dic») · «Magnitud» (deslizador doble 4,0–9,0, paso 0,5) · «País o mar» (desplegable: «Todo el mundo», «En el
mar (sin país)» y los países por nombre) · «Quitar filtros» · pie: «Datos: instantánea del <fecha y hora UTC de referencia>.
Fuente: USGS · Natural Earth.». En las páginas donde un filtro no aplica, el filtro se deshabilita y debajo aparece «No
aplica en esta página».

## Cabecera común

Título grande a la izquierda, leyenda de colores a la derecha («■ <periodo actual>  ■ <referencia>»), y debajo la línea de
declaración en gris. Aviso amarillo bajo la cabecera si la instantánea tiene más de 7 días: «Los datos son del <fecha>: han
pasado más de 7 días y las cifras pueden estar desfasadas.»

## «Fenómeno» (default)

- Título: «Terremotos de magnitud ≥ <mag_lo> · <periodo>» (y «en <país>» / «en el mar» si hay filtro de área).
- Declaración: «<inicio>–<fin> (UTC) · <N> eventos · comparados con <referencia> · <filtros> · sin profundidad: <n>. El periodo
  reciente puede estar incompleto; no es una predicción ni una evaluación de riesgo.»
- Objetivo (FR-005), una línea pequeña bajo la declaración: «Para el público general: cuántos terremotos hubo, dónde, cuándo,
  de qué tamaño y a qué profundidad, frente al mismo periodo del año anterior.»
- Fila 1 (4 KPI): Terremotos · Fuertes (M ≥ 6) [cifra en naranja] · Magnitud máxima · En el mar (sin país). Cada uno: cifra,
  «▲/▼ variación · <valor> en <referencia>» (o «ND»), minigráfica (diaria; acumulada para M ≥ 6) con la referencia en gris y
  una etiqueta «por día» / «acumulado».
- Fila 2: «Dónde: un punto por terremoto» (mapa, ~60 %) | «Cuándo: terremotos por día» (línea, ~40 %), con etiqueta directa
  del máximo. Nota bajo el mapa: «En el mar (sin país): <n> eventos, <x> % del total».
- Fila 3: «Países con más terremotos» (barras horizontales, actual y referencia, etiqueta directa, nota «Además, <n> en el
  mar») | «Magnitud (histograma)» (barras actuales, escalera gris de referencia) | «Profundidad» (barras horizontales por
  banda con referencia, nota «Superficiales (< 70 km): los que más se sienten»).
- Gráfico vacío: «Sin eventos con estos filtros».

## «Calidad del dato»

- Título: «Calidad del dato · <periodo>». Declaración: «<N> eventos y <V> versiones en la instantánea · se analiza antes de
  limpiar: tipos, ausentes, rangos y duplicados · filtro: periodo · unidades: eventos y % · sin magnitud: <n>, sin profundidad: <n>.
  El periodo reciente puede estar incompleto». Subtítulos del perfil y de «10 km según la magnitud»: «toda la instantánea».
- Fila 1 (4 KPI): Profundidad = 10 km (M ≥ 4) [% y pp frente al año anterior] · Eventos revisados (feed) [% frente al periodo
  anterior] · Profundidad negativa (feed) [recuento] · En cuarentena [recuento]; cada uno con su minigráfica y la referencia
  escrita.
- Fila 2: «Profundidad de 10 km por semana (M ≥ 4)» (línea, año del periodo frente al anterior, etiqueta de la última semana)
  | «Tipos de magnitud (M ≥ 4, %)» (barras agrupadas actual/referencia, ordenadas por valor actual, etiquetas directas).
- Fila 3: «Perfil de calidad antes de limpiar» (tabla: Campo, Tipo, Ausentes, Rango observado, Anomalías, Decisión; ausentes
  > 0 en naranja) | «10 km según la magnitud» (barras por banda, % con etiqueta).
- Pie: «Hallazgo: …» en naranja, con cifras calculadas (p. ej. negativas sin marca y días incompletos del periodo).
- Decisiones fijas: event_id «Última versión»; event_time «Fecha UTC; día y mes»; magnitude «Se conservan; sin magnitud = ND»;
  mag_type «Se muestran tal cual»; depth_km «Se conservan y se marcan; 3 bandas»; lat/lon «Para el mapa»; country_id «En el mar
  (sin país)».

## «Tubería»

- Título: «Tubería de datos · <periodo>». Declaración: «Cómo llegan los datos al panel · datos de la instantánea del <fecha>
  · filtro: periodo · unidades: consultas, % y ms · sin duración: <n>. El periodo reciente puede estar incompleto».
  En el diagrama, las versiones son el total de la instantánea («sin fecha propia»).
- Fila 1 (4 KPI): Consultas a USGS · Correctas (%) · Duración media (ms; suma de duraciones entre consultas) · Con reintento; con referencia «periodo
  anterior» o ND.
- Fila 2: diagrama de 6 cajas con flechas (USGS → Kafka → Consumidor → PostgreSQL → Instantánea → Panel) y la cifra o el texto
  «no disponible sin conexión a la base» bajo cada caja; frase de 1 línea por caja.
- Fila 3: «Consultas a USGS por día» (barras: correctas en azul, fallidas en naranja, desde cero) | «Frescura» (referencia,
  generación, antigüedad, «se publica una vez al día»).
- Sin registros en el periodo: «El registro de consultas empieza el 15 nov 2026; este periodo no tiene consultas registradas».

## Medidas de composición

| Ancho | Fenómeno | Calidad | Tubería |
|---|---|---|---|
| ≥ 1281 px | 3 filas como arriba; a 1920×1080 sin desplazamiento vertical | 3 filas; la tabla puede quedar bajo el pliegue | 3 filas |
| 641–1280 px | KPI 2 × 2; filas 2 y 3 en dos columnas o apiladas, sin desplazamiento horizontal | ídem | ídem |
| ≤ 640 px | una columna en orden de lectura; lateral plegado | ídem | ídem |

Letra: título ≥ 2,2 rem; cifra de KPI ≥ 2,6 rem; títulos de gráfico ≥ 1,3 rem; texto y ejes ≥ 1 rem (≥ 14 px en móvil).
