<div align="center">

# Cyclone Tracker

Interactive map of North Indian Ocean tropical cyclone tracks from NOAA IBTrACS data.

[![CI](https://github.com/Junaidjameel773/cyclone-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Junaidjameel773/cyclone-tracker/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Status: active development](https://img.shields.io/badge/status-active%20development-orange)

</div>

Cyclone Tracker will let you explore tropical cyclones in the Arabian Sea and Bay of Bengal: filter
storms, see tracks colored by wind speed, and open any storm for its intensity timeline. It uses only
real best-track data from [NOAA IBTrACS](https://www.ncei.noaa.gov/products/international-best-track-archive).

The project is at an early stage: the CSV downloader and a health endpoint exist, the map does not yet.

**Companion research:** [cyclone-intensity-nio](https://github.com/Junaidjameel773/cyclone-intensity-nio),
deep learning for tropical cyclone intensity estimation in the North Indian Ocean.

## Features

| Feature | Status |
| --- | --- |
| Download and cache the IBTrACS North Indian basin CSV | Available |
| Health endpoint | Available |
| Storm list and track API | Planned |
| Interactive Leaflet map | Planned |
| Tracks colored by wind speed | Planned |
| Filters for year, name and intensity | Planned |
| Filter by landfall country | Planned |
| Storm detail page with intensity timeline | Planned |

## Architecture

Target design; the storm API, country boundaries and front end are planned.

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

## Configuration

Settings are optional environment variables. To use a file, copy `.env.example` to `.env` and run
commands with `uv run --env-file .env ...`.

| Variable | Default | Description |
| --- | --- | --- |
| `IBTRACS_URL` | NOAA NCEI v04r01 North Indian CSV | Source CSV |
| `CACHE_DIR` | `data` | Directory for the cached CSV |
| `CACHE_MAX_AGE_DAYS` | `7` | Age after which the CSV is downloaded again |

## API

| Method | Path | Description | Status |
| --- | --- | --- | --- |
| GET | `/health` | Liveness check | Available |
| GET | `/api/storms` | List and filter storms | Planned |
| GET | `/api/storms/{sid}` | One storm with its track points | Planned |

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok"}
```

Interactive API docs are served at `/docs`.

## Development

```bash
uv sync                      # install dependencies
uv run ruff check            # lint
uv run ruff format --check   # check formatting
uv run pytest                # run tests
```

## Roadmap

- **v0.1 Core data and API:** parse IBTrACS, serve storms and tracks, basic filters.
- **v0.2 Interactive map:** Leaflet map, wind colors, filter controls, landfall country, storm detail page.
- **v0.3 Ship-ready:** live data check, container image, accessibility, documentation and release.

See the [milestones](https://github.com/Junaidjameel773/cyclone-tracker/milestones) for the issues in each.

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
