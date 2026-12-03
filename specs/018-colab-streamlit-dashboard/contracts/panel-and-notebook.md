# Contrato: el panel interactivo y el cuaderno con dos orígenes

Qué ve y qué puede hacer quien use el panel (Streamlit) o abra el cuaderno en Colab. Las reglas de diseño de la 017 se mantienen ([contracts/dashboard-notebook.md](../../017-notebook-dashboard/contracts/dashboard-notebook.md)): ≤ 4 KPI y ≤ 3 gráficos por vista, barras y bullet graph, nunca tarta ni velocímetro, color solo con significado, línea de declaración arriba a la izquierda.

---

## A. El panel

### Estructura

```text
┌────────────────────────────────────────────────────────────────────────┐
│ Observatorio Sísmico: cuadro de mando                                   │
│ Datos de una instantánea del 2026-12-02 21:11 UTC (hace 0 días); no son │  ← aviso fijo de origen
│ los de la base en vivo. [aviso destacado si tiene más de 7 días]        │
├───────────────┬──────────────┬──────────────┐
│ Fenómeno      │ Tubería      │ Fuente       │  ← pestañas (una vista por pantalla)
└───────────────┴──────────────┴──────────────┘
```

| Pestaña | Contenido | Filtros |
|---------|-----------|---------|
| **Fenómeno** | Fila de controles → línea de declaración → fila de KPI → gráficos. Es la única afectada por los filtros | Los de abajo |
| **Tubería** | Las métricas, objetivos y estados de la 017, **evaluadas en la hora de la instantánea**. La línea de declaración lo dice («estado de la tubería el 2026-12-02 21:11 UTC, no ahora») | Ninguno; declara que los filtros del fenómeno no la afectan |
| **Fuente** | Las líneas base de la 017, sin estado | Ninguno; ídem |

### Controles de la vista del fenómeno (encima de la vista que afectan)

| Control | Tipo | Valores |
|---------|------|---------|
| Ventana | Selección única | 24 horas · 7 días · 30 días |
| Magnitud mínima | Selección única | Todas · ≥ 2,5 · ≥ 4 |
| País | Lista | Todos · Sin país asignado · los de `filter-countries` por número de eventos |
| Control temporal | Deslizador de posiciones | Finales de ventana posibles (data-model, sección 4); por omisión, el más reciente |
| Quitar filtros | Botón | Quita país, selección de ventana e intervalo de magnitud (los filtros activos se muestran siempre como etiquetas) |

Mientras haya un filtro activo, la **línea de declaración** lo dice (periodo, filtros activos, unidad, registros sin valor).

### Vista del fenómeno

| Elemento | Qué muestra | Clic |
|----------|-------------|------|
| KPI «Eventos del periodo» | `phenomenon-summary.events` | — |
| KPI de comparación | bullet graph de M ≥ 4 frente a la media diaria de 2025 con la marca de referencia; texto con `ratio_display` | — |
| KPI «Magnitud máxima» | `max_magnitude_display` | — |
| KPI «Sin país asignado» | `no_country_pct` y `no_country` | — |
| Gráfico 1 | Eventos por ventana: 24 barras horarias (ventana de 24 h) o una barra por día (7 y 30 días) | **Sí**: fija o quita la selección de esa hora o día |
| Gráfico 2 | Eventos por país (los 10 primeros, «Otros países» y «Sin país asignado»), barras horizontales ordenadas | **Sí**: fija o quita el país. «Otros países» no es seleccionable y lo explica |
| Gráfico 3 | Distribución de magnitudes en intervalos de 0,5, con «Sin magnitud: N» anotado | **Sí**: fija o quita el intervalo |

**Resalte**: con una selección activa, la barra elegida se mantiene y las demás se atenúan (gris más claro). **Cobertura**: los días sin cobertura completa para la magnitud mínima activa (`phenomenon-coverage`) se dibujan **rayados** y bajo la línea de declaración aparece «N de M días de la ventana sin cobertura completa de magnitudes < 4 (o M ≥ 4): sus recuentos subestiman lo ocurrido». Nunca se presenta como una caída de actividad.

**Aviso fijo** bajo la línea de declaración (principio VII), el mismo texto que el cuaderno: «El periodo reciente puede estar incompleto: USGS añade y revisa eventos durante horas y el feed solo se ingiere con el equipo encendido. Son datos descriptivos: no son una predicción ni una evaluación de riesgo.»

### Comparación con 2025 (textos)

| Situación | Texto del KPI |
|-----------|---------------|
| Normal | `ratio_display` veces la media diaria de 2025 (M ≥ 4, mismos filtros) |
| Media de 2025 = 0 con esos filtros (por ejemplo, un intervalo por debajo de 4) | `ND` y «El histórico de 2025 solo contiene eventos de M ≥ 4» |
| Hay una selección de ventana (una hora o un día) | `no disponible` y «La comparación es de periodos completos» |
| Magnitud mínima menor de 4 | Sin cambio: el KPI conserva su umbral de M ≥ 4 y lo dice en su nota |

