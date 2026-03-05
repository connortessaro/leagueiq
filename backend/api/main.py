"""FastAPI application scaffold for LeagueIQ."""

from fastapi import FastAPI

app = FastAPI(title="LeagueIQ API", version="0.1.0")


@app.get("/health")
def health() -> dict:
    """Health-check endpoint for scaffolded API."""
    return {"status": "ok"}
