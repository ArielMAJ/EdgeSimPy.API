"""Uses the sandbox service, a container with no network and no keys. For development."""

import httpx
from loguru import logger

from src.configs.env import Config
from src.sandbox.errors import NO_ANSWER, TOO_BIG, SandboxStopped, SandboxUnavailable


async def run(request: bytes) -> bytes:
    answer = bytearray()
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(Config.RUN_TIMEOUT_SECONDS + 30, connect=5)
        ) as client:
            async with client.stream(
                "POST", f"{Config.SANDBOX_URL}/run", content=request
            ) as response:
                async for chunk in response.aiter_bytes():
                    answer += chunk
                    if len(answer) > Config.MAX_OUTPUT_BYTES:
                        raise SandboxStopped(TOO_BIG)
                if response.status_code == 422:
                    raise SandboxStopped(answer.decode(errors="replace")[:500])
                response.raise_for_status()
    except httpx.ConnectError as error:
        logger.error(f"The sandbox can't be reached: {error!r}")
        raise SandboxUnavailable("The sandbox is not available. Try again soon.") from error
    except httpx.HTTPError as error:
        logger.error(f"The sandbox failed: {error!r}")
        raise SandboxStopped(NO_ANSWER) from error
    return bytes(answer)
