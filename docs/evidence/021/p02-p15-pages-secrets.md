# P2 y P15 · Navegación y repositorio sin secretos (T030)

## P2 · Tres páginas y navegación (FR-001, SC-005)

- Lateral izquierdo: «Observatorio Sísmico», navegación «Fenómeno» (resaltada al abrir), «Calidad del dato», «Tubería», y
  debajo los filtros. Rutas `/`, `/calidad`, `/tuberia`.
- Las 3 páginas abren sin excepciones con la instantánea local en los 4 tamaños medidos (12 capturas de P8–P9, columna
  «Excepciones» = 0) y en `test_app.py` (P1).
- Cambio de página desde la navegación con Chrome: [filters.mjs](filters.mjs) va a «Calidad del dato» y vuelve (P7).
- Arranque en frío del panel en local (contenedor nuevo, primera página completa): unos 10 s en la primera captura; después,
  4–5 s por página nueva y < 2 s por filtro.

## P15 · Sin secretos ni ficheros prohibidos (SC-010)

**Búsqueda** sobre todos los ficheros nuevos o cambiados que se versionarían (`git diff --name-only` + `git ls-files --others
--exclude-standard`, sin PNG): direcciones IPv4 (salvo `127.0.0.1`), `password`, `passwd`, `secret`, `token` con valor, tokens
de GitHub (`ghp_…`), claves de AWS, claves privadas y direcciones de correo → **0 coincidencias**.

**Ignorados** (`git check-ignore -v`): `docs/design/` (mockups), `resources/` (rúbrica), `specs/*/spec.md` y
`docs/evidence/*/author-steps.md` (guía local). `git ls-files docs/design resources` no devuelve nada.

**Finales de línea**: 0 ficheros con CR; `git diff --check` limpio.

**Pendiente de la autora**: `CHECK_FORBIDDEN_WORDS` con los nombres reales de cuenta y máquina, que no se escriben en
ficheros ni los conoce la sesión (como en la 020, N13).

**Palabras prohibidas** (2026-12-12): la autora lanzó la comprobación con sus valores reales sobre los ficheros de la
021 (`git diff --name-only a03eef8 c7056dc`, sin PNG): «OK: ninguna coincidencia».

**Resultado**: superado.
