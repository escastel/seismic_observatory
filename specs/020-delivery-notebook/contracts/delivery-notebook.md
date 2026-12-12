# Contrato: `notebooks/03-entrega.ipynb`, comprobador y exportación

Sustituye a `specs/017-notebook-dashboard/contracts/dashboard-notebook.md` y a la parte de cuaderno de la 018 (que quedan como
historia).

## Celdas (etiquetas de metadatos entre corchetes)

| Fase | Celdas | Contenido |
|---|---|---|
| — | MD `[intro]` | Título, insignia de Colab (`dashboard-colab-3`), cómo ejecutarlo en los dos modos, aviso (descriptivo, no predicción ni riesgo) |
| 0 | MD `[phase-0]` | Objetivo, audiencia (divulgación), preguntas que responde y por qué esos KPI |
| — | código `[setup]` | Elige modo; en instantánea clona la etiqueta, instala, descarga y verifica la instantánea v2 y arranca el motor; avisa si tiene más de 7 días |
| 1 | MD `[phase-1]` + código `[extract]` | Explicación (SQLAlchemy, variables de entorno, columnas, LEFT JOIN, coordenadas del JSON); muestra el SQL que se ejecuta; extrae `events_raw`; comprueba recuento y coordenadas; comprobación de solo lectura (base); `engine.dispose()` |
| 2 | MD `[phase-2]` + código `[profile]`, `[clean]`, `[aggregate]` | Perfil antes de limpiar; decisiones justificadas; preparación; antes y después; `aggregate()` y sus tablas del periodo por defecto; contraste con `delivery-default-summary` |
| 3 | MD `[phase-3]` + código `[dashboard]` | Decisiones de diseño (Z, paleta, por qué cada gráfico, por qué sin sectores, filtros); muestra el componente; si `DELIVERY_EXPORT_DIR` existe, escribe también el HTML autónomo |
| 4 | código `[conclusions]` | Al menos 3 conclusiones en Markdown generado con las cifras de `aggregate()` (periodo por defecto y año 2025 frente a 2024), con la advertencia de periodo incompleto y de que no son predicción |

El cuaderno no imprime nunca `DB_HOST`, el usuario, la contraseña, el token ni el URL de conexión; en modo base solo dice «modo
local» (`DB_HOST=postgres`), «modo remoto, por el túnel» (`DB_HOST=db-tunnel`) o «modo personalizado».

## Variables de entorno

| Variable | Uso |
|---|---|
| `DB_HOST`, `DB_PORT`, `POSTGRES_DB`, `DB_READER_PASSWORD` | Presentes las cuatro (`DB_PORT` por defecto 5432) → modo base |
| `DASHBOARD_REPO_PATH`, `DASHBOARD_SKIP_INSTALL`, `DASHBOARD_SNAPSHOT_BASE_URL` | Pruebas del modo instantánea (como en la 018) |
| `DELIVERY_EXPORT_DIR` | Carpeta donde escribir el HTML autónomo (la usa `deploy/export-delivery.sh`) |

## Comprobador `tests/notebook/check_delivery.py`

Se ejecuta con `python -I -` (como el de la 017). Sale con 0 solo si todo pasa:

1. El fichero versionado no tiene salidas ni `execution_count`.
2. La ejecución en memoria termina sin ninguna salida de error (tiempo máximo 600 s por celda).
3. Están todas las etiquetas de la tabla anterior, en ese orden.
4. Ninguna salida ni el HTML exportado contienen `DB_READER_PASSWORD`, `JUPYTER_TOKEN`, `DB_HOST` si no es `postgres` ni
   `db-tunnel`, una dirección IPv4 literal (se ignora el bloque de plotly.js) ni ninguna palabra de `CHECK_FORBIDDEN_WORDS`.
5. El HTML no tiene `<script src="http…">` ni `<link href="http…">`.
6. La carga del componente es válida (modelo de datos, sección 6) y las figuras que dibuja son entre 5 y 7, sin trazas `pie`,
   `scatter3d`, `surface`, `mesh3d`; los ejes de las barras tienen `rangemode: "tozero"` o rango que empieza en 0.
7. Filas extraídas = `delivery-count.events`; pandas = `delivery-default-summary`.
8. Equivalencia JS/pandas en el periodo por defecto y en 6 combinaciones (otro mes, el año 2025, «2026 hasta la fecha», rango 6,0–9,0,
   un país, el mar, y una combinación sin eventos). Si no hay `node`, este punto se informa como «no ejecutado» y el comprobador sale
   con 0 solo si `CHECK_REQUIRE_NODE` no vale 1.
9. Con `CHECK_ORIGIN=snapshot`: ninguna variable de la base presente y el cuaderno declara el origen «instantánea».

## Exportación `deploy/export-delivery.sh [--remote]`

Ejecuta el cuaderno en el contenedor `jupyter` (con `-f compose.remote-db.yaml` si se pasa `--remote`), aplica los puntos 2, 4 y 5,
y solo si pasan deja en `data/exports/` los tres ficheros de la sección 7 del modelo de datos. Salida: las tres rutas. Códigos: 0
correcto; 1 la ejecución falló; 2 apareció un secreto o un recurso externo (no se escribe nada); 3 el contenedor no está en marcha.
