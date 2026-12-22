import secrets

from fastapi import Header, HTTPException, status

from src.configs.env import Config


def api_key_dependency(api_key: str | None = Header(None, alias="API-KEY")) -> None:
    """Validates the API-KEY header shared between the services."""
    if (
        not api_key
        or not Config.API_KEY
        or not secrets.compare_digest(api_key.encode(), Config.API_KEY.encode())
    ):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Unauthorized: Invalid or missing API-KEY"
        )
