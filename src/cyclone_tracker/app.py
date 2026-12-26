"""FastAPI application."""

from fastapi import FastAPI

app = FastAPI(title="Cyclone Tracker")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
