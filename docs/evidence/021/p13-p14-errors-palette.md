# P13 y P14 · Instantánea antigua, errores, paleta y textos (T024)

## P13 · Instantánea antigua y errores (FR-003, casos límite)

**Instantánea de más de 7 días**: `tests/dashboard/test_app.py` sirve la instantánea sintética (referencia 2026-11-20) y
comprueba que el aviso «Los datos son del …: han pasado más de 7 días y las cifras pueden estar desfasadas» aparece en las
3 páginas, y que no aparece con una instantánea reciente (P1).

**Instantánea que no se puede descargar**: panel servido con `DASHBOARD_SNAPSHOT_BASE_URL=file:///repo/data/snapshots/no-existe/`.

```json
{"text":"No se ha podido descargar la instantánea de datos. Vuelve a intentarlo en unos minutos.","exceptions":0}
```

Captura: [error-no-snapshot.png](screens/error-no-snapshot.png). Sin trazas, rutas ni detalles internos. Una instantánea
corrupta (huella que no coincide) da también un mensaje en español (prueba de `test_app.py`).

## P14 · Paleta, textos e identificadores (FR-004, FR-018, FR-034, SC-007)

| Color | Significado | Dónde |
|---|---|---|
| `#1f4e79` azul | periodo actual | KPI, líneas, barras, puntos del mapa, consultas correctas |
| `#aeb4bc` gris | referencia (año o periodo anterior) | líneas y barras de referencia, escalera del histograma |
| `#d97a1c` naranja | M ≥ 6, hallazgos y fallos | cifra de «Fuertes», puntos M ≥ 6, línea de hallazgo, consultas fallidas, ausentes > 0 |
| `#3a3f47` / `#6b7280` | texto y texto secundario (neutros) | títulos, declaraciones, ejes |

Cuatro colores con significado, los mismos que el cuaderno (`dashboard/assets/delivery.css`) y los mismos en las tres páginas;
el resto son grises de rejilla y contorno (`#c9ced6`, `#d5d9de`, `#e8ebef`, `#eceef1`). Sin fondos, bordes de tarjeta ni
decoraciones.

Textos visibles en español (navegación, filtros, títulos, declaraciones, ejes con fechas «1 nov», números con coma decimal
y punto de miles, deslizador «4,0»). `test_app.py` comprueba que ningún `event_id` aparece en ninguna página ni en el estado.

**Resultado**: superado.
