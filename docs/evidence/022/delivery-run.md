# Cuaderno de entrega ejecutado con la spec 022

Ejecución de `notebooks/dashboard.ipynb` contra la base en uso, lanzada por la autora a través del túnel `db-tunnel` y del
contenedor `jupyter`. Las cifras salen de las salidas guardadas en el propio cuaderno. Este fichero no incluye datos de
conexión, nombres de máquina ni direcciones.

## Contexto

Desde la spec 022, el cuaderno abre en «Últimos 30 días». La primera versión de la spec seguía comparando los KPI de pandas
de ese periodo con `delivery-default-summary`, que cubre el último mes completo, y la ejecución contra la base se paraba
con `RuntimeError`. Se corrigió en el PR #34 (celdas 10, 11 y 14 del cuaderno y punto 7 de
`tests/notebook/check_delivery.py`). Antes del merge se verificó en modo instantánea con `data/snapshots/20261213-0630`,
sin red ni variables de base, y todas las comprobaciones salieron bien.

## Ejecución

| Paso | Resultado |
|---|---|
| Exportación (`deploy/export-delivery.sh --remote`) | Marca `20261213-2351`: cuaderno, HTML y cuadro de mando autónomo |
| Publicación (`deploy/publish_delivery.py`) | Copiada a `notebooks/dashboard.ipynb`, `notebook-html/dashboard.html` y `notebook-html/dashboard-cuadro.html` (PR #35) |
| Origen de los datos | «modo remoto, por el túnel» |
| Hora de referencia | 2026-12-13 23:51 UTC |
| Terremotos extraídos desde 2024 | 52.366, igual que el recuento en SQL; 37.533 sin país |
| Coordenadas del JSON frente a las columnas | 0 diferencias |
| Solo lectura | Superada (la base rechazó la escritura por falta de privilegios) |
| Contraste pandas/SQL (`delivery-default-summary`) | Los 4 KPI y sus referencias coinciden, en noviembre de 2026 |
| Celdas de código | 7, todas con salida y sin errores |

## Periodo de apertura

«Últimos 30 días (hasta el 12 dic)», comparado con las mismas fechas de 2025; magnitud 4,0 o más; todo el mundo.

| KPI | Periodo | Año anterior |
|---|---|---|
| Terremotos M ≥ 4 | 967 | 1.241 (−22,1 %) |
| Fuertes (M ≥ 6) | 12 | 7 |
| Magnitud máxima | 7,4 | — |

El cuadro de mando incrustado (salida de la celda 12) y `notebook-html/dashboard-cuadro.html` muestran ese mismo periodo.

Resultado: **SUPERADO**.
