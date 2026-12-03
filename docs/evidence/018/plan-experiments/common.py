# Shared helpers of the spec 018 plan experiments: load the 19 queries, compare with the truth.
import datetime as dt
import decimal
import json
import re


def load_queries(path="/queries/dashboard.sql"):
    out = {}
    for part in re.split(r"^-- name: ", open(path, encoding="utf-8").read(), flags=re.MULTILINE)[1:]:
        slug, _, body = part.partition("\n")
        out[slug.strip()] = body
    return out


def norm(v):
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, dt.datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=dt.timezone.utc)
        return v.astimezone(dt.timezone.utc).isoformat()
    if isinstance(v, dt.date):
        return v.isoformat()
    return v


def close(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))
    return a == b


def compare(expected, actual):
    """Returns the list of (query, problem) differences."""
    problems = []
    for name, rows in expected.items():
        got = actual.get(name)
        if got is None:
            problems.append((name, "no result (query failed)"))
            continue
        if len(got) != len(rows):
            problems.append((name, f"rows {len(got)} != {len(rows)}"))
            continue
        for i, (e, g) in enumerate(zip(rows, got)):
            if list(e) != list(g):
                problems.append((name, f"columns differ: {list(e)} vs {list(g)}"))
                break
            for k in e:
                if not close(e[k], g[k]):
                    problems.append((name, f"row {i} col {k}: expected {e[k]!r} got {g[k]!r}"))
                    break
            else:
                continue
            break
    return problems


def report(expected, actual, errors):
    problems = compare(expected, actual)
    ok = len(expected) - len({p[0] for p in problems})
    print(f"identical: {ok}/{len(expected)}")
    for n, p in problems:
        print(f"  DIFF  {n}: {p[:200]}")
    for n, e in errors.items():
        print(f"  ERROR {n}: {str(e)[:200]}")
