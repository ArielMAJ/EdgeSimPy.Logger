"""Limits must hold even when all the requests arrive at the same time."""

import asyncio
import random
from collections import Counter
from urllib.parse import quote

import pytest
from sqlalchemy import NullPool, delete, func, select
from sqlalchemy.ext.asyncio import create_async_engine

from src.config.env import Config
from src.database.models.account_model import AccountModel
from src.database.models.limits_model import LimitsModel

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
    monkeypatch.setattr(Config, "MAX_RUNS_PER_DAY_OVERALL", 10**6)


async def flood(client, path, owner, json=None):
    responses = await asyncio.gather(
        *(client.post(path, json=json, headers=owner) for _ in range(AT_ONCE))
    )
    return Counter(response.status_code for response in responses)


async def new_run(client, owner, scenario):
    data = {"scenario_uuid": scenario, "algorithm": "ignis"}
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
    data = {"scenario_uuid": await new_scenario(client, owner), "algorithm": "ignis"}
    assert await flood(client, "/runs", owner, data) == {201: 6, 403: AT_ONCE - 6}


async def test_flood_of_starts(client, owner):
    scenario = await new_scenario(client, owner)
    runs = [await new_run(client, owner, scenario) for _ in range(6)]
    responses = await asyncio.gather(
        *(client.post(f"/runs/{run}/claim", headers=owner) for run in runs * 10)
    )
    assert sum(response.status_code == 200 for response in responses) == 2


async def test_deleting_runs_does_not_give_more_of_them(client, owner, monkeypatch):
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    started = (await client.get("/limits", headers=admin)).json()["runs_today"]
    monkeypatch.setattr(Config, "MAX_RUNS_PER_DAY_OVERALL", started + 3)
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
    assert "tomorrow" in claim.json()["detail"]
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


@pytest.fixture
async def changed_limits(client, owner, forget_changes):
    """An admin changes the limits, which until now were the ones of the environment."""
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    limits = (await client.get("/limits", headers=admin)).json()["limits"]
    limits["max_scenarios"] = 2
    response = await client.put("/limits", json=limits, headers=admin)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
async def forget_changes():
    """These tests share the database, and a change is for everyone."""
    engine = create_async_engine(Config.DATABASE.DB_URL, poolclass=NullPool)

    async def forget():
        async with engine.begin() as connection:
            await connection.execute(delete(LimitsModel))

    await forget()
    yield
    await forget()


async def test_changes_apply_at_once(client, owner, changed_limits):
    assert changed_limits["limits"]["max_scenarios"] == 2
    assert changed_limits["defaults"]["max_scenarios"] == 5
    assert str(changed_limits["changed_by"]) == owner["X-OWNER-ID"]
    assert (await usage(client, owner))["scenarios"] == {"used": 0, "limit": 2}
    assert await flood(client, "/scenarios", owner, {"name": "City"}) == {
        201: 2,
        403: AT_ONCE - 2,
    }


async def test_lower_limits_delete_nothing(client, owner, forget_changes):
    for _ in range(4):
        await new_scenario(client, owner)
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    limits = (await client.get("/limits", headers=admin)).json()["limits"]
    limits["max_scenarios"] = 0
    await client.put("/limits", json=limits, headers=admin)
    assert (await usage(client, owner))["scenarios"] == {"used": 4, "limit": 0}
    response = await client.post("/scenarios", json={"name": "City"}, headers=owner)
    assert response.status_code == 403


async def test_only_admins_see_and_change_limits(client, owner, forget_changes):
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    limits = (await client.get("/limits", headers=admin)).json()["limits"]
    assert (await client.get("/limits", headers=owner)).status_code == 403
    response = await client.put("/limits", json=limits, headers=owner)
    assert response.status_code == 403
    for wrong in ({**limits, "max_accounts": -1}, {"max_accounts": 5}):
        response = await client.put("/limits", json=wrong, headers=admin)
        assert response.status_code == 422


