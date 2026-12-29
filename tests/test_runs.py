import asyncio
import json
import re

import pytest

from src.configs.env import Config
from src.esp_algorithms import EXAMPLES
from src.services.run_service import RunService
from tests.conftest import id_of

pytestmark = pytest.mark.anyio


def request_for(services, name="run", **changes) -> dict:
    return {
        "run_uuid": id_of(name),
        "owner_id": 1,
        "algorithm": "ignis",
        "input_url": f"{services.url}/scenario.json",
        "trace_upload_url": f"{services.url}/{name}-trace",
        "metrics_upload_url": f"{services.url}/{name}-metrics",
        "max_steps": 12,
        **changes,
    }


async def test_results_are_uploaded_and_reported(client, services):
    response = await client.post("/simulation/runs", json=request_for(services))
    assert response.status_code == 200
    started, finished = services.reports[id_of("run")]
    assert started == {"status": "running"}
    assert finished["status"] == "succeeded"
    assert finished["summary"]["steps"] == 12
    assert finished["summary"]["placedServices"] == 3
    # Every user makes one request in each step
    users = finished["summary"]["users"]
    assert finished["summary"]["requests"] == users * 12

    trace = services.saved("run-trace")
    assert [frame["step"] for frame in trace["frames"]] == list(range(13))
    assert any(frame["decisions"] for frame in trace["frames"])
    assert "Service" in services.saved("run-metrics")


async def test_simultaneous_runs_do_not_mix(client, services):
    alone = request_for(services, "alone", max_steps=8)
    await client.post("/simulation/runs", json=alone)
    await asyncio.gather(
        *(
            client.post(
                "/simulation/runs",
                json=request_for(services, f"r{i}", max_steps=8 if i % 2 else 12),
            )
            for i in range(6)
        )
    )
    expected = services.saved("alone-trace")
    for i in (1, 3, 5):
        assert services.saved(f"r{i}-trace") == expected
    assert services.saved("r0-trace") == services.saved("r4-trace") != expected


async def test_can_answer_before_the_run_finishes(client, services, monkeypatch):
    monkeypatch.setattr(Config, "WAIT_FOR_RUNS", False)
    response = await client.post("/simulation/runs", json=request_for(services))
    assert response.status_code == 202
    for _ in range(100):
        if len(services.reports.get(id_of("run"), [])) == 2:
            break
        await asyncio.sleep(0.1)
    assert services.reports[id_of("run")][-1]["status"] == "succeeded"


@pytest.mark.parametrize(
    "content, reason",
    [
        (b"not json", "not valid JSON"),
        (b'{"Unknown": []}', "Unknown"),
        (b'{"EdgeServer": []}', "at least one server"),
    ],
)
async def test_bad_scenarios_are_explained(client, services, content, reason):
    services.files["/scenario.json"] = content
    await client.post("/simulation/runs", json=request_for(services))
    assert services.reports[id_of("run")][-1]["status"] == "failed"
    assert reason in services.reports[id_of("run")][-1]["error"]


async def test_endless_run_is_stopped(client, services, monkeypatch):
    monkeypatch.setattr(Config, "RUN_TIMEOUT_SECONDS", 0.05)
    await client.post("/simulation/runs", json=request_for(services))
    assert "was stopped" in services.reports[id_of("run")][-1]["error"]


async def test_deleted_run_is_skipped(client, services):
    await client.post("/simulation/runs", json=request_for(services, "deleted"))
    assert "/deleted-trace" not in services.files


async def test_only_storage_hosts_are_reached(client, services):
    body = request_for(services, input_url="http://169.254.169.254/latest")
    response = await client.post("/simulation/runs", json=body)
    assert response.status_code == 422
    assert not services.reports


async def test_unplaced_service_never_answers(client, services):
    scenario = json.loads(services.files["/scenario.json"])
    for service in scenario["Service"]:
        service["attributes"].update(_available=True, cpu_demand=10**6)
    services.files["/scenario.json"] = json.dumps(scenario).encode()
    await client.post("/simulation/runs", json=request_for(services, max_steps=60))
    summary = services.reports[id_of("run")][-1]["summary"]
    assert summary["answeredRequests"] == 0
    assert summary["waitingRequests"] == summary["requests"] > 0


async def test_restart_is_reported(client, services, monkeypatch):
    monkeypatch.setattr(Config, "WAIT_FOR_RUNS", False)
    await client.post("/simulation/runs", json=request_for(services))
    while not services.reports:
        await asyncio.sleep(0.01)
    await RunService.stop_all()
    assert services.reports[id_of("run")][-1] == {
        "status": "failed",
        "error": "The simulator was restarted. Run it again.",
    }


async def test_run_id_can_not_change_the_address(client, services):
    body = {**request_for(services), "run_uuid": "../accounts?x="}
    assert (await client.post("/simulation/runs", json=body)).status_code == 422


async def test_long_runs_do_not_repeat_the_past(client, services):
    body = request_for(services, max_steps=100)
    await client.post("/simulation/runs", json=body)
    last = services.saved("run-metrics")["User"][-1]
    assert all(len(steps) <= 3 for steps in last["Making Requests"].values())


async def test_the_examples_say_what_they_are(client, services):
    examples = (await client.get("/simulation/algorithms")).json()
    papers = {example["id"]: example["paper"] for example in examples}
    assert papers["ignis"]["authors"].startswith("Tauane Sales, Ariel Menezes")
    assert all(paper["title"] and paper["authors"] for paper in papers.values())
    assert all(example["name"] and example["description"] for example in examples)
    assert all("def algorithm(" in example["code"] for example in examples)


def test_instant_ignis_only_places_in_another_way():
    normal, instant = EXAMPLES["ignis"].code, EXAMPLES["ignis_instant"].code
    body = instant.split("import edge_sim_py as esp", 1)[1]
    same, own = body.split("def place_at_once(")
    same = re.sub(
        r"place_at_once\(self\.service, (\w+)\)", r"self.service.provision(\1)", same
    )
    assert normal.split("import edge_sim_py as esp", 1)[1].strip() == same.strip()
    assert "service.provision(server)" in own


async def test_instant_ignis_has_no_downloads(client, services):
    body = request_for(services, algorithm="ignis_instant")
    await client.post("/simulation/runs", json=body)
    trace = services.saved("run-trace")
    # And chooses the same servers as Ignis
    normal = request_for(services, "normal", max_steps=100)
    await client.post("/simulation/runs", json=normal)
    last = services.saved("normal-trace")["frames"][-1]["services"]
    assert trace["frames"][-1]["services"] == last
    first = trace["frames"][1]["stats"]
    assert first["placed"] == trace["summary"]["services"]
    assert trace["summary"]["waitingRequests"] == 0


async def test_only_health_is_open(client):
    no_key = {"API-KEY": ""}
    assert (await client.get("/health", headers=no_key)).status_code == 200
    path = "/simulation/algorithms"
    assert (await client.get(path, headers=no_key)).status_code == 401
    assert (await client.get("/docs")).status_code == 404
