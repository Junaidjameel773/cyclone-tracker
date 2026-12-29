"""FastAPI application."""

import logging
from datetime import datetime
from functools import lru_cache
from http.client import HTTPException as HTTPClientError
from pathlib import Path
from threading import Lock
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from cyclone_tracker.data import fetch_ibtracs
from cyclone_tracker.storms import CATEGORIES, Storm, parse_storms

logger = logging.getLogger(__name__)
app = FastAPI(title="Cyclone Tracker")
load_lock = Lock()


class Category(BaseModel):
    name: str
    min_wind: int | None
    max_wind: int | None


class StormSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sid: str
    name: str
    season: int
    subbasin: str | None
    start: datetime
    end: datetime
    peak_wind: int | None
    peak_category: str
    landfalls: list[str]


class TrackPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    time: datetime
    lat: float
    lon: float
    wind: int | None
    category: str


class StormDetail(StormSummary):
    points: list[TrackPoint]


@lru_cache(maxsize=1)
def load_storms() -> list[Storm]:
    return parse_storms(fetch_ibtracs())


def get_storms() -> list[Storm]:
    """Return the dataset, loading it on first use. A failed load is retried on the next request."""
    try:
        with load_lock:  # requests run in threads; only one may download and parse
            return load_storms()
    except (OSError, ValueError, HTTPClientError) as error:
        logger.exception("Could not load IBTrACS data")
        raise HTTPException(503, "IBTrACS data is unavailable, try again later") from error


Storms = Annotated[list[Storm], Depends(get_storms)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/categories")
def list_categories() -> list[Category]:
    """List every intensity category, weakest first, with its inclusive wind range in knots."""
    categories = [Category(name="unknown", min_wind=None, max_wind=None)]
    maximum = None
    for minimum, name in CATEGORIES:  # strongest first
        categories.insert(0, Category(name=name, min_wind=minimum, max_wind=maximum))
        maximum = minimum - 1
    return categories


@app.get("/api/countries")
def list_countries(storms: Storms) -> list[str]:
    """List every country where at least one storm made landfall, in alphabetical order."""
    return sorted({country for storm in storms for country in storm.landfalls})


@app.get("/api/storms")
def list_storms(
    storms: Storms,
    min_year: Annotated[int | None, Query(description="Earliest season")] = None,
    max_year: Annotated[int | None, Query(description="Latest season")] = None,
    name: Annotated[str, Query(description="Part of the name, any case")] = "",
    min_wind: Annotated[int | None, Query(ge=0, description="Lowest peak wind in knots")] = None,
    country: Annotated[str, Query(description="Landfall country, any case")] = "",
    include_points: Annotated[bool, Query(description="Add each storm's track points")] = False,
) -> list[StormDetail] | list[StormSummary]:
    """List storms matching every given filter. Storms without wind never match `min_wind`."""
    model = StormDetail if include_points else StormSummary
    return [
        model.model_validate(s)
        for s in storms
        if (min_year is None or s.season >= min_year)
        and (max_year is None or s.season <= max_year)
        and name.casefold() in s.name.casefold()
        and (min_wind is None or (s.peak_wind is not None and s.peak_wind >= min_wind))
        and (not country or country.casefold() in map(str.casefold, s.landfalls))
    ]


@app.get("/api/storms/{sid}", responses={404: {"description": "Unknown storm ID"}})
def get_storm(sid: str, storms: Storms) -> StormDetail:
    """Return one storm with every track point in time order."""
    for storm in storms:
        if storm.sid == sid:
            return StormDetail.model_validate(storm)
    raise HTTPException(404, f"No storm with ID {sid}")


# Mounted last so it does not shadow the routes above.
app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
