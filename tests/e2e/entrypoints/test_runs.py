import asyncio
import random

import pytest

from src.config.env import Config

pytestmark = pytest.mark.anyio


@pytest.fixture
def owner():
    return {"X-OWNER-ID": str(random.randint(10**6, 10**12))}


@pytest.fixture
async def scenario(client, owner):
    response = await client.post("/scenarios", json={"name": "City"}, headers=owner)
    assert response.status_code == 201
    return response.json()


@pytest.fixture
async def run(client, owner, scenario):
    response = await client.post(
        "/runs",
        json={"scenario_uuid": scenario["uuid"], "algorithm": "ignis"},
        headers=owner,
    )
    assert response.status_code == 201
    return response.json()


async def test_api_key_is_required(client, owner):
    response = await client.get("/runs", headers={**owner, "API-KEY": "wrong"})
    assert response.status_code == 401


async def test_scenario_becomes_ready(client, owner, scenario):
    assert scenario["status"] == "uploading"
    response = await client.patch(
        f"/scenarios/{scenario['uuid']}",
        json={"status": "ready", "size_bytes": 10, "counts": {"User": 3}},
        headers=owner,
    )
    assert response.json()["status"] == "ready"
    assert response.json()["counts"] == {"User": 3}


async def test_accounts_are_isolated(client, scenario, run):
    other = {"X-OWNER-ID": "1"}
    for path in (f"/scenarios/{scenario['uuid']}", f"/runs/{run['uuid']}"):
        assert (await client.get(path, headers=other)).status_code == 404
        assert (await client.delete(path, headers=other)).status_code == 404
    response = await client.post(
        "/runs",
        json={"scenario_uuid": scenario["uuid"], "algorithm": "ignis"},
        headers=other,
    )
    assert response.status_code == 404


async def test_run_can_only_be_claimed_once(client, owner, run):
    path = f"/runs/{run['uuid']}/claim"
    responses = await asyncio.gather(
        *(client.post(path, headers=owner) for _ in range(4))
    )
    assert sorted(r.status_code for r in responses) == [200, 409, 409, 409]


async def test_finished_run_does_not_change(client, owner, run):
    path = f"/runs/{run['uuid']}"
    done = await client.patch(
        path, json={"status": "succeeded", "summary": {"steps": 60}}, headers=owner
    )
    assert done.json()["summary"] == {"steps": 60}
    late = await client.patch(path, json={"status": "failed"}, headers=owner)
    assert late.status_code == 409


async def test_silent_run_is_reported_as_failed(client, owner, run, monkeypatch):
    path = f"/runs/{run['uuid']}"
    await client.post(f"{path}/claim", headers=owner)
    monkeypatch.setattr(Config, "RUN_TIMEOUT_SECONDS", -1)
    assert (await client.get(path, headers=owner)).json()["status"] == "failed"


async def test_run_survives_deleted_scenario(client, owner, scenario, run):
    path = f"/scenarios/{scenario['uuid']}"
    assert (await client.delete(path, headers=owner)).status_code == 204
    kept = await client.get(f"/runs/{run['uuid']}", headers=owner)
    assert kept.json()["scenario_name"] == "City"
