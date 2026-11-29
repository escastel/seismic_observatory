# Suite completa en modo local (Y14, spec 016)

- Observado (UTC): 2026-11-28, ~23:35Z
- Rama: `016-remote-db-notebook` (sin commit), sobre `main` @ `00621b6`
- Modo: **local** (research R10: `tests/db` nunca se ejecuta contra la base remota, porque su
  fixture de sesión crea y borra `observatory_test`)
- Orden, **una sola vez**:
  `docker compose -f compose.yaml -f compose.dev.yaml run --rm tests python -m pytest -q`

## Resultado

```text
3 failed, 907 passed in 279.91s (0:04:39)
```

## Los tres fallos son anteriores a esta feature

Los tres están en `tests/contract/test_api_contract.py` y afirman que la raíz y la documentación
de la API devuelven 404:

```text
FAILED tests/contract/test_api_contract.py::test_the_exposed_routes_are_exactly_the_contract_ones
FAILED tests/contract/test_api_contract.py::test_no_documentation_or_administration_route[/docs]
FAILED tests/contract/test_api_contract.py::test_no_documentation_or_administration_route[/]

assert 307 == 404
 +  where 307 = Response(status=307, headers={'location': '/docs'}, body=b'').status
```

No los causa la spec 016:

| Comprobación | Resultado |
|---|---|
| ¿La feature toca `api/`, `common/` o `tests/contract/`? | No. `git diff --stat -- api tests/contract common` está vacío |
| ¿Cuándo se escribió la prueba? | Spec **006** (`555de04`), cuando `/docs` y `/` debían dar 404 |
| ¿Cuándo cambió ese comportamiento? | Spec **011** (`ff3d2fe`, `5a6c390`), que publicó `/docs` y hizo que `/` redirija, revirtiendo de forma justificada la decisión R7 de la 006 |
| ¿Por qué no se detectó entonces? | La validación de la 011 ejecutó `pytest tests/query_api`, no la suite completa (ver `docs/evidence/011/README.md`, escenario Z7) |

Es decir: la prueba de contrato de la 006 quedó **obsoleta** al cambiar la superficie pública en la
011, y el fallo vive en `main` desde el merge del PR #12.

## Qué falta decidir

FR-031 de esta spec exige que las pruebas existentes sigan en verde. Con estos tres fallos
heredados no se puede declarar cumplido sin actualizar `tests/contract/test_api_contract.py` para
que afirme el comportamiento real posterior a la 011 (`/docs` → 200, `/` → 307 hacia `/docs`),
conservando lo que esa prueba protege de verdad: que no existan rutas de escritura, de
administración ni de métricas. Es un arreglo ajeno al alcance de la 016, así que queda pendiente de
la decisión de la autora: hacerlo en esta rama o en una propia.

**Lo que sí queda comprobado aquí**: las 907 pruebas restantes pasan, y ninguna de ellas se ve
afectada por el modo de base de datos remota ni por el servicio de cuadernos, que no arrancan en
modo local.
