# Exposición de puertos en los dos modos (Y1 e Y2, spec 016)

- Observado (UTC): 2026-12-02T21:49:16Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB
- Orden: `bash tests/startup/check_exposure.sh`

Se consulta la configuración efectiva de Compose (`config --format json`), canalizada a un
filtro que solo deja pasar servicio, perfiles, puertos y dependencias. La salida en crudo
no se muestra ni se guarda porque contiene las contraseñas de `.env`.

De cada modo se miran dos vistas, porque `docker compose config` **omite** los servicios
cuyo perfil no está activo: la vista **por omisión** es lo que arranca `docker compose up`,
y la vista **con todos los perfiles** sirve para inspeccionar los servicios con perfil.

## Modo local por omisión

`docker compose -f compose.yaml config`

| Servicio | Perfiles | Puertos publicados | Depende de |
|---|---|---|---|
| api | - | 127.0.0.1:8000->8000 | postgres |
| consumer | - | - | kafka,postgres |
| kafka | - | - | - |
| postgres | - | - | - |
| producer | - | - | kafka,postgres |

## Modo local con todos los perfiles

`docker compose -f compose.yaml --profile tools --profile notebook --profile tunnel --profile local-db config`

| Servicio | Perfiles | Puertos publicados | Depende de |
|---|---|---|---|
| api | - | 127.0.0.1:8000->8000 | postgres |
| catalog-loader | tools | - | kafka,postgres |
| consumer | - | - | kafka,postgres |
| db-migrate | tools | - | postgres |
| jupyter | notebook | 127.0.0.1:8888->8888 | postgres |
| kafka | - | - | - |
| postgres | - | - | - |
| producer | - | - | kafka,postgres |
| quality-reprocess | tools | - | postgres |
| replay | tools | - | kafka,postgres |
| tunnel | tunnel | - | api |

## Modo remoto por omisión

`docker compose -f compose.yaml -f compose.remote-db.yaml config`

| Servicio | Perfiles | Puertos publicados | Depende de |
|---|---|---|---|
| api | - | 127.0.0.1:8000->8000 | db-tunnel |
| consumer | - | - | db-tunnel,kafka |
| db-tunnel | - | - | - |
| kafka | - | - | - |
| producer | - | - | db-tunnel,kafka |

## Modo remoto con todos los perfiles

`docker compose -f compose.yaml -f compose.remote-db.yaml --profile tools --profile notebook --profile tunnel --profile local-db config`

| Servicio | Perfiles | Puertos publicados | Depende de |
|---|---|---|---|
| api | - | 127.0.0.1:8000->8000 | db-tunnel |
| catalog-loader | tools | - | db-tunnel,kafka |
| consumer | - | - | db-tunnel,kafka |
| db-migrate | tools | - | db-tunnel |
| db-tunnel | - | - | - |
| jupyter | notebook | 127.0.0.1:8888->8888 | db-tunnel |
| kafka | - | - | - |
| postgres | local-db | - | - |
| producer | - | - | db-tunnel,kafka |
| quality-reprocess | tools | - | db-tunnel |
| replay | tools | - | db-tunnel,kafka |
| tunnel | tunnel | - | api |

## Comprobaciones

| Comprobación | Resultado |
|---|---|
| (a) Ningún servicio publica el 5432, en ninguno de los dos modos ni con todos los perfiles activos | SUPERADA |
| (b) En modo remoto db-tunnel arranca por omisión y no publica ningún puerto | SUPERADA |
| (c1) En modo remoto postgres no está en la configuración efectiva: no lo arranca nadie | SUPERADA |
| (c2) En modo remoto postgres queda declarado con el perfil local-db | SUPERADA |
| (c3) En modo remoto ningún servicio declara depender de postgres | SUPERADA |
| (d) En modo local postgres arranca, no tiene perfil y los servicios siguen dependiendo de él | SUPERADA |
| (e) jupyter publica solo 127.0.0.1:8888, tiene perfil notebook y no arranca sin pedirlo | SUPERADA |
| (f) La API sigue publicando solo 127.0.0.1:8000 (ambos modos) | SUPERADA |
| (g) El modo local sigue arrancando exactamente los cinco servicios obligatorios | SUPERADA |

Resultado: SUPERADA. Las 9 comprobaciones pasan.
