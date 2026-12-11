"""Re-apply the current quality rules to the rows already stored (specs/019, contracts/cli-additions.md).

Walks core.event_current (never replay) with the payload of its current version, evaluates it with
the same validator the consumer uses and adds the flags the row is missing. It only adds: no flag is
removed and no other column changes. future_time is excluded, because it depends on the instant the
message was received and cannot be recomputed faithfully (received_at = first_ingested_at is only an
approximation). Default is a simulation; --apply writes in one transaction. Idempotent.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import asyncpg

from common import settings as common_settings
from common.db import create_pool
from common.logging import configure

from .rules import Accepted, evaluate

logger = logging.getLogger(__name__)

EXCLUDED_FLAGS = frozenset({"future_time"})
MAX_LISTED = 20

SELECT_SQL = """
SELECT c.event_id, c.quality_flags, c.first_ingested_at, v.payload
FROM event_current c
LEFT JOIN event_version v ON v.event_id = c.event_id AND v.updated_at = c.updated_at
ORDER BY c.event_id
"""
UPDATE_SQL = """
UPDATE event_current
SET quality_flags = ARRAY(SELECT DISTINCT f FROM unnest(quality_flags || $2::text[]) AS f ORDER BY f)
WHERE event_id = $1
"""


@dataclass
class Summary:
    reviewed: int = 0
    without_version: int = 0
    changed: int = 0
    by_flag: dict[str, list[str]] = field(default_factory=dict)


def new_flags(payload: Any, first_ingested_at: datetime, current: list[str]) -> list[str]:
    """Flags the current rules compute for the stored payload that the row does not have yet.

    The payload is the original USGS Feature; the validator reads it directly (id at top level,
    values in properties). future_time is never returned. Empty when the payload is no longer
    accepted as an earthquake by the rules.
    """
    raw = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    outcome = evaluate(raw, first_ingested_at)
    if not isinstance(outcome, Accepted):
        return []
    return sorted(set(outcome.flags) - EXCLUDED_FLAGS - set(current))


async def reflag(conn: asyncpg.Connection, *, apply: bool, out: Callable[[str], None] = print) -> Summary:
    """Compute (and with apply=True write) the missing flags in one transaction."""
    summary = Summary()
    updates: list[tuple[str, list[str]]] = []
    async with conn.transaction():
        async for row in conn.cursor(SELECT_SQL, prefetch=500):
            summary.reviewed += 1
            if row["payload"] is None:
                summary.without_version += 1
                continue
            added = new_flags(row["payload"], row["first_ingested_at"], list(row["quality_flags"]))
            if not added:
                continue
            updates.append((row["event_id"], added))
            for code in added:
                summary.by_flag.setdefault(code, []).append(row["event_id"])
        summary.changed = len(updates)
        if apply:
            for event_id, added in updates:
                await conn.execute(UPDATE_SQL, event_id, added)

    verb = "han ganado" if apply else "ganarían"
    prefix = "" if apply else "SIMULACIÓN: "
    out(f"{prefix}Eventos revisados: {summary.reviewed}")
    out(f"{prefix}Eventos sin versión vigente: {summary.without_version}")
    for code in sorted(summary.by_flag):
        ids = summary.by_flag[code]
        out(f"{prefix}Marca {code}: {len(ids)} eventos {verb} la marca")
        listed = ", ".join(ids[:MAX_LISTED]) + (" ..." if len(ids) > MAX_LISTED else "")
        out(f"  identificadores: {listed}")
    out(
        f"Resumen: eventos con cambios={summary.changed}"
        + ("" if apply else " (simulación: no se escribió nada; usa --apply para escribir)")
    )
    return summary


async def run(apply: bool) -> int:
    config = common_settings.consumer()
    pool: asyncpg.Pool | None = None
    try:
        pool = await create_pool(config.database, "core", application_name="quality-reflag", max_size=1)
        async with pool.acquire() as conn:
            await reflag(conn, apply=apply)
        return 0
    except (asyncpg.PostgresError, OSError) as exc:
        logger.error("Error de base de datos, no se ha cambiado nada: %s", type(exc).__name__)
        print(f"Error de base de datos, no se ha cambiado nada: {type(exc).__name__}")
        return 1
    finally:
        if pool is not None:
            await pool.close()


def main(argv: list[str] | None = None) -> None:
    configure("quality-reflag")
    args = sys.argv[1:] if argv is None else argv
    sys.exit(asyncio.run(run("--apply" in args)))


if __name__ == "__main__":
    main()
