# LeagueIQ Architecture

This document describes the scaffolded production architecture for LeagueIQ.

## Pipeline
Riot API -> Ingestion API -> Redis Queue -> Workers -> PostgreSQL -> Analytics -> AI Explanation -> Dashboard
