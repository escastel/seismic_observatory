- Observado (UTC): 2026-12-02T22:02:33Z
- Rama y commit: 018-colab-streamlit-dashboard @ 3ada8d4 (cambios sin commit)
- Equipo: MINGW64_NT-10.0-26300 3.5.4-cbe555e0.x86_64 · Docker 29.1.3

# S5 · Paridad con datos reales (T012)

La instantánea de [s3-snapshot-generation.md](s3-snapshot-generation.md) se carga en el motor embebido (`pgserver` 0.1.4) en el contenedor `tests` y se pasa el paso 7 de la verificación.

- **Esperado**: las 22 consultas a la hora de referencia coinciden con `expected.json` (resultados de la base completa).
- **Observado**: **22 de 22 idénticas** (`selfcheck`). Carga y arranque 3,6 s; las 22 consultas 0,3 s.

**Regeneración 22:35** (tras la corrección de la cobertura): `selfcheck` **22 de 22** sobre `20261202-2235`, arranque y carga 4,4 s, consultas 0,3 s.
