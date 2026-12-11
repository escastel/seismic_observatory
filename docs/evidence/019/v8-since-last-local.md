# V8 · catalog-loader --since-last en modo local (2026-12-11)

## dry
```text
Periodo 2026-11-12T00:00:00Z → 2026-12-11T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2026-11-12 00:00:00 → 2026-12-01 00:00:00            659          —          —         —          —  prueba
2026-12-01 00:00:00 → 2026-12-11 00:00:00            252          —          —         —          —  prueba
Prueba sin descarga: 2 intervalo(s), 911 eventos declarados
```
## run1
```text
2026-12-01T00:00:00Z → 2026-12-11T00:00:00Z: declared 252, received 252, published 251 (descargado)
Periodo 2026-11-12T00:00:00Z → 2026-12-11T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2026-11-12 00:00:00 → 2026-12-01 00:00:00            659        659        659         0        621  descargado
2026-12-01 00:00:00 → 2026-12-11 00:00:00            252        252        252         0        251  descargado
Repetidos entre intervalos: 0
Eventos distintos:      911
Declarados por USGS:    911   (recuento del periodo completo al terminar)
Diferencia:             0
```
## run2
```text
2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z: declared 56, received 56, published 0 (descargado)
Periodo 2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2026-12-08 00:00:00 → 2026-12-11 00:00:00             56         56         56         0          0  descargado
Repetidos entre intervalos: 0
Eventos distintos:      56
Declarados por USGS:    56   (recuento del periodo completo al terminar)
Diferencia:             0
```
## run3
```text
2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z: declared 56, received 56, published 0 (reutilizado)
Periodo 2026-12-08T00:00:00Z → 2026-12-11T00:00:00Z · magnitud ≥ 4 · tipo earthquake
Intervalo                                     Declarados  Recibidos Terremotos Excluidos Publicados  Fichero
2026-12-08 00:00:00 → 2026-12-11 00:00:00             56         56         56         0          0  reutilizado
Repetidos entre intervalos: 0
Eventos distintos:      56
Declarados por USGS:    56   (recuento del periodo completo al terminar)
Diferencia:             0
```

- Simulación y 1.ª ejecución: ventana 2026-11-12 → 2026-12-11 (último fin del catálogo, 2026-11-15, menos 3 días; fin hoy 00:00 UTC).
- 2.ª ejecución: ventana 2026-12-08 → 2026-12-11 (fin anterior menos 3 días).
- 3.ª ejecución: eventos del catálogo en la base antes 34476, después 34476.

**Superado**: 34476 antes y 34476 después; el fichero de la ventana se reutiliza (misma huella).
