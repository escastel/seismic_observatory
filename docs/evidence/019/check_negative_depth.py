"""Count negative depths with and without the negative_depth flag in a dashboard snapshot (spec 019, V1).

Usage: py -X utf8 docs/evidence/019/check_negative_depth.py data/snapshots/<run>/dashboard-snapshot.tar.gz
"""

import collections
import csv
import io
import sys
import tarfile
from datetime import datetime

RULE_STARTED = datetime.fromisoformat("2026-11-16 08:18:56+00:00")  # commit 25ca613, spec 004


def parse_instant(text):
    text = text.replace(" ", "T", 1)
    if text.endswith("+00"):
        text += ":00"
    return datetime.fromisoformat(text)


def main(path):
    with tarfile.open(path) as archive:
        reader = csv.DictReader(io.TextIOWrapper(archive.extractfile("event_current.csv"), encoding="utf-8"))
        rows = [row for row in reader if row["depth_km"] and float(row["depth_km"]) < 0]
    print(f"Eventos reales con profundidad negativa: {len(rows)}")
    groups = collections.Counter(
        (
            row["source"],
            "con marca" if "negative_depth" in row["quality_flags"] else "sin marca",
            "antes de la regla" if parse_instant(row["first_ingested_at"]) < RULE_STARTED else "después de la regla",
        )
        for row in rows
    )
    for key, count in sorted(groups.items()):
        print(" · ".join(key) + f": {count}")
    print("Sin marca:")
    for row in rows:
        if "negative_depth" not in row["quality_flags"]:
            print(f"  {row['event_id']} {row['source']} M{row['magnitude']} {row['depth_km']} km "
                  f"ingerido {row['first_ingested_at']}")


if __name__ == "__main__":
    main(sys.argv[1])
