# N13 · Copia de entrega contra la base en uso

Ejecutado por la autora el 2026-12-12 en su equipo (Windows 11, Git Bash), con el cuaderno en modo remoto (base en uso,
por el túnel `db-tunnel`). Anotado a partir de la salida de su terminal; se omiten los avisos del kernel.

## 1. Comprobador contra la base en uso (cuaderno aún llamado `03-entrega.ipynb`)

```text
$ MSYS_NO_PATHCONV=1 docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook \
    exec -T -e CHECK_FORBIDDEN_WORDS='…' jupyter python -I - < tests/notebook/check_delivery.py
Cuaderno ejecutado: 03-entrega.ipynb
  Cuadro autónomo: 8.3 MB; HTML de nbconvert: 8.8 MB
  Punto 6: carga válida (47778 eventos, 110 países); 5 gráficos con datos (…)
  Punto 7: 51950 filas = delivery-count; los 4 KPI de pandas = delivery-default-summary
  Punto 8 (equivalencia JS/pandas): no ejecutado (no hay node o aggregate_cli.js en este contenedor)
OK: todas las comprobaciones superadas
```

- Filas extraídas = `delivery-count`: **51 950**; terremotos con M ≥ 4 en el cuadro de mando: **47 778**, en 110 países.
- Los 4 KPI calculados con pandas coinciden con la consulta SQL `delivery-default-summary`.
- El punto 8 no corre en la imagen jupyter (no tiene Node); la equivalencia JS/pandas está probada en el modo instantánea (N5).

## 2. Exportación contra la base en uso

| Copia | Orden | Resultado |
|---|---|---|
| `03-entrega-20261212-0108` | `bash deploy/export-delivery.sh --remote` | correcta en 8 s; cuadro autónomo de 8,3 MB |
| `dashboard-20261212-0128` | la misma, tras el cambio de nombre (T046) | correcta en 8 s; cuadro autónomo de 8,3 MB |

La exportación solo escribe si pasan, dentro del contenedor, las comprobaciones de secretos: los valores reales de las
variables de la base, cualquier IPv4 literal y los recursos externos.

## 3. Publicación en el repositorio (enmienda 2.5.0)

```text
$ py deploy/publish_delivery.py
Copia 20261212-0128
  data/exports/dashboard-20261212-0128.ipynb -> notebooks/dashboard.ipynb (8.7 MB)
  data/exports/dashboard-20261212-0128.html -> notebook-html/dashboard.html (8.8 MB)
  data/exports/dashboard-cuadro-20261212-0128.html -> notebook-html/dashboard-cuadro.html (8.4 MB)
OK: publicada.
```

Revisión posterior (N17): 7 de 7 celdas de código con salidas, 0 errores, origen «modo remoto, por el túnel»; ningún
host, URL de conexión, contraseña, clave, ngrok ni dominio de Azure en los tres ficheros. Commit `057cb57`, PR #27.

## Cifras por defecto (noviembre de 2026, M ≥ 4)

1 118 terremotos frente a 1 321 en noviembre de 2025 (−15,4 %); 14 fuertes (M ≥ 6) frente a 9; magnitud máxima 7,4.
En 2025, el 78,4 % de los terremotos de M ≥ 4 ocurrió en el mar (sin país).

## Palabras prohibidas

`CHECK_FORBIDDEN_WORDS` se pasó con los marcadores de la guía tal cual (`<cuenta>,<máquina>,<ip>`), no con los valores
reales, y el `grep` manual buscó esos mismos marcadores. Por eso **no** se comprobó todavía que no aparezcan el nombre de la
cuenta de administración ni el de la máquina remota. Sí quedan cubiertos los valores reales de las variables de la base,
cualquier IPv4 literal y los dominios de Azure. Para cerrarlo, sin volver a exportar:

```bash
CHECK_FORBIDDEN_WORDS='nombre-real-de-la-cuenta,nombre-real-de-la-máquina,ip-real' py deploy/publish_delivery.py --check-only
```

**Repetición (2026-12-12)**: la autora volvió a ejecutar `publish_delivery.py --check-only` con los valores reales de la
cuenta, la máquina y la IP en `CHECK_FORBIDDEN_WORDS` (no se anotan aquí) sobre la copia publicada `20261212-0128`.
Resultado: `OK: comprobaciones superadas`. Ninguno de los tres ficheros publicados los contiene.

Resultado: **SUPERADO**.
