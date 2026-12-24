"""
Runs each request in a virtual machine of its own (Vercel Sandbox), which has no network
and is destroyed at the end. Nothing in it is worth stealing: no keys, no addresses, and
no other person's data.

Starting from an empty machine would take a minute, so the first request prepares one
with the simulator installed, and all the others start from its copy. Its name comes from
the files in it, so changing the simulator prepares a new one.
"""

import asyncio
import hashlib
import time
from datetime import timedelta
from pathlib import Path

from loguru import logger
from vercel.oidc import decode_oidc_payload
from vercel.sandbox import (
    CURRENT_REGION,
    NetworkPolicy,
    Sandbox,
    SandboxApiError,
    SandboxClient,
    SandboxCredentials,
    SandboxResources,
    SandboxServiceOptions,
    SnapshotSource,
)

from src.configs.env import Config
from src.sandbox.errors import (
    NO_ANSWER,
    TOO_BIG,
    SandboxStopped,
    SandboxUnavailable,
    too_slow,
)
from src.utils.vercel_identity import current_token

ROOT = Path(__file__).parents[2]
FOLDER = "/vercel/sandbox"
PARTS = ("src/simulation", "src/esp_algorithms")
SMALL = SandboxResources(vcpus=1, memory=2048)
PREPARE_SECONDS = 240
TIME_IS_UP = 124
"""How the command `timeout` says that it had to stop the program"""


async def run(request: bytes) -> bytes:
    client = SandboxClient.create(
        options=SandboxServiceOptions(
            credentials_factory=_credentials, region=CURRENT_REGION
        )
    )
    try:
        snapshot = await _prepared(client)
        async with client.create_sandbox(
            source=SnapshotSource(snapshot_id=snapshot),
            resources=SMALL,
            persistent=False,
            network_policy=NetworkPolicy.deny_all(),
            execution_time_limit=timedelta(seconds=Config.RUN_TIMEOUT_SECONDS + 60),
        ) as machine:
            return await _run_in(machine, request)
    except SandboxApiError as error:
        logger.error(f"The sandbox could not be used: {error!r}")
        raise SandboxUnavailable(
            "The place where own algorithms run is busy, or reached its limit of this "
            "month. Try again later."
        ) from error
    finally:
        await client.aclose()


async def _run_in(machine: Sandbox, request: bytes) -> bytes:
    await machine.fs.write_bytes(f"{FOLDER}/request.json", request)
    done = await machine.run_command(
        "bash",
        [
            "-c",
            f"exec timeout -s KILL -k 1 {Config.RUN_TIMEOUT_SECONDS} env -i "
            f"PATH=/usr/bin:/bin HOME=/tmp .venv/bin/python -m src.simulation.guest "
            "< request.json > answer.json 2> /dev/null",
        ],
        cwd=FOLDER,
    )
    if done.returncode in (TIME_IS_UP, 137):
        raise SandboxStopped(too_slow(Config.RUN_TIMEOUT_SECONDS))
    answer = bytearray()
    async with machine.fs.open(f"{FOLDER}/answer.json", "rb") as file:
        while chunk := await file.read(1024 * 1024):
            answer += chunk
            if len(answer) > Config.MAX_OUTPUT_BYTES:
                raise SandboxStopped(TOO_BIG)
    if not answer:
        raise SandboxStopped(NO_ANSWER)
    return bytes(answer)


async def _prepared(client: SandboxClient) -> str:
    """The copy of a machine that already has the simulator."""
    files = _files()
    name = f"simulator-{_fingerprint(files)}"
    give_up = time.monotonic() + PREPARE_SECONDS
    while True:
        try:
            base = await client.get_sandbox(name=name)
        except SandboxApiError as error:
            if error.status_code != 404:
                raise
            try:
                return await _prepare(client, name, files)
            except SandboxApiError as error:
                if error.status_code != 409:
                    raise
                # Another request began at the same time, so wait for it
        else:
            if (base.tags or {}).get("ready") and base.current_snapshot_id:
                return base.current_snapshot_id
            if _is_old(base):
                # Whoever was preparing it stopped before the end
                await base.destroy()
                continue
        if time.monotonic() > give_up:
            raise SandboxUnavailable("The sandbox is still starting. Try again soon.")
        await asyncio.sleep(4)


async def _prepare(client: SandboxClient, name: str, files: dict[str, bytes]) -> str:
    logger.info(f"Preparing {name}")
    machine = await client.create_sandbox(
        name=name,
        resources=SandboxResources(vcpus=2, memory=4096),
        persistent=True,
        # Only here, before any code of a person gets in
        network_policy=NetworkPolicy.allow_all(),
        execution_time_limit=timedelta(seconds=PREPARE_SECONDS),
        destroy=False,
    )
    try:
        for path, content in files.items():
            await machine.fs.mkdir(f"{FOLDER}/{Path(path).parent}")
            await machine.fs.write_bytes(f"{FOLDER}/{path}", content)
        await machine.run_command(
            "bash",
            [
                "-c",
                "uv venv --python 3.12 .venv && "
                "uv pip install --python .venv/bin/python -r requirements.txt && "
                ".venv/bin/python -c 'import src.simulation.simulate'",
            ],
            cwd=FOLDER,
            check=True,
        )
        snapshot = await machine.snapshot(expiration=0)
        await machine.update(tags={"ready": "yes"})
        logger.info(f"{name} is ready")
        return snapshot.id
    except Exception:
        await machine.destroy()
        raise


def _files() -> dict[str, bytes]:
    paths = [ROOT / "requirements.txt", ROOT / "src/__init__.py"]
    for part in PARTS:
        paths += sorted((ROOT / part).glob("*.py"))
    return {str(path.relative_to(ROOT)): path.read_bytes() for path in paths}


def _fingerprint(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for path, content in files.items():
        digest.update(path.encode() + b"\0" + content + b"\0")
    return digest.hexdigest()[:16]


def _is_old(machine: Sandbox) -> bool:
    created = (machine.created_at or 0) / 1000
    return time.time() - created > PREPARE_SECONDS + 30


async def _credentials() -> SandboxCredentials:
    """The short-lived identity that Vercel gives to this request."""
    token = current_token()
    if not token:
        raise SandboxUnavailable("Own algorithms can't run in this system yet.")
    who = decode_oidc_payload(token)
    return SandboxCredentials(token, who["owner_id"], who["project_id"])
