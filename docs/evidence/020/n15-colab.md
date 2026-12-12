# N15 · Colab

Ejecutado por la autora el 2026-12-12 en una sesión nueva de Google Colab, desde el enlace de la etiqueta:
<https://colab.research.google.com/github/escastel/seismic_observatory/blob/dashboard-colab-3/notebooks/dashboard.ipynb>
(«Entorno de ejecución → Ejecutar todas»). Etiqueta `dashboard-colab-3` sobre `5cabd48` (merge del PR #27).

## Esperado

El cuaderno se ejecuta de principio a fin sin base de datos ni credenciales, en modo instantánea, declara la hora de
referencia de la instantánea, y el cuadro de mando responde a los filtros.

## Observado

- **Duración**: unos 2 minutos para todo el cuaderno (la celda de preparación descarga y verifica la instantánea).
- **Errores**: ninguno.
- **Filtros**: la autora probó todos (periodo, magnitud desde y hasta, país o «En el mar (sin país)» y «Quitar filtros»);
  todo el cuadro de mando se actualizaba.
- Salida de una celda añadida al final de la sesión (no se guarda en el repositorio):

```text
Python: 3.13.18
Modo: snapshot
Hora de referencia de la instantánea: 2026-12-11 23:20:39.948024+00:00
Periodo por defecto: noviembre de 2026
Filas extraídas: 51917 · con M >= 4: 47777
          kpi                etiqueta     current    previous     change change_kind
       events              Terremotos 1118.000000 1321.000000 -15.367146         pct
       strong         Fuertes (M ≥ 6)   14.000000    9.000000   5.000000         abs
max_magnitude         Magnitud máxima    7.400000    6.800000   0.600000         abs
      sea_pct En el mar (sin país), %   74.597496   79.031037  -4.433542          pp
```

## Coherencia con las otras pruebas

- Mismas filas que la prueba local del modo instantánea con la instantánea del mismo momento (N4: 51 917 filas, 47 777
  con M ≥ 4).
- Los KPI de noviembre de 2026 coinciden con los de la base en uso (N13): 1 118 frente a 1 321 terremotos (−15,4 %),
  14 fuertes frente a 9 y magnitud máxima 7,4 frente a 6,8. La base en uso tiene 33 filas más (51 950) porque es posterior
  a la hora de referencia de la instantánea.
- Python 3.13 de Colab: el modo instantánea funciona también fuera de la versión 3.12 de las pruebas locales.

Resultado: **SUPERADO**
