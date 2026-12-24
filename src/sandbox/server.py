"""
The sandbox service: runs one request at a time, each in a new process with little time
and memory, and ends whatever it left behind. Start it in a container with no network
other than the simulator, no keys and a read-only disk, as the compose file does.

It is for development and tests. Online, each run gets a virtual machine of its own.
"""

import asyncio
import os
import resource
import signal
import sys
import tempfile

from fastapi import FastAPI, Request, Response

from src.sandbox.errors import NO_ANSWER, TOO_BIG, too_slow

SECONDS = int(os.getenv("RUN_TIMEOUT_SECONDS", "270"))
MAX_REQUEST_BYTES = 60 * 1024 * 1024
MAX_OUTPUT_BYTES = int(os.getenv("MAX_OUTPUT_BYTES", str(200 * 1024 * 1024)))
MEMORY_BYTES = int(os.getenv("SANDBOX_MEMORY_BYTES", str(2 * 1024**3)))

app = FastAPI(openapi_url=None)
turn = asyncio.Lock()


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.post("/run")
async def run(request: Request) -> Response:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_REQUEST_BYTES:
            return Response(status_code=413)
    async with turn:
        return await _run(bytes(body))


async def _run(body: bytes) -> Response:
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as output:
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-B",
            "-m",
            "src.simulation.guest",
            stdin=asyncio.subprocess.PIPE,
            stdout=output,
            stderr=asyncio.subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin", "HOME": folder, "OPENBLAS_NUM_THREADS": "1"},
            start_new_session=True,
            preexec_fn=_limit,
        )
        try:
            await asyncio.wait_for(process.communicate(body), timeout=SECONDS)
        except asyncio.TimeoutError:
            return Response(too_slow(SECONDS), status_code=422)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            _end_group(process.pid)
            await process.wait()
        if process.returncode in (-signal.SIGXCPU, -signal.SIGKILL):
            return Response(too_slow(SECONDS), status_code=422)
        if process.returncode == -signal.SIGXFSZ or output.seek(0, 2) >= MAX_OUTPUT_BYTES:
            return Response(TOO_BIG, status_code=422)
        output.seek(0)
        answer = output.read()
    return Response(answer) if answer else Response(NO_ANSWER, status_code=422)


def _limit() -> None:
    for what, most in (
        (resource.RLIMIT_CPU, SECONDS),
        (resource.RLIMIT_AS, MEMORY_BYTES),
        (resource.RLIMIT_FSIZE, MAX_OUTPUT_BYTES),
        (resource.RLIMIT_NOFILE, 256),
        (resource.RLIMIT_CORE, 0),
    ):
        resource.setrlimit(what, (most, most))


def _end_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("APPLICATION_HOST", "0.0.0.0"),
        port=int(os.getenv("APPLICATION_PORT", "3000")),
    )
