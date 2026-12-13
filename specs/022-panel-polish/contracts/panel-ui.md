# Contrato de interfaz: cambios del panel respecto a la spec 021

Solo lo que cambia; el resto sigue el contrato `specs/021-streamlit-pages/contracts/panel-ui.md`.

## Lateral (todas las páginas)

- ≥ 1025 px: sin control para plegar el lateral (`stSidebarCollapseButton` oculto).
- < 1025 px con el lateral plegado: botón `stExpandSidebarButton` con fondo blanco, borde y sombra; el contenido empieza
  por debajo (relleno superior reservado solo cuando el botón existe).
- Periodo: la lista empieza por «Últimos 30 días (hasta el D mes)», que es el valor inicial.
- «Calidad del dato» y «Tubería»: magnitud y país no se ven; una única nota: «Magnitud y país solo se aplican en
  «Fenómeno»; se conservan al volver.». Los valores se conservan.

## Cabecera común

- > 640 px: título, leyenda, declaración y objetivo visibles, como en la 021.
- ≤ 640 px: título, leyenda y una línea corta visible (periodo · filtros · «El periodo reciente puede estar incompleto.»); declaración completa y objetivo dentro de un desplegable «Qué muestra y cómo se calcula», cerrado.
- «Calidad del dato» y «Tubería»: la declaración dice las fechas del periodo anterior con el que se compara (p. ej., «periodo anterior: 14 oct – 12 nov 2026»).

## Tarjeta KPI

- Minigráfica de 46 px con margen; etiqueta del paso en su propia línea; nunca cruza la línea de cambio.
- Con menos de 5 puntos con valor: sin minigráfica, hueco de la misma altura.

## «Fenómeno»

- Rótulo de la referencia: `period.ref_label` (p. ej., «mismas fechas de 2025»).
- Mapa: proporción 1:1 en grados, todos los eventos en la vista inicial, zoom con rueda, arrastre para desplazar, botón
  único «restablecer vista», leyenda de tamaño (M 4, M 5, M 6+) y «naranja = M ≥ 6». Detalle: lugar, fecha y hora UTC,
  magnitud y profundidad.
- Barras de países y profundidad sin cifras superpuestas (14 px).
- Gráfica diaria: «0» y la primera fecha separados. Histograma: sin «0» sobre barras vacías; la línea gris no tapa las
  barras.

## «Calidad del dato»

- KPI «Profundidad negativa (feed, periodo)»; fila de la tabla de perfil bajo el subtítulo «toda la instantánea».

## «Tubería»

- Caja PostgreSQL: «N eventos cargados en la base en <periodo>, incluida la carga histórica · …» y una frase bajo el
  diagrama: por qué no coincide con los terremotos de «Fenómeno» (cuenta cargas en la base, no terremotos ocurridos en
  el periodo, e incluye cualquier magnitud que la base guarde).
- Gráfica de consultas: sin título de eje superpuesto; leyenda Correctas → Fallidas; espacio antes del bloque siguiente.
- Párrafo explicativo con espacio inferior antes de la gráfica.

## Carga

- Mensaje mientras se descarga la instantánea: «Preparando el panel: descargando y comprobando la instantánea de datos
  (puede tardar hasta un minuto la primera vez)…». Nunca un error ni una traza durante la carga.
