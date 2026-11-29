# Cuadernos de análisis

Esta carpeta contiene los cuadernos de Jupyter del proyecto. El cuaderno de ejemplo,
`01-current-state.ipynb`, muestra el estado actual de los datos de sismos: el total de eventos,
la tabla por país, un gráfico de magnitudes y una comprobación de que la conexión no puede escribir.

Los cuadernos se ejecutan en el contenedor `jupyter`, que tiene su propio perfil `notebook`. Por eso
`docker compose up` no lo arranca: solo se levanta cuando se pide explícitamente.

## Antes de arrancarlo: el token

El acceso se protege con el valor de `JUPYTER_TOKEN`, que defines tú en tu `.env` local. Copia
`.env.example` a `.env` si aún no lo tienes y sustituye `CHANGE_ME_LOCALLY` por un valor propio y largo.
El token no está en el cuaderno ni en la imagen, y no debe subirse a Git.

Si cambias el token, vuelve a ejecutar la orden de arranque para que el contenedor lea el nuevo valor.

## Cómo arrancarlo

Modo local (la base del propio equipo, predeterminado):

```bash
docker compose --profile notebook up --build -d jupyter
```

Modo remoto (la base de la máquina remota, a través del túnel SSH):

```bash
docker compose -f compose.yaml -f compose.remote-db.yaml --profile notebook up --build -d jupyter
```

En modo remoto el servicio espera a que el túnel `db-tunnel` esté sano antes de conectarse.

Después, abre en el navegador la dirección siguiente, sustituyendo `<JUPYTER_TOKEN>` por tu token:

```
http://127.0.0.1:8888/lab?token=<JUPYTER_TOKEN>
```

Para parar el cuaderno sin tocar el resto del stack:

```bash
docker compose --profile notebook stop jupyter
```

## Qué puede y qué no puede hacer

- La conexión usa el rol de solo lectura `observatory_reader`, el mismo que la API. Cualquier intento
  de escritura lo rechaza PostgreSQL por privilegios. Si una celda muestra ese rechazo, es el resultado
  correcto de la comprobación, no un fallo.
- El servicio solo se publica en `127.0.0.1:8888` del equipo. No es accesible desde otros equipos de la
  red y no se expone por ngrok.
- Los cuadernos se editan y se guardan en esta carpeta, que está montada dentro del contenedor.

## Antes de guardar un cuaderno

- No guardes salidas de celdas que muestren configuración (variables de entorno, rutas, nombres de
  servidor) ni credenciales, tokens o direcciones. Si una salida lo contiene, bórrala con
  **Edit > Clear All Outputs** antes de guardar.
- Los datos que muestran los cuadernos son descriptivos. No son una predicción ni una evaluación de riesgo.
- Los puntos de control `.ipynb_checkpoints/` se generan solos y no se versionan.
