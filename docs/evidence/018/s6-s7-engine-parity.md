- Observado (UTC): 2026-12-02T22:12:30Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (cambios sin commit)

# S6 y S7 · Paridad y motor (T013, T014, T015)

| Comprobación | Esperado | Observado |
|--------------|----------|-----------|
| Paridad base–instantánea con datos conocidos y hora fija 2026-06-15T12:30Z (`tests/db/test_dashboard_snapshot_parity.py`) | las 22 consultas idénticas; `expected.json` coincide, con NULL y ND | **24 pasan** (2 escenarios) |
| Motor real (`tests/dashboard/test_engine.py`) | arranque, `selfcheck`, rol de solo lectura, `now()` = referencia, Python 3.13 y 3.9 rechazados | **14 pasan** |
| Motor con la instantánea real, como usuario sin privilegios (uid 65534), `--shm-size=32m`, `-m 512m` | 22 de 22 | **22 de 22**; arranque y carga 6,2 s, consultas 0,3 s |
| Cambio deliberado: `current_timestamp` en `pipeline-freshness` y en el CTE `w` de `phenomenon-summary` (copia temporal, restaurada con sha256 idéntico) | las pruebas fallan | **Fallan** `test_pipeline_ages_use_the_reference_time` y `test_window_ends_are_the_reference_truncated`, `test_every_instant_is_relative_to_the_reference_time` y `test_expected_json_has_null_and_nd` |

**Hallazgo de la revisión**: la primera versión de la prueba de paridad **no** detectaba el cambio deliberado, porque la base y la instantánea leían ambas la hora real y coincidían entre sí. Se añadieron comprobaciones de valores absolutos respecto a la referencia (todo instante ≤ referencia + 24 h, fines de ventana, edad de la frescura, cobertura que termina el día de la referencia) y entonces sí fallan.
