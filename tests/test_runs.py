import asyncio
import json

import pytest

from src.configs.env import Config

pytestmark = pytest.mark.anyio


def request_for(services, name="run", **changes) -> dict:
    return {
        "run_uuid": name,
        "owner_id": 1,
        "algorithm": "smms",
        "input_url": f"{services.url}/scenario.json",
        "trace_upload_url": f"{services.url}/{name}-trace",
        "metrics_upload_url": f"{services.url}/{name}-metrics",
        "max_steps": 12,
        **changes,
    }


async def test_results_are_uploaded_and_reported(client, services):
    response = await client.post("/simulation/runs", json=request_for(services))
    assert response.status_code == 200
    started, finished = services.reports["run"]
    assert started == {"status": "running"}
    assert finished["status"] == "succeeded"
    assert finished["summary"]["steps"] == 12
    assert finished["summary"]["placedServices"] == 3

    trace = services.saved("run-trace")
    assert [frame["step"] for frame in trace["frames"]] == list(range(13))
    assert any(frame["decisions"] for frame in trace["frames"])
    assert "Service" in services.saved("run-metrics")


async def test_simultaneous_runs_do_not_mix(client, services):
    alone = request_for(services, "alone", algorithm="thea")
    await client.post("/simulation/runs", json=alone)
    await asyncio.gather(
        *(
            client.post(
                "/simulation/runs",
                json=request_for(
                    services, f"r{i}", algorithm="thea" if i % 2 else "smms"
                ),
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
        if len(services.reports.get("run", [])) == 2:
            break
        await asyncio.sleep(0.1)
    assert services.reports["run"][-1]["status"] == "succeeded"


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
    assert services.reports["run"][-1]["status"] == "failed"
    assert reason in services.reports["run"][-1]["error"]


async def test_endless_run_is_stopped(client, services, monkeypatch):
    monkeypatch.setattr(Config, "RUN_TIMEOUT_SECONDS", 0.05)
    await client.post("/simulation/runs", json=request_for(services))
    assert "was stopped" in services.reports["run"][-1]["error"]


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
    await client.post(
        "/simulation/runs", json=request_for(services, max_steps=60)
    )
    summary = services.reports["run"][-1]["summary"]
    assert summary["answeredRequests"] == 0
    assert summary["waitingRequests"] == summary["requests"] > 0
