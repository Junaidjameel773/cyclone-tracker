"""Parse the IBTrACS CSV into storms and track points."""

import csv
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from cyclone_tracker.landfall import landfall_countries

# Lowest 1-minute sustained wind in knots for each category, strongest first.
# Hurricane categories: Saffir-Simpson Hurricane Wind Scale, https://www.nhc.noaa.gov/aboutsshws.php
# Depression/storm split at 34 kt: NHC glossary, https://www.nhc.noaa.gov/aboutgloss.shtml
CATEGORIES = [
    (137, "Category 5"),
    (113, "Category 4"),
    (96, "Category 3"),
    (83, "Category 2"),
    (64, "Category 1"),
    (34, "Tropical storm"),
    (0, "Tropical depression"),
]

# Every column parse_storms reads.
COLUMNS = set("SID SEASON BASIN SUBBASIN NAME ISO_TIME LAT LON TRACK_TYPE USA_WIND".split())


def category(wind: int | None) -> str:
    """Name the intensity category of a 1-minute sustained wind in knots."""
    if wind is None:
        return "unknown"
    return next(name for minimum, name in CATEGORIES if wind >= minimum)


@dataclass
class Point:
    time: datetime
    lat: float
    lon: float
    # Knots, 1-minute sustained. Always USA_WIND: other agencies average over 3 or 10 minutes.
    wind: int | None

    @property
    def category(self) -> str:
        return category(self.wind)


@dataclass
class Storm:
    sid: str
    season: int
    name: str
    subbasin: str | None  # at the first point inside the North Indian basin
    points: list[Point] = field(default_factory=list)
    landfalls: list[str] = field(default_factory=list)  # countries, by first landfall

    @property
    def start(self) -> datetime:
        return self.points[0].time

    @property
    def end(self) -> datetime:
        return self.points[-1].time

    @property
    def peak_wind(self) -> int | None:
        return max((p.wind for p in self.points if p.wind is not None), default=None)

    @property
    def peak_category(self) -> str:
        return category(self.peak_wind)


def parse_storms(path: Path) -> list[Storm]:
    """Group the rows of an IBTrACS CSV by SID, with each storm's points in time order.

    Spur tracks are excluded: they are short branches that split from or merge into a main track,
    not storms in their own right. A SID with only spur rows is dropped. Provisional tracks are
    kept.

    Raises ValueError if a column this parser reads is missing.
    """
    storms: dict[str, Storm] = {}
    with path.open(newline="", encoding="utf-8") as f:
        rows = csv.DictReader(f)
        if missing := COLUMNS - set(rows.fieldnames or ()):
            raise ValueError(f"IBTrACS CSV lacks columns: {', '.join(sorted(missing))}")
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
        storm.landfalls = landfall_countries((p.lon, p.lat) for p in storm.points)
    return list(storms.values())
