<div align="center">

# Cyclone Tracker

Interactive map of North Indian Ocean tropical cyclone tracks from NOAA IBTrACS data.

[![CI](https://github.com/Junaidjameel773/cyclone-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Junaidjameel773/cyclone-tracker/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Status: active development](https://img.shields.io/badge/status-active%20development-orange)

</div>

Cyclone Tracker lets you explore tropical cyclones in the Arabian Sea and Bay of Bengal: filter storms,
see tracks colored by wind speed, and open any storm for its intensity timeline. It uses only real
best-track data from [NOAA IBTrACS](https://www.ncei.noaa.gov/products/international-best-track-archive).

![Map with the tracks of three storms colored by wind speed, below the filter controls](docs/map.png)

![Storm page for Fani, 2019, with its track map and wind chart](docs/storm.png)

Both screenshots show real IBTrACS data, limited to the three storms in the
[test excerpt](tests/fixtures/README.md).

**Companion research:** [cyclone-intensity-nio](https://github.com/Junaidjameel773/cyclone-intensity-nio),
deep learning for tropical cyclone intensity estimation in the North Indian Ocean.

## Features

| Feature | Status |
| --- | --- |
| Download and cache the IBTrACS North Indian basin CSV | Available |
| Health endpoint | Available |
| Storm list API with year, name, intensity and landfall country filters | Available |
| Storm track API | Available |
| Interactive Leaflet map, opening on the most recent season | Available |
| Tracks colored by wind speed, with a legend | Available |
| Map filter controls for year, name, intensity and landfall country, shareable by URL | Available |
| Keyboard access to filters and storms, and layouts for phones from 375 px wide | Available |
| Weekly check that the live IBTrACS file still downloads and parses | Available |
| Container image, built from the Dockerfile | Available |
| Landfall countries of each storm, derived from country boundaries | Available |
| Storm detail page with intensity timeline, linked from the map | Available |

## Architecture

```mermaid
flowchart LR
    A[NOAA IBTrACS NI CSV] -->|download| B[Local cache]
    B --> C[Parser]
    C --> D[Storms in memory]
    E[Country boundaries] --> D
    D --> F[FastAPI]
    F --> G[Leaflet map]
    F --> H[Storm detail page]
```

## Quick start

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Junaidjameel773/cyclone-tracker.git
cd cyclone-tracker
uv sync
uv run python -m cyclone_tracker.data              # download the IBTrACS CSV into data/
uv run uvicorn cyclone_tracker.app:app --reload    # serve http://127.0.0.1:8000
```

Open <http://127.0.0.1:8000> for the map. The page loads Leaflet from unpkg and tiles from
OpenStreetMap, so it needs an internet connection.

### Container

With Docker instead of Python and uv:

```bash
docker build -t cyclone-tracker .
docker run --rm -p 8000:8000 -v cyclone-data:/data cyclone-tracker
```

The app runs as a non-root user (UID 1000) and downloads the IBTrACS CSV on the first request. The
`cyclone-data` volume keeps that file between runs. To use a host directory instead, mount one that
UID 1000 can write to. Pass settings from the next section with `-e`.

## Configuration

Settings are optional environment variables. To use a file, copy `.env.example` to `.env` and run
commands with `uv run --env-file .env ...`.

| Variable | Default | Description |
| --- | --- | --- |
| `IBTRACS_URL` | NOAA NCEI v04r01 North Indian CSV | Source CSV |
| `CACHE_DIR` | `data` (`/data` in the container) | Directory for the cached CSV |
| `CACHE_MAX_AGE_DAYS` | `7` | Age after which the CSV is downloaded again |

## API

| Method | Path | Description | Status |
| --- | --- | --- | --- |
| GET | `/` | Map page | Available |
| GET | `/storm.html?sid={sid}` | Storm page with track map and wind chart | Available |
| GET | `/health` | Liveness check | Available |
| GET | `/api/categories` | Intensity categories with wind ranges | Available |
| GET | `/api/countries` | Countries where at least one storm made landfall | Available |
| GET | `/api/storms` | List and filter storms | Available |
| GET | `/api/storms/{sid}` | One storm with its track points | Available |

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok"}

curl "http://127.0.0.1:8000/api/storms?min_year=2020&name=mocha"
curl "http://127.0.0.1:8000/api/storms?country=Oman&min_wind=64"
curl http://127.0.0.1:8000/api/storms/2019116N02090    # Fani, 2019
```

`/api/storms/{sid}` takes the IBTrACS storm ID (`sid` in the list) and returns 404 if it is unknown.
Points without wind data have `"wind": null`. In both responses, `landfalls` lists a storm's
[landfall countries](#landfall-countries) in order, and is empty if there are none.

`/api/storms` takes these optional filters, combined with AND:

| Parameter | Matches storms with |
| --- | --- |
| `min_year`, `max_year` | a season in this range, inclusive |
| `name` | this text in the name, ignoring case |
| `min_wind` | a peak wind of at least this many knots; storms without wind data are left out |
| `country` | a landfall in this country, ignoring case; `/api/countries` lists the names |

Add `include_points=true` to get the track points of every listed storm in the same response.

The dataset is loaded on the first request and kept until the process restarts. If it cannot be
downloaded, the API returns 503 and tries again on the next request.

Interactive API docs are served at `/docs`.

## Development

```bash
uv sync                      # install dependencies
uv run ruff check            # lint
uv run ruff format --check   # check formatting
uv run pytest                # run tests
```

CI uses a small real excerpt and never contacts NOAA. It also opens the pages in Chrome, where
`scripts/check_pages.py` uses them by keyboard at phone width. A separate
[Live data](https://github.com/Junaidjameel773/cyclone-tracker/actions/workflows/live-data.yml)
workflow checks the current IBTrACS file every week, or on demand from that page.

## Roadmap

- **v0.1 Core data and API:** parse IBTrACS, serve storms and tracks, basic filters.
- **v0.2 Interactive map:** Leaflet map, wind colors, filter controls, landfall country, storm detail page.
- **v0.3 Ship-ready:** live data check, container image, accessibility, documentation and release.

See the [milestones](https://github.com/Junaidjameel773/cyclone-tracker/milestones) for the issues in each.

## Wind and intensity

All winds are the `USA_WIND` column: **1-minute** maximum sustained wind in knots from US agencies,
mainly the Joint Typhoon Warning Center in this basin. It has the widest coverage in the North Indian
file. Values from agencies that average over 3 or 10 minutes, such as IMD New Delhi, are not
comparable and are never mixed in, so numbers here can differ from official IMD figures.

Categories use the Saffir-Simpson scale, which is also defined for 1-minute winds:

| Category | Wind (knots) |
| --- | --- |
| Tropical depression | below 34 |
| Tropical storm | 34-63 |
| Category 1 | 64-82 |
| Category 2 | 83-95 |
| Category 3 | 96-112 |
| Category 4 | 113-136 |
| Category 5 | 137 or more |

Points without a `USA_WIND` value, including most storms before the satellite era, are "unknown".

## Landfall countries

IBTrACS gives the distance to land but does not name a country, so `cyclone_tracker/landfall.py`
derives it when the dataset is loaded.

**Method:** straight lines join a storm's track points. Wherever a line passes from sea to land, the
country entered is recorded, once per storm. A storm can have none, one or several. Forming over land
is not landfall, and neither is crossing a land border: Fani (2019) came ashore in India and then moved
into Bangladesh, so only India is listed.

**Limits:**

- Track positions are rounded to 0.1 degrees (about 11 km) and are mostly 3 hours apart. A storm that
  skirts a coast can gain or lose a landfall.
- Only the center counts. A storm can cause severe damage in a country without a landfall there.
- Boundaries are rounded to 0.01 degrees (about 1 km). Smaller islands are missing, and wide river
  mouths and bays count as sea, which matters most in the Ganges delta.
- The whole track counts, including parts outside the North Indian Ocean. The file includes a few
  tracks from other oceans, so the list also has countries such as Mexico and Norway.

Boundaries and names follow [Natural Earth](https://www.naturalearthdata.com/) 1:10m Admin 0 countries,
version 5.1.2, which is in the public domain. It shows who controls an area in practice, and lists
Somaliland separately, for example. This project takes no position on disputed boundaries.
`scripts/build_countries.py` rebuilds the bundled file and links to its source.

## Data and citation

Storm data comes from IBTrACS version 4r01. Please cite it when using this project's output:

- Knapp, K. R., M. C. Kruk, D. H. Levinson, H. J. Diamond, and C. J. Neumann, 2010: The International
  Best Track Archive for Climate Stewardship (IBTrACS): Unifying tropical cyclone best track data.
  *Bulletin of the American Meteorological Society*, 91, 363-376.
  [doi:10.1175/2009BAMS2646.1](https://doi.org/10.1175/2009BAMS2646.1)
- Gahtan, J., K. R. Knapp, C. J. Schreck, H. J. Diamond, J. P. Kossin, and M. C. Kruk, 2024:
  International Best Track Archive for Climate Stewardship (IBTrACS) Project, Version 4r01.
  NOAA National Centers for Environmental Information.
  [doi:10.25921/82ty-9e16](https://doi.org/10.25921/82ty-9e16)

This is a visualization of historical data, not a forecast or warning service.

## License

[MIT](LICENSE)