async def test_one_person_can_have_more(client, owner):
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    email = f"jo\u00e3o{owner['X-OWNER-ID']}@example.com"
    person = {**owner, "X-OWNER-EMAIL": quote(email)}
    grant = {"email": f" {email.upper()} ", "max_scenarios": 7}
    assert (await client.post("/grants", json=grant, headers=owner)).status_code == 403
    for scenarios in (7, 8):
        grant["max_scenarios"] = scenarios
        saved = await client.post("/grants", json=grant, headers=admin)
        assert saved.status_code == 200, saved.text
        assert saved.json()["max_scenarios"] == scenarios
    limits = await usage(client, person)
    assert limits["scenarios"]["limit"] == 8
    assert limits["saved_runs"]["limit"] == 6
    assert await flood(client, "/scenarios", person, {"name": "City"}) == {
        201: 8,
        403: AT_ONCE - 8,
    }

    path = f"/grants/{saved.json()['id']}"
    assert (await client.delete(path, headers=owner)).status_code == 403
    assert (await client.delete(path, headers=admin)).status_code == 204
    assert (await usage(client, person))["scenarios"] == {"used": 8, "limit": 5}


async def test_invited_people_enter_a_full_system(client, owner, monkeypatch):
    monkeypatch.setattr(Config, "MAX_ACCOUNTS", 0)
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    email = f"ana{owner['X-OWNER-ID']}@example.com"
    person = {**owner, "X-OWNER-EMAIL": email}
    assert (await client.post("/accounts/me", headers=person)).status_code == 403
    await client.post("/grants", json={"email": email}, headers=admin)
    known = {"X-OWNER-EMAIL": email}
    assert (await client.get("/accounts", headers=known)).json() == {"full": False}
    assert (await client.get("/accounts")).json() == {"full": True}
    assert (await client.post("/accounts/me", headers=person)).status_code == 204


ALGORITHM = {"name": "Mine", "code": "def algorithm(parameters):\n    pass\n"}


async def test_the_limit_of_algorithms_of_everyone(client, owner, forget_changes):
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    limits = (await client.get("/limits", headers=admin)).json()["limits"]
    limits["max_algorithms"] = 2
    await client.put("/limits", json=limits, headers=admin)
    assert await flood(client, "/algorithms", owner, ALGORITHM) == {
        201: 2,
        403: AT_ONCE - 2,
    }
    assert (await usage(client, owner))["algorithms"] == {"used": 2, "limit": 2}

    # Who doesn't know this limit yet doesn't change it
    del limits["max_algorithms"]
    changed = await client.put("/limits", json=limits, headers=admin)
    assert changed.json()["limits"]["max_algorithms"] == 2


async def test_an_own_limit_goes_back_to_the_one_of_everyone(
    client, owner, forget_changes
):
    email = f"own-{owner['X-OWNER-ID']}@example.com"
    person = {**owner, "X-OWNER-EMAIL": quote(email)}
    admin = {**owner, "X-OWNER-UNLIMITED": "true"}
    limits = (await client.get("/limits", headers=admin)).json()["limits"]

    async def limits_now():
        now = await usage(client, person)
        return now["algorithms"]["limit"], now["scenarios"]["limit"]

    async def give(**own):
        saved = await client.post(
            "/grants", json={"email": email, **own}, headers=admin
        )
        assert saved.status_code == 200, saved.text
        return saved.json()

    async def change_for_everyone(algorithms):
        data = {**limits, "max_algorithms": algorithms}
        await client.put("/limits", json=data, headers=admin)

    await change_for_everyone(4)
    await give(max_algorithms=9, max_scenarios=8)
    assert await limits_now() == (9, 8)
    await change_for_everyone(3)
    assert await limits_now() == (9, 8)

    grant = await give(max_scenarios=8)
    assert grant["max_algorithms"] is None
    assert await limits_now() == (3, 8)
    await change_for_everyone(6)
    assert await limits_now() == (6, 8)

    await client.delete(f"/grants/{grant['id']}", headers=admin)
    assert await limits_now() == (6, 5)
