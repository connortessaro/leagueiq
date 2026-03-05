"""Database model placeholders for PostgreSQL feature storage."""


def model_registry() -> list[str]:
    """Return placeholder model names."""
    return ["players", "matches", "match_features"]
