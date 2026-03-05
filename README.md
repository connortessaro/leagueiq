# LeagueIQ

**AI-powered match intelligence and diagnostics for League of Legends.**

## Overview
LeagueIQ is a production-style match analysis pipeline that ingests Riot API data, extracts gameplay features, stores structured metrics, and generates AI-driven performance diagnostics.

## Architecture Diagram
```mermaid
flowchart TD
    User[User Request] --> API[FastAPI Ingestion Service]
    API --> Queue[Redis Job Queue]
    Queue --> Worker[Worker Processors]
    Worker --> Extract[Feature Extraction]
    Extract --> DB[(PostgreSQL Feature Store)]
    DB --> Analytics[Analytics Engine]
    Analytics --> AI[AI Explanation Layer]
    AI --> Dashboard[API / Dashboard]
```

## Key Features
- Match ingestion pipeline from Riot API
- Async processing with Redis queue + workers
- Feature extraction for gameplay metrics
- Structured feature store for analytics
- AI-generated diagnostics over match data

## Example API Endpoint
`POST /analyze-player`

Request body:
```json
{
  "summoner": "playername",
  "region": "NA"
}
```

## Observability (Boilerplate Targets)
- Structured API request logs
- Queue depth and job processing logs
- Worker execution time metrics

## Development Phases
1. Riot API ingestion
2. Feature extraction
3. Async job pipeline
4. Analytics engine
5. AI reasoning layer
6. Dashboard visualization

## Project Structure
```text
league-iq/
  backend/
  data/
  infra/
  config/
  frontend/
  docs/
  scripts/
  tests/
```

## Screenshots
- `dashboard.png`
- `analysis_output.png`
- `performance_graph.png`
