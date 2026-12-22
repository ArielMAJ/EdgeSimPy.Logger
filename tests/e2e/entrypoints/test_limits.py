"""Limits must hold even when all the requests arrive at the same time."""

import asyncio
import random
from collections import Counter

import pytest
from sqlalchemy import NullPool, func, select
from sqlalchemy.ext.asyncio import create_async_engine

from src.config.env import Config
from src.database.models.account_model import AccountModel

pytestmark = pytest.mark.anyio

AT_ONCE = 200


@pytest.fixture
def owner():
    return {"X-OWNER-ID": str(random.randint(10**6, 10**12))}


@pytest.fixture(autouse=True)
def limits(monkeypatch):
    monkeypatch.setattr(Config, "MAX_SCENARIOS", 5)
    monkeypatch.setattr(Config, "MAX_SAVED_RUNS", 6)
    monkeypatch.setattr(Config, "MAX_RUNS_AT_ONCE", 2)
    monkeypatch.setattr(Config, "MAX_RUNS_PER_DAY", 3)
    monkeypatch.setattr(Config, "MAX_RUNS_PER_DAY_OVERALL", 10**9)


async def flood(client, path, owner, json=None):
    responses = await asyncio.gather(
        *(client.post(path, json=json, headers=owner) for _ in range(AT_ONCE))
    )
    return Counter(response.status_code for response in responses)


async def new_run(client, owner, scenario):
    data = {"scenario_uuid": scenario, "algorithm": "smms"}
    response = await client.post("/runs", json=data, headers=owner)
    assert response.status_code == 201, response.text
    return response.json()["uuid"]


async def new_scenario(client, owner):
    response = await client.post("/scenarios", json={"name": "City"}, headers=owner)
    return response.json()["uuid"]


async def usage(client, owner):
    return (await client.get("/usage", headers=owner)).json()


async def test_flood_of_scenarios(client, owner):
    assert await flood(client, "/scenarios", owner, {"name": "City"}) == {
        201: 5,
        403: AT_ONCE - 5,
    }
    saved = await client.get("/scenarios?limit=100", headers=owner)
    assert len(saved.json()) == 5
    assert (await usage(client, owner))["scenarios"] == {"used": 5, "limit": 5}


async def test_flood_of_runs(client, owner):
    data = {"scenario_uuid": await new_scenario(client, owner), "algorithm": "smms"}
    assert await flood(client, "/runs", owner, data) == {201: 6, 403: AT_ONCE - 6}


async def test_flood_of_starts(client, owner):
    scenario = await new_scenario(client, owner)
    runs = [await new_run(client, owner, scenario) for _ in range(6)]
    responses = await asyncio.gather(
        *(client.post(f"/runs/{run}/claim", headers=owner) for run in runs * 10)
    )
    assert sum(response.status_code == 200 for response in responses) == 2


async def test_deleting_runs_does_not_give_more_of_them(client, owner):
    scenario = await new_scenario(client, owner)
    for expected in (200, 200, 200, 403):
        run = await new_run(client, owner, scenario)
        claim = await client.post(f"/runs/{run}/claim", headers=owner)
        assert claim.status_code == expected
        assert (await client.delete(f"/runs/{run}", headers=owner)).status_code == (
            409 if expected == 200 else 204
        )
        if expected == 200:
            done = {"status": "succeeded"}
            await client.patch(f"/runs/{run}", json=done, headers=owner)
            await client.delete(f"/runs/{run}", headers=owner)
    assert "24 hours" in claim.json()["detail"]
    assert (await usage(client, owner))["saved_runs"]["used"] == 0


async def test_limit_for_all_accounts_together(client, owner, monkeypatch):
    monkeypatch.setattr(Config, "MAX_RUNS_PER_DAY_OVERALL", 0)
    run = await new_run(client, owner, await new_scenario(client, owner))
    response = await client.post(f"/runs/{run}/claim", headers=owner)
    assert response.status_code == 403
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    response = await client.post(f"/runs/{run}/claim", headers=admin)
    assert response.status_code == 200


async def test_admins_have_no_limits(client, owner):
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    assert await flood(client, "/scenarios", admin, {"name": "City"}) == {201: AT_ONCE}
    assert (await usage(client, admin))["scenarios"] == {"used": AT_ONCE, "limit": None}


async def test_repeated_news_keep_the_start_date(client, owner):
    run = await new_run(client, owner, await new_scenario(client, owner))
    news = {"status": "running"}
    first = await client.patch(f"/runs/{run}", json=news, headers=owner)
    second = await client.patch(f"/runs/{run}", json=news, headers=owner)
    assert first.json()["started_at"] == second.json()["started_at"]


async def test_flood_of_new_accounts(client, monkeypatch):
    first = random.randint(10**12, 10**15)
    owners = [{"X-OWNER-ID": str(first + n)} for n in range(AT_ONCE)]
    enter = [client.post("/accounts/me", headers=owner) for owner in owners]
    engine = create_async_engine(Config.DATABASE.DB_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        query = select(func.count()).select_from(AccountModel)
        room = (await connection.execute(query)).scalar_one() + 3
    monkeypatch.setattr(Config, "MAX_ACCOUNTS", room)
    codes = [response.status_code for response in await asyncio.gather(*enter)]
    assert Counter(codes) == {204: 3, 403: AT_ONCE - 3}
    assert (await client.get("/accounts")).json() == {"full": True}

    inside = owners[codes.index(204)]
    assert (await client.post("/accounts/me", headers=inside)).status_code == 204
    admin = {**owners[codes.index(403)], "X-OWNER-UNLIMITED": "true"}
    assert (await client.post("/accounts/me", headers=admin)).status_code == 204
