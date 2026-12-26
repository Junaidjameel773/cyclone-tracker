"""Parse the IBTrACS CSV into storms and track points."""

import csv
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path


@dataclass
class Point:
    time: datetime
    lat: float
    lon: float
    wind: int | None  # knots, from USA_WIND


@dataclass
class Storm:
    sid: str
    season: int
    name: str
    subbasin: str | None  # at the first point inside the North Indian basin
    points: list[Point] = field(default_factory=list)


def parse_storms(path: Path) -> list[Storm]:
    """Group the rows of an IBTrACS CSV by SID, with each storm's points in time order.

    Spur tracks are excluded: they are short branches that split from or merge into a main track,
    not storms in their own right. A SID with only spur rows is dropped. Provisional tracks are
    kept.
    """
    storms: dict[str, Storm] = {}
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        next(rows, None)  # units row
        for row in rows:
            if "spur" in row["TRACK_TYPE"].lower():  # values carry suffixes, e.g. "spur-merge"
                continue
            sid = row["SID"].strip()
            storm = storms.get(sid)
            if storm is None:
                storm = storms[sid] = Storm(sid, int(row["SEASON"]), row["NAME"].strip(), None)
            if storm.subbasin is None and row["BASIN"].strip() == "NI":
                storm.subbasin = row["SUBBASIN"].strip() or None
            wind = row["USA_WIND"].strip()
            storm.points.append(
                Point(
                    time=datetime.fromisoformat(row["ISO_TIME"].strip()).replace(tzinfo=UTC),
                    lat=float(row["LAT"]),
                    lon=float(row["LON"]),
                    wind=int(wind) if wind else None,
                )
            )
    for storm in storms.values():
        storm.points.sort(key=lambda p: p.time)
    return list(storms.values())
