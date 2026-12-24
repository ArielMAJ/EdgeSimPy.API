"""
Where the code of people runs. It never runs in this service, which has keys and can
reach the others. Without a sandbox, it is refused.
"""

from src.configs.env import Config
from src.sandbox.errors import SandboxUnavailable


async def run_isolated(request: bytes) -> bytes:
    """
    Gives the request to `src.simulation.guest`, isolated from everything, and returns
    what it wrote. That answer comes from code nobody trusts, so check it.
    """
    if Config.SANDBOX == "vercel":
        from src.sandbox import microvm

        return await microvm.run(request)
    if Config.SANDBOX == "service":
        from src.sandbox import client

        return await client.run(request)
    raise SandboxUnavailable("Own algorithms can't run in this system yet.")


__all__ = ["SandboxUnavailable", "run_isolated"]
