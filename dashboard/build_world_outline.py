"""Build the world country outline used by the dashboard map (spec 020, research R2).

Reads the versioned Natural Earth copy (frontend/public/datos/paises.geojson, Polygon and
MultiPolygon features) and writes dashboard/assets/world_outline.json:

    {"lon": [...], "lat": [...]}

Every ring is followed by a null separator in both lists so a single scattergl trace draws all
outlines. Coordinates are rounded to 2 decimals and consecutive duplicates after rounding are
dropped. Standard library only; run it with `py dashboard/build_world_outline.py` (or python3).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = REPO_ROOT / "frontend" / "public" / "datos" / "paises.geojson"
DEFAULT_OUTPUT = REPO_ROOT / "dashboard" / "assets" / "world_outline.json"


def iter_rings(geometry: dict[str, Any]) -> list[list[list[float]]]:
    """Return every linear ring (exterior and holes) of a Polygon or MultiPolygon."""
    kind = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if kind == "Polygon":
        return list(coordinates)
    if kind == "MultiPolygon":
        return [ring for polygon in coordinates for ring in polygon]
    return []


def build_outline(source: Path, target: Path) -> dict[str, list[float | None]]:
    """Convert the GeoJSON at ``source`` into the lon/lat outline and write it to ``target``."""
    collection = json.loads(source.read_text(encoding="utf-8"))

    lon: list[float | None] = []
    lat: list[float | None] = []
    for feature in collection.get("features", []):
        for ring in iter_rings(feature.get("geometry") or {}):
            previous: tuple[float, float] | None = None
            for x, y in ring:
                point = (round(float(x), 2), round(float(y), 2))
                if point == previous:
                    continue
                previous = point
                lon.append(point[0])
                lat.append(point[1])
            lon.append(None)
            lat.append(None)

    outline = {"lon": lon, "lat": lat}
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(outline, handle, separators=(",", ":"), ensure_ascii=True)
        handle.write("\n")
    return outline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT, help="input GeoJSON")
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT, help="output JSON")
    args = parser.parse_args(argv)

    outline = build_outline(args.input, args.output)
    rings = sum(1 for value in outline["lon"] if value is None)
    print(f"{rings} anillos, {len(outline['lon'])} posiciones -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
