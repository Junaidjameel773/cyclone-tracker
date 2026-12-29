"""Derive the countries where a track makes landfall. IBTrACS has no country column.

A track is a chain of straight segments between its points. It makes landfall wherever a segment
passes from sea to land, and the country entered there is recorded. Forming over land or crossing
a land border is not landfall. See "Landfall countries" in the README for the limits.
"""

import gzip
import json
from collections import defaultdict
from collections.abc import Iterable, Iterator
from functools import lru_cache
from itertools import groupby
from math import floor
from pathlib import Path

Position = tuple[float, float]  # longitude, latitude
Edge = tuple[Position, Position, str]  # one side of a country polygon, and the country

# Open ocean south of Sri Lanka. Walking from here to a track's first point shows whether that
# point is on land: each boundary crossed switches between inside and outside its country.
OCEAN = (80.0, 0.0)

# Track positions and boundary vertices are both round numbers, so they often coincide. This shift
# (about 10 m) keeps track points off the boundaries, where inside and outside are ambiguous.
SHIFT = (0.0001234, 0.0000871)


def cells(a: Position, b: Position) -> Iterator[tuple[int, int]]:
    """List the 1-degree grid cells in the bounding box of a line."""
    for x in range(floor(min(a[0], b[0])), floor(max(a[0], b[0])) + 1):
        for y in range(floor(min(a[1], b[1])), floor(max(a[1], b[1])) + 1):
            yield x, y


@lru_cache(maxsize=1)
def load_edges() -> dict[tuple[int, int], list[Edge]]:
    """Index every country boundary by grid cell, so segments are only tested nearby."""
    with gzip.open(Path(__file__).with_name("countries.json.gz"), "rt", encoding="utf-8") as f:
        countries = json.load(f)
    grid = defaultdict(list)
    for country, rings in countries.items():
        for ring in rings:
            points = [(lon, lat) for lon, lat in ring]
            for a, b in zip(points, points[1:], strict=False):
                edge = (a, b, country)
                for cell in cells(a, b):
                    grid[cell].append(edge)
    return dict(grid)


def side(a: Position, b: Position, p: Position) -> float:
    """Tell which side of the line a-b the point p is on, by sign."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def crossings(p: Position, q: Position) -> list[tuple[float, str]]:
    """Return where p-q crosses country boundaries, as sorted (fraction of the way, country)."""
    grid = load_edges()
    # By identity, not value: an edge can span cells, but equal edges (where rounding folded a thin
    # shape flat) must each count, so that they cancel out.
    edges = {id(edge): edge for cell in cells(p, q) for edge in grid.get(cell, ())}
    found = []
    for a, b, country in edges.values():
        if (side(p, q, a) > 0) != (side(p, q, b) > 0):
            from_p, from_q = side(a, b, p), side(a, b, q)
            if (from_p > 0) != (from_q > 0):
                found.append((from_p / (from_p - from_q), country))
    return sorted(found)


def landfall_countries(track: Iterable[Position]) -> list[str]:
    """Return each country a track of (longitude, latitude) entered from the sea, in order."""
    points = [(lon + SHIFT[0], lat + SHIFT[1]) for lon, lat in track]
    inside: set[str] = set()
    landfalls: list[str] = []
    for i, q in enumerate(points):
        p = points[i - 1] if i else OCEAN
        # Two countries share a border, so leaving one and entering the other happen at the same
        # place. Handle both together, or the instant between them would count as sea.
        for _, group in groupby(crossings(p, q), key=lambda crossing: round(crossing[0], 9)):
            changed: set[str] = set()
            for _, country in group:
                changed ^= {country}
            entered = changed - inside
            if i and not inside:
                landfalls += [c for c in sorted(entered) if c not in landfalls]
            inside ^= changed
    return landfalls