### Estados y errores

| Estado | Qué ve el usuario |
|--------|-------------------|
| Primera carga (≈ 5 s) | «Cargando la instantánea…» |
| Instantánea más reciente en el release | Recarga sola en ≤ 15 min; no interrumpe la interacción |
| Fallo de descarga, huella o versión (tabla de verificación del contrato de la instantánea) | El mensaje en español de esa tabla, sin ningún dato técnico, y las pestañas no se muestran |
| Cualquier otra excepción | Un mensaje genérico («No se ha podido mostrar el cuadro de mando») **sin traza**: la configuración desactiva el detalle de errores del cliente |
| Instantánea de más de 7 días | Aviso destacado bajo el aviso de origen; el panel funciona |

### Lo que el panel nunca muestra (FR-015, FR-020)

Código de las celdas, consultas SQL, nombres de tablas, rutas de servidor, trazas de error, ni entrada de texto libre, subida de ficheros o selección de otras fuentes de datos.

### Reproducción automática (opcional)

Un botón que avanza el control temporal una posición por paso. Solo se incluye si cada paso tarda menos de 1 s en el despliegue (SC-012); si no, se quita y se documenta la medición. Se detiene al llegar al final o con cualquier otra interacción.

---

## B. El cuaderno con dos orígenes

`notebooks/02-dashboard.ipynb` sigue siendo **un solo cuaderno**. Cambia el principio: una celda de origen nueva, y la celda de conexión de la 017 pasa a ser una de las dos ramas.

| Orden | Celda | Contenido |
|-------|-------|-----------|
| 1 | Markdown | La introducción de la 017 más un apartado «Cómo ejecutarlo»: **en Colab** (con la insignia «Abrir en Colab», que enlaza al cuaderno en GitHub) o **contra la base del proyecto** |
| 2 | Código | **Origen de los datos.** Si hay `DB_HOST`, `POSTGRES_DB` y `DB_READER_PASSWORD`: modo **base** (la celda de conexión de la 017, sin cambios). Si no: modo **instantánea**: comprueba Python 3.10-3.12, clona `--depth 1` la etiqueta fija del repositorio, instala las dependencias fijadas, descarga y verifica la instantánea, arranca el motor y pasa la autocomprobación. Imprime el origen («modo instantánea del 2026-12-02 21:11 UTC», o «remoto»/«local» como la 017), **nunca** direcciones ni secretos. Admite `DASHBOARD_REPO_PATH` (usar un repositorio local en vez de clonar) y `DASHBOARD_SKIP_INSTALL=1` (no instalar), para ejecutarlo sin red |
| 3 | Código | `run(name)` y `one(name)`: idénticos en los dos modos (en modo instantánea ejecutan en el motor con la hora de referencia). Las celdas de las vistas **no cambian** |
| 4 | Código | Plantilla visual y `show()`: ahora se importan de `dashboard.figures` |
| 5 a 10 | Vistas 1, 2 y 3 | Las de la 017 con una frase más en la línea de declaración: la hora de referencia y que es una instantánea, en modo instantánea |
| 11 | Markdown | Exportación a HTML (sin cambios) |

- El cuaderno **no usa** parámetros (sus vistas son las de la 017) ni `ipywidgets`.
- El cuaderno se sigue versionando **sin salidas**.
- **Tiempo previsto** en Colab: instalación y descarga más autocomprobación de unos 60 s la primera vez; el cuaderno se ejecuta de principio a fin en menos de 10 minutos incluyendo la instalación (SC-001).
- **Requisito de Colab**: una cuenta de Google de quien lo ejecuta (no del proyecto) y acceso a Internet para clonar, instalar y descargar.
- **Si algo falla** (Python no soportado, sin red, huella, versión): se detiene con el mensaje de la tabla de verificación y no dibuja ninguna vista.

### Comprobación automática del cuaderno en modo instantánea

`tests/notebook/check_dashboard.py` se amplía con `CHECK_ORIGIN=snapshot`: se ejecuta dentro de un **contenedor Linux limpio** (sin variables de la base ni red al proyecto; la instantánea llega por `DASHBOARD_SNAPSHOT_BASE_URL=file://...`) y comprueba lo de la 017 (tipos de traza, ≤ 4 KPI y ≤ 3 gráficos, ausencia de secretos y direcciones, sin scripts externos en la exportación) y, además: que el cuaderno **no usó** ninguna variable de la base, y que las cifras de sus vistas coinciden con las que da el modo base para la misma hora de referencia.
