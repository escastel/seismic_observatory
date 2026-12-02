- Observado (UTC): 2026-12-02T22:45:13Z
- Rama y commit: 018-colab-streamlit-dashboard @ 30ccf8a (más cambios sin commit)

# S15 · Revisión de lo versionado y de lo que se publicaría (T026, primera pasada)

Hecha **antes de cualquier push o release**. Los valores reales de `DB_READER_PASSWORD` y `JUPYTER_TOKEN` se leen del entorno del contenedor `jupyter` y **no se imprimen**.

| Búsqueda | Alcance | Resultado |
|----------|---------|-----------|
| Valor de `DB_READER_PASSWORD` y de `JUPYTER_TOKEN` | 67 ficheros (diff de la rama frente a `main`, cambios sin commit y ficheros nuevos; sin PNG) | **0 coincidencias** |
| Mismos valores en el historial de Git | `git log -p --all -S<valor>` | **0** |
| Direcciones IPv4 (salvo pines de versión, `127.0.0.1` y `0.0.0.0`) | los mismos 67 ficheros | **ninguna** |
| Archivo de la instantánea y su manifiesto (7 entradas, 22:35) | contenido de cada entrada | contraseña 0, token 0, IPv4 0, campos prohibidos (`payload`, `raw_text`, `request_url`, `request_params`, `error_detail`) ninguno |
| `.env`, copias (`*.bak`, `*.orig`), claves | ficheros nuevos y modificados | ninguno |
| `data/snapshots/` | `git check-ignore` | ignorada; ningún fichero suyo versionado |
| Apuntes del curso, exportaciones HTML, salidas de cuaderno | ficheros nuevos y modificados | ninguno; el cuaderno 02 está sin salidas; `data/exports/` queda fuera (`data/*`) |
| `DB_TUNNEL_HOST` | — | sin valor en el entorno del contenedor: no aplica |

**No comprobado todavía**: el **nombre de la cuenta de administración** de la máquina remota (no se escribe en ningún fichero; hay que pasarlo en la línea de órdenes con `CHECK_FORBIDDEN_WORDS`). Se repite junto con la segunda pasada del árbol completo (T041).

## Segunda pasada (T041, 2026-12-02T23:38:25Z)

Sobre el árbol completo antes del commit final: 80 ficheros (diff de la rama frente a `main`, cambios sin commit y ficheros nuevos; sin PNG). **0 coincidencias** del valor de `DB_READER_PASSWORD` y de `JUPYTER_TOKEN`; ningún `.env`, `*.bak` ni `*.orig`; **2 coincidencias de formato de IPv4, ambas falsos positivos**: la versión del kernel (`6.18.58.1`) en la cabecera de `dashboard-benchmark.md/.json`. Sigue **sin comprobar** el nombre de la cuenta de administración (hay que pasarlo con `CHECK_FORBIDDEN_WORDS`).
