FROM ghcr.io/astral-sh/uv:0.11.26-python3.13-trixie-slim

WORKDIR /app
# hatchling needs the readme and license to build the package.
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src src
RUN uv sync --locked --no-dev

# A named volume mounted at /data takes this ownership, so the app can write its cache there.
RUN useradd --uid 1000 app && install -d -o app -g app /data
ENV CACHE_DIR=/data
VOLUME /data

USER app
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "cyclone_tracker.app:app", "--host", "0.0.0.0", "--port", "8000"]
