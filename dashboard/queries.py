"""Named queries of db/queries/dashboard.sql, run with optional session settings (spec 018).

No SQL lives here: the file is the only definition of the metrics. This module only splits it on
its "-- name:" markers, binds the optional dash.* settings and normalises the values.
"""

import datetime as dt
import decimal
import re
from pathlib import Path

from dashboard.schema import SETTING_NAMES


class QueryError(RuntimeError):
    """A problem with the queries file or with the settings given to a query."""


def load_queries(path):
    """Split the file on its '-- name:' markers; the header before the first one is ignored."""
    path = Path(path)
    if not path.exists():
        raise QueryError(f"No se encuentra el fichero de consultas {path}.")
    queries = {}
    for part in re.split(r"^-- name: ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        slug = slug.strip()
        if slug in queries:
            raise QueryError(f"Consulta duplicada: {slug}")
        queries[slug] = body
    return queries


def normalize(value):
    """Numbers as numbers, instants as ISO 8601 UTC text, NULL as None."""
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)
        return value.astimezone(dt.timezone.utc).isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    return value


def run(conn, queries, name, settings=None):
    """Run one named query and return (columns, rows).

    settings: None leaves the dash.* variables alone (the results of the 017); a mapping sets
    them for this query only (None or "" means "no filter"). Values are always bound parameters
    of set_config, never text concatenated into the SQL.
    """
    if name not in queries:
        raise QueryError(f"La consulta {name} no existe.")
    if settings is not None:
        # Accept both "min_mag" and "dash.min_mag" (what dashboard.params.to_settings returns).
        settings = {key.removeprefix("dash."): value for key, value in settings.items()}
        unknown = sorted(set(settings) - set(SETTING_NAMES))
        if unknown:
            raise QueryError("Variables de sesión desconocidas: " + ", ".join(unknown))
    # A savepoint when the caller already has a transaction (snapshot generation), a transaction
    # of its own otherwise.
    with conn.transaction():
        if settings is not None:
            for key in SETTING_NAMES:
                value = settings.get(key)
                conn.execute("SELECT set_config(%s, %s, true)", (f"dash.{key}", "" if value is None else str(value)))
        cur = conn.execute(queries[name])
        columns = [col.name for col in cur.description]
        rows = [[normalize(v) for v in row] for row in cur.fetchall()]
        if settings is not None:
            # set_config(..., true) lasts until the OUTER transaction ends: do not leak the filters
            # into the next query when the caller keeps one open. (On an error the savepoint or
            # transaction rolls back and the settings go with it.)
            for key in SETTING_NAMES:
                conn.execute("SELECT set_config(%s, '', true)", (f"dash.{key}",))
    return columns, rows
