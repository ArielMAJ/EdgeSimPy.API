import gzip
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from src.app import get_app
from src.configs.env import Config
from src.sandbox import server
from src.services import person_run
from src.services.run_service import RunService

SCENARIO = Path(__file__).parent / "fixtures" / "small_scenario.json"


def id_of(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, name))


class FakeServices:
    """File storage and Logger in one small server."""

    def __init__(self):
        self.files: dict[str, bytes] = {"/scenario.json": SCENARIO.read_bytes()}
        self.reports: dict[str, list[dict]] = {}
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def _reply(self, status: int, body: bytes = b"{}"):
                self.send_response(status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _body(self) -> bytes:
                return self.rfile.read(int(self.headers["Content-Length"]))

            def do_GET(self):
                content = fake.files.get(self.path)
                self._reply(200, content) if content else self._reply(404)

            def do_PUT(self):
                fake.files[self.path] = self._body()
                self._reply(200)

            def do_PATCH(self):
                run_uuid = self.path.rsplit("/", 1)[-1]
                if run_uuid == id_of("deleted"):
                    return self._reply(404)
                report = json.loads(self._body())
                fake.reports.setdefault(run_uuid, []).append(report)
                self._reply(200)

            def log_message(self, *_):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def saved(self, name: str) -> dict:
        return json.loads(gzip.decompress(self.files[f"/{name}"]))


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture
def services(monkeypatch):
    fake = FakeServices()
    monkeypatch.setattr(Config, "API_KEY", "test-key")
    monkeypatch.setattr(Config, "LOGGER_API_URL", fake.url)
    monkeypatch.setattr(Config, "STORAGE_HOSTS", ["127.0.0.1"])
    monkeypatch.setattr(Config, "WAIT_FOR_RUNS", True)
    monkeypatch.setattr(RunService, "_slots", None)
    yield fake
    fake.server.shutdown()


@pytest.fixture
def sandbox(monkeypatch):
    """The process of the sandbox service, without its container."""

    async def run_isolated(request: bytes) -> bytes:
        response = await server._run(request)
        if response.status_code != 200:
            raise person_run.SimulationError(response.body.decode())
        return response.body

    monkeypatch.setattr(person_run, "run_isolated", run_isolated)


@pytest.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=get_app()),
        base_url="http://test",
        headers={"API-KEY": "test-key"},
        timeout=120,
    ) as client:
        yield client
