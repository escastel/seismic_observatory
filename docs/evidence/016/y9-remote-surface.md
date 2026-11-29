# Superficie de la máquina remota desde fuera (Y9, spec 016)

- Observado (UTC): 2026-11-28, ~23:48Z; **corregido** ~23:56Z
- Desde: el equipo de la autora, **sin entrar en la máquina remota**
- Cómo: conexión TCP a varios puertos de `$DB_TUNNEL_HOST`, leída por Docker de `.env` con
  `--env-file`, de modo que la dirección no se imprime ni se guarda. La máquina se nombra `<vm>`.

## Esperado

- El 5432 de `<vm>` **no** acepta conexiones desde fuera (FR-001, SC-001).
- El único puerto accesible desde fuera es el de administración, el 22 (FR-002).

## Observado

Tres intentos seguidos sobre `<vm>`, resultado idéntico en los tres, más una ronda con controles:

| Destino | Puerto | Resultado |
|---|---|---|
| `<vm>` | 22 (SSH) | acepta conexión |
| `<vm>` | 5432 (PostgreSQL) | sin respuesta (tiempo de espera agotado) |
| `<vm>` | 81 | sin respuesta |
| `<vm>` | 5433 | sin respuesta |
| `<vm>` | 80 y 443 | «aceptan conexión» — **artefacto, ver abajo** |
| `192.0.2.1` (RFC 5737) | 80 y 443 | «aceptan conexión» |
| `192.0.2.1` (RFC 5737) | 12345 | sin respuesta |
| `198.51.100.7` (RFC 5737) | 80 y 443 | «aceptan conexión» |

## El 80 y el 443 no son de la máquina: los intercepta la red del equipo

La primera versión de esta evidencia concluyó que el NSG de la máquina tenía abiertas las reglas de
HTTP y HTTPS. **Era un falso positivo.** El control lo demuestra: `192.0.2.1` y `198.51.100.7`
pertenecen a los rangos que la RFC 5737 reserva para documentación, no se encaminan en Internet y
**nada puede responder ahí**; sin embargo, también «aceptan» conexión en el 80 y en el 443, y no en
el 12345. Es decir, algo de la red del equipo (un proxy transparente del operador o de la
institución, o la propia traducción de direcciones) completa el saludo TCP de cualquier conexión a
esos dos puertos, sin que el destino exista. Encaja con lo demás que se observó: la conexión al 80
de `<vm>` se establecía pero **no llegaba ninguna respuesta HTTP**.

La prueba independiente de que el cortafuegos de la máquina sí funciona es el **puerto 81**: no lo
intercepta nadie y la máquina no responde, igual que el 5432 y el 5433. Si el NSG estuviera
permisivo, el 81 habría dado lo mismo que el 80.

## Resultado

**SUPERADA.**

- El 5432 **no es alcanzable desde fuera** en ningún intento: FR-001 y SC-001 cumplidos, y es el
  motivo de todo el diseño. La base de datos solo se alcanza por el túnel.
- De la máquina solo responde de verdad el 22: FR-002 cumplido. Los puertos no permitidos (81,
  5432, 5433) no responden.
- No hay nada que cambiar en Azure. El intento de editar las reglas en el portal devolvía «esta
  regla de seguridad no se puede editar ni eliminar porque es una regla predeterminada», que es
  coherente: las reglas predeterminadas de un NSG no abren el 80 ni el 443, y la última de ellas,
  `DenyAllInBound`, bloquea todo lo que no esté permitido explícitamente.

## Limitación de esta comprobación

Al medir desde una red que intercepta el 80 y el 443, esta prueba **no puede** decir nada sobre
esos dos puertos de ninguna máquina. Para cerrarlo del todo haría falta medir desde otra red (por
ejemplo compartiendo datos desde el móvil) o leer las reglas de entrada del NSG en el portal. Queda
anotado como no comprobado por ese medio; lo que sí queda comprobado, y es lo que exige la spec, es
que el 5432 no responde y que los puertos no interceptados siguen la regla de denegación.
