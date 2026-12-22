import asyncio

import httpx
from loguru import logger

from src.configs.env import Config
from src.schemas.run_schema import RunRequest
from src.utils.vercel_identity import identity_headers


class RunReporter:
    """Tells the Logger how a run is going."""

    ATTEMPTS = 3

    def __init__(self, run: RunRequest):
        self.url = f"{Config.LOGGER_API_URL}/runs/{run.run_uuid}"
        self.headers = {
            "API-KEY": Config.LOGGER_API_KEY or "",
            "X-OWNER-ID": str(run.owner_id),
        }

    async def running(self) -> bool:
        """Returns False when the run was deleted or already given up on."""
        return await self._patch({"status": "running"})

    async def succeeded(self, **details) -> None:
        await self._patch({"status": "succeeded", **details})

    async def failed(self, error: str) -> None:
        await self._patch({"status": "failed", "error": error[:4000]})

    async def _patch(self, body: dict) -> bool:
        for attempt in range(1, self.ATTEMPTS + 1):
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    response = await client.patch(
                        self.url,
                        json=body,
                        headers={**self.headers, **identity_headers(Config.LOGGER_BYPASS_SECRET)},
                    )
                if response.status_code in (404, 409):
                    return False
                response.raise_for_status()
                return True
            except httpx.HTTPError as error:
                logger.error(f"Could not report to {self.url}: {error!r}")
                if attempt == self.ATTEMPTS:
                    raise
                await asyncio.sleep(attempt)
        return False
