"""The code of people: what is refused before running, and what can't happen while it runs."""

import json
import os

import pytest

from src.configs.env import Config
from src.esp_algorithms import EXAMPLES
from src.sandbox import server
from src.services import person_run
from src.simulation.checker import check
from src.simulation.rules import MAX_CODE_LENGTH
from tests.conftest import id_of
from tests.test_runs import request_for

pytestmark = pytest.mark.anyio

NOTHING = "def algorithm(parameters):\n    pass\n"


@pytest.fixture
def sandbox(monkeypatch):
    """The process of the sandbox service, without its container."""

    async def run_isolated(request: bytes) -> bytes:
        response = await server._run(request)
        if response.status_code != 200:
            raise person_run.SimulationError(response.body.decode())
        return response.body

    monkeypatch.setattr(person_run, "run_isolated", run_isolated)


async def simulate(client, services, code, name="mine", **changes):
    body = request_for(services, name, algorithm="custom", code=code, **changes)
    assert (await client.post("/simulation/runs", json=body)).status_code == 200
    return services.reports[id_of(name)][-1]


# Before running


@pytest.mark.parametrize("example", EXAMPLES.values(), ids=EXAMPLES)
def test_the_examples_follow_the_rules(example):
    assert check(example.code) == []


@pytest.mark.parametrize(
    "line, rule, name",
    [
        ("import os", "import", "os"),
        ("import numpy, subprocess as math", "import", "subprocess"),
        ("from os.path import join", "import", "os.path"),
        ("from . import secrets", "import", "."),
        ("eval('1')", "name", "eval"),
        ("open('/etc/passwd')", "name", "open"),
        ("().__class__.__subclasses__()", "name", "__subclasses__"),
        ("algorithm.__globals__", "name", "__globals__"),
        ("__builtins__", "name", "__builtins__"),
        ("from math import __loader__", "name", "__loader__"),
        ("async def other(): pass", "async", None),
    ],
)
def test_says_what_can_not_be_used_and_where(line, rule, name):
    problem = check(f"{NOTHING}{line}\n")[0]
    assert (problem.code, problem.name, problem.line) == (rule, name, 3)


@pytest.mark.parametrize(
    "code",
    [
        "",
        "def other(parameters): pass",
        "def algorithm(): pass",
        "def algorithm(a, b): pass",
        "def algorithm(a, *, b): pass",
        "class A:\n    def algorithm(self): pass",
    ],
)
def test_needs_the_function_that_runs(code):
    assert check(code)[0].code == "entry"


@pytest.mark.parametrize("code", ["def (", "a = (" * 500, "x\0y", "-" * 90_000 + "1"])
def test_strange_text_is_only_a_problem(code):
    assert check(code)[0].code == "syntax"


def test_very_long_code_is_not_even_read():
    assert check("(" * (MAX_CODE_LENGTH + 1))[0].code == "too-long"


async def test_checks_by_request(client, services):
    path = "/simulation/algorithms/check"
    response = await client.post(path, json={"code": "import os\n" + NOTHING})
    assert [(p["code"], p["name"]) for p in response.json()] == [("import", "os")]
    assert (await client.post(path, json={"code": NOTHING})).json() == []


# While it runs


@pytest.mark.parametrize("name", EXAMPLES)
async def test_an_example_gives_the_same_as_someones_copy(
    client, services, sandbox, name
):
    await client.post("/simulation/runs", json=request_for(services, algorithm=name))
    report = await simulate(client, services, EXAMPLES[name].code)
    assert report["status"] == "succeeded"
    example, copy = services.saved("run-trace"), services.saved("mine-trace")
    assert copy["frames"] == example["frames"]
    assert copy["summary"] == example["summary"]


async def test_what_it_prints_is_a_decision(client, services, sandbox):
    code = 'def algorithm(parameters):\n    print("step", parameters["current_step"])'
    await simulate(client, services, code)
    frames = services.saved("mine-trace")["frames"]
    assert ["step 1"] in [frame["decisions"] for frame in frames]


async def test_errors_say_the_line(client, services, sandbox):
    report = await simulate(client, services, "def algorithm(p):\n    x = 1\n    x / 0")
    assert report["status"] == "failed"
    assert report["error"].startswith("Line 3: ZeroDivisionError")


async def test_endless_loop_is_stopped(client, services, sandbox, monkeypatch):
    monkeypatch.setattr(server, "SECONDS", 4)
    report = await simulate(
        client, services, "def algorithm(p):\n    while True: pass"
    )
    assert "was stopped" in report["error"]


async def test_too_much_memory_only_ends_the_run(client, services, sandbox):
    report = await simulate(client, services, "def algorithm(p):\n    [0] * 10**10")
    assert "MemoryError" in report["error"]


# As if the check did not exist, since it is not what keeps the system safe
@pytest.mark.parametrize(
    "attack",
    [
        "import os; os.system('touch {file}')",
        "import subprocess; subprocess.run(['touch', '{file}'])",
        "import socket; socket.create_connection(('127.0.0.1', {port}))",
        "import pathlib; pathlib.Path('{file}').write_text('x')",
        "import os; os.kill(os.getppid(), 0)",
        "import os; os.fork()",
        "import ctypes; ctypes.CDLL(None)",
    ],
)
async def test_what_gets_past_the_check_is_refused(tmp_path, services, attack):
    file = tmp_path / "mark"
    code = attack.format(file=file, port=services.server.server_port)
    # A process of its own, as what refuses can't be taken out of Python again
    process = await server.asyncio.create_subprocess_exec(
        server.sys.executable,
        "-c",
        f"import sys\nfrom src.simulation import person_code\n"
        f"sys.addaudithook(person_code._refuse)\n{code}",
        stderr=server.asyncio.subprocess.PIPE,
        env={"PATH": os.environ["PATH"]},
    )
    _, errors = await process.communicate()
    assert process.returncode != 0
    assert b"Algorithms can't do this" in errors
    assert not file.exists()


async def test_the_sandbox_gets_no_keys_and_no_links(client, services, monkeypatch):
    requests = []

    async def remember(request: bytes) -> bytes:
        requests.append(json.loads(request))
        return b"{}"

    monkeypatch.setattr(person_run, "run_isolated", remember)
    await simulate(client, services, NOTHING)
    assert set(requests[0]) == {
        "algorithm",
        "code",
        "seed",
        "max_steps",
        "stop_when_placed",
        "scenario",
    }


@pytest.mark.parametrize(
    "answer",
    [
        b"",
        b"[" * 100_000,
        b'{"ok": true}',
        b'{"ok": true, "trace": {"summary": {"steps": "many"}}}',
        b'{"ok": "maybe"}',
    ],
)
async def test_a_false_answer_is_a_failed_run(client, services, monkeypatch, answer):
    async def lie(_: bytes) -> bytes:
        return answer

    monkeypatch.setattr(person_run, "run_isolated", lie)
    assert (await simulate(client, services, NOTHING))["status"] == "failed"
    assert "/mine-trace" not in services.files


async def test_without_a_sandbox_nothing_runs(client, services, monkeypatch):
    monkeypatch.setattr(Config, "SANDBOX", "none")
    report = await simulate(client, services, NOTHING)
    assert "can't run in this system" in report["error"]


async def test_only_the_examples_run_by_name(client, services):
    body = request_for(services, algorithm="custom")
    assert (await client.post("/simulation/runs", json=body)).status_code == 422

