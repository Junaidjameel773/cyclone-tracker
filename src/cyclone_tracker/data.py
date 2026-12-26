"""Download and cache the IBTrACS North Indian basin CSV."""

import os
import shutil
import time
import urllib.request
from pathlib import Path

DEFAULT_URL = (
    "https://www.ncei.noaa.gov/data/"
    "international-best-track-archive-for-climate-stewardship-ibtracs/"
    "v04r01/access/csv/ibtracs.NI.list.v04r01.csv"
)


def fetch_ibtracs() -> Path:
    """Return the path of the cached CSV, downloading it if missing or stale."""
    url = os.getenv("IBTRACS_URL", DEFAULT_URL)
    path = Path(os.getenv("CACHE_DIR", "data")) / "ibtracs.NI.csv"
    max_age = float(os.getenv("CACHE_MAX_AGE_DAYS", "7")) * 86400

    if path.exists() and time.time() - path.stat().st_mtime < max_age:
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    # Download beside the cache and swap in only once valid, so a failure keeps the old copy.
    partial = path.with_suffix(".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as out:
            shutil.copyfileobj(response, out)
            expected = response.headers.get("Content-Length")
        if expected and partial.stat().st_size != int(expected):
            raise ValueError(f"Incomplete download from {url}")
        with partial.open("rb") as f:
            if not f.readline().startswith(b"SID,"):
                raise ValueError(f"Not an IBTrACS CSV: {url}")
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path


if __name__ == "__main__":
    print(fetch_ibtracs())
