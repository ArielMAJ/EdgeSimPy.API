"""
Lets this service call others that Vercel's Deployment Protection closes to everyone
else. Vercel gives each request a short-lived token that proves which project is running
it. Sent to a service that has this project in its Trusted Sources, it opens the door.
"""

import os
from contextvars import ContextVar

from starlette.types import ASGIApp, Receive, Scope, Send

ON_VERCEL = bool(os.getenv("VERCEL"))

_token: ContextVar[str | None] = ContextVar("vercel_token", default=None)


class VercelIdentityMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Outside Vercel anyone could send this header
        if ON_VERCEL and scope["type"] == "http":
            token = dict(scope["headers"]).get(b"x-vercel-oidc-token")
            _token.set(token.decode() if token else None)
        await self.app(scope, receive, send)


def current_token() -> str | None:
    """Proves to Vercel which project is running this request."""
    return _token.get()


def identity_headers(bypass_secret: str = "") -> dict[str, str]:
    """
    What opens the protection of another service: the secret that service gave to this
    one, or the token, if it has this project in its Trusted Sources.
    """
    if bypass_secret:
        return {"x-vercel-protection-bypass": bypass_secret}
    token = _token.get()
    return {"x-vercel-trusted-oidc-idp-token": token} if token else {}
