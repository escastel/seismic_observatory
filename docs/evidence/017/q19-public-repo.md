- Observado (UTC): 2026-12-01T11:57:46Z
- Rama y commit: 017-notebook-dashboard @ 5bf1b1a (con cambios sin commit)
- Equipo: MINGW64_NT-10.0-26200 3.5.4-cbe555e0.x86_64 x86_64
- Motor: Docker 29.1.3 (Docker Desktop (containerized)), Compose 2.40.3-desktop.1; recursos del motor: 12 CPU, 7.6 GiB

# Q19 · Nada sensible en lo que se va a versionar (T027)

- **Procedimiento**: `git status --short` (6 ficheros modificados y 8 rutas nuevas, 38 ficheros en total) y `git status --short --ignored`. Sobre esos 38 ficheros: búsqueda literal (`grep -F`) de los valores reales de `DB_READER_PASSWORD` y `JUPYTER_TOKEN` (leídos del entorno del contenedor `jupyter`) y de `DB_TUNNEL_HOST` (del contenedor `db-tunnel`), sin imprimirlos nunca; búsqueda del nombre de la cuenta de administración de la máquina remota (dado en la línea de órdenes, no escrito aquí); IPv4 literales; y referencias a la ruta o al contenido de los apuntes del curso.
- **Esperado**: cero coincidencias; los apuntes, las exportaciones HTML, `.env` y `secrets/` fuera de Git; el cuaderno sin salidas.
- **Observado**:
  - Contraseña del lector, token del cuaderno y dirección de la máquina: **0** ficheros.
  - **Hallazgo propio, corregido**: el nombre de la cuenta de administración aparecía en **6** ficheros nuevos, porque el comprobador del cuaderno lo usaba como palabra prohibida literal y la documentación lo citaba. La memoria de la 016 dice que ese nombre no debe estar en el repositorio, y en `main` no está. Se cambió por la variable `CHECK_FORBIDDEN_WORDS`, que se pasa al ejecutar (`docker compose exec -e ...`) y no tiene valor en el repositorio. Después: **0** ficheros. Prueba negativa del mecanismo: con una palabra que sí sale en las vistas, el comprobador termina con código 1 y `contiene una palabra prohibida de CHECK_FORBIDDEN_WORDS`; con el nombre real, código 0.
  - **Hallazgo propio, corregido**: `tasks.md` citaba un fragmento de la ruta local de los apuntes; se sustituyó por «fuera del repositorio».
  - IPv4: solo `6.18.58.1`, que es la versión del núcleo WSL2 en la cabecera del informe del banco, no una dirección.
  - Ignorados por Git y fuera del cambio: `.env`, `secrets/`, `resources/`, `data/exports/` (la exportación HTML), `notebooks/.ipynb_checkpoints/`, `backups/`. Los apuntes del curso siguen en la carpeta de descargas de la usuaria; no hay copia en el repositorio.
  - `notebooks/02-dashboard.ipynb`: 0 salidas y 0 contadores de ejecución. Ningún fichero nuevo tiene finales de línea CR.
  - **Superada** tras las dos correcciones.
