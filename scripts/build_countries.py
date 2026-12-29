"""Rebuild src/cyclone_tracker/countries.json.gz from the Natural Earth country polygons.

Usage: uv run python scripts/build_countries.py ne_10m_admin_0_countries.geojson

Source: Natural Earth 1:10m Admin 0 countries, version 5.1.2 (public domain)
https://github.com/nvkelso/natural-earth-vector/blob/v5.1.2/geojson/ne_10m_admin_0_countries.geojson
"""

import gzip
import json
import sys
from pathlib import Path

OUTPUT = Path(__file__).parent.parent / "src" / "cyclone_tracker" / "countries.json.gz"


def simplify(ring: list[list[float]]) -> list[list[float]]:
    """Round to 0.01 degrees (about 1 km; tracks have 0.1) and drop repeated vertices.

    Neighbors share vertices, and equal vertices round alike, so borders still match exactly.
    """
    rounded = [[round(lon, 2), round(lat, 2)] for lon, lat in ring]
    return [p for i, p in enumerate(rounded) if i == 0 or p != rounded[i - 1]]


def main(source: str) -> None:
    countries = {}
    for feature in json.loads(Path(source).read_text(encoding="utf-8"))["features"]:
        geometry = feature["geometry"]
        polygons = geometry["coordinates"]
        if geometry["type"] == "Polygon":
            polygons = [polygons]
        rings = [simplify(ring) for polygon in polygons for ring in polygon]
        # A closed ring needs four vertices; smaller ones are islets that rounding collapsed.
        countries[feature["properties"]["NAME"]] = [r for r in rings if len(r) >= 4]
    text = json.dumps(countries, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    OUTPUT.write_bytes(gzip.compress(text.encode(), mtime=0))
    print(f"{len(countries)} countries, {OUTPUT.stat().st_size} bytes")


if __name__ == "__main__":
    main(sys.argv[1])
