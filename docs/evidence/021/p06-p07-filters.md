# P6 y P7 · Filtros: tiempo de respuesta y conservación entre páginas (T017)

**Montaje**: panel servido en local con un contenedor de un solo uso de la imagen del panel
(`observatory-panel-tests:clean`, usuario sin privilegios, repositorio en solo lectura, sin variables de base) y la
instantánea `data/snapshots/20261212-0020/` por `file://`. Navegador: Chrome instalado del equipo, controlado con
`playwright-core` desde el scratchpad (nunca la imagen Docker de Playwright).

**Orden**:

```bash
PLAYWRIGHT_CORE=<scratchpad>/pw/node_modules/playwright-core node docs/evidence/021/filters.mjs http://localhost:8501
```

Salida guardada en [screens/filters.json](screens/filters.json).

## Esperado

- P6: cambiar periodo y país o mar actualiza «Fenómeno» (el título cambia) en menos de 3 s tras la primera carga (SC-005),
  sin excepciones; «Quitar filtros» vuelve al estado por defecto.
- P7: al ir a «Calidad del dato» y volver, los filtros siguen puestos; en «Calidad» aparece «No aplica en esta página» junto
  a magnitud y país (FR-008, FR-020a).

## Observado (1920×1080)

| Paso | Tiempo hasta terminar de redibujar | Título resultante | Excepciones |
|---|---|---|---|
| Periodo = 2025 | 604 ms | Terremotos de magnitud ≥ 4,0 · 2025 | 0 |
| País o mar = En el mar (sin país) | 1 972 ms | Terremotos de magnitud ≥ 4,0 · 2025 en el mar | 0 |
| Ir a «Calidad del dato» | — | Calidad del dato · 2025 (el periodo se conserva) | 0 |
| Volver a «Fenómeno» | — | Terremotos de magnitud ≥ 4,0 · 2025 en el mar (periodo y área se conservan) | 0 |
| Quitar filtros | 1 126 ms | Terremotos de magnitud ≥ 4,0 · noviembre de 2026 | 0 |

«No aplica en esta página» aparece 2 veces en «Calidad del dato» (magnitud y país o mar). Máximo: 1 972 ms < 3 s.

La combinación sin eventos (0 y ND, «Sin eventos con estos filtros») y la aplicación del rango de magnitud a los dos periodos
se comprueban con cifras en `tests/dashboard/test_app.py` (ver P1).

**Resultado**: superado.
