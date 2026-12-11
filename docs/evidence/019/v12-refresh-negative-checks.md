# V12 · Comprobaciones negativas de la tarea (2026-12-11, modo local)

```text
bash tests/daily/run_refresh_checks.sh   # 94 s
OK   1. Ejecución normal en simulación: salida 0 y pasos ok (22s)
OK   2. Ningún valor de .env aparece en los registros
OK   3. Con el consumidor parado: salida 11 y 0 publicaciones
OK   4. Instantánea dañada: salida 41 y 0 publicaciones
OK   5. Dos ejecuciones a la vez: la segunda sale con 10
OK   6. USGS inalcanzable: catálogo fallido, publicación simulada, salida 2
Todas las comprobaciones han pasado.
```

Mensaje que ve la usuaria con el consumidor parado:

```text
[preflight] El servicio consumer no está sano. Arranca el stack con: docker compose up -d (o, en modo remoto, docker compose -f compose.yaml -f compose.remote-db.yaml up -d).
--- Resumen ---
preflight: failed · catalog … prune: skipped · modo de base: local · exit_code: 11
```

El script vuelve a arrancar el consumidor al terminar (sano tras la prueba). **Superado.**
