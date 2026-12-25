"""Who can see, use and change what."""

import asyncio
import random
from uuid import uuid4

import pytest

from src.config.env import Config
from src.schemas.algorithm_schema import MAX_CODE_LENGTH

pytestmark = pytest.mark.anyio

CODE = "def algorithm(parameters):\n    pass\n"
KINDS = ("algorithms", "scenarios", "runs")


def someone(name: str, **headers) -> dict:
    number = random.randint(10**6, 10**12)
    return {
        "X-OWNER-ID": str(number),
        "X-OWNER-NAME": name,
        "X-OWNER-EMAIL": f"{name.lower()}{number}%40example.com",
        "X-OWNER-EMAIL-PROVEN": "true",
        **headers,
    }


def email_of(person: dict) -> str:
    return person["X-OWNER-EMAIL"].replace("%40", "@")


@pytest.fixture
def ana():
    return someone("Ana")


@pytest.fixture
def bia():
    return someone("Bia")


@pytest.fixture
def admin():
    return someone("Admin", **{"X-OWNER-UNLIMITED": "true"})


@pytest.fixture
async def things(client, ana):
    """One of each kind, all of Ana."""
    await client.post("/accounts/me", headers=ana)
    body = {"name": "Closest", "code": CODE}
    algorithm = (await client.post("/algorithms", json=body, headers=ana)).json()
    scenario = await client.post("/scenarios", json={"name": "City"}, headers=ana)
    body = {
        "scenario_uuid": scenario.json()["uuid"],
        "algorithm_uuid": algorithm["uuid"],
    }
    run = await client.post("/runs", json=body, headers=ana)
    assert run.status_code == 201
    return {"algorithms": algorithm, "scenarios": scenario.json(), "runs": run.json()}


async def share(client, kind, thing, person, visibility="private", emails=()):
    return await client.put(
        f"/{kind}/{thing['uuid']}/sharing",
        json={"visibility": visibility, "emails": list(emails)},
        headers=person,
    )


async def publish(client, kind, thing, person):
    """The algorithms wait for an admin."""
    if kind != "algorithms":
        return await share(client, kind, thing, person, "public")
    path = f"/algorithms/{thing['uuid']}/publication"
    asked = (await client.put(path, json={}, headers=person)).json()
    return await client.post(
        f"/publications/{asked['uuid']}/decision",
        json={"approved": True},
        headers=someone("Judge", **{"X-OWNER-UNLIMITED": "true"}),
    )


async def uuids(client, kind, person, **params):
    response = await client.get(f"/{kind}", params=params, headers=person)
    return [item["uuid"] for item in response.json()]


@pytest.mark.parametrize("kind", KINDS)
async def test_what_is_private_does_not_exist_for_others(client, things, kind, bia):
    path = f"/{kind}/{things[kind]['uuid']}"
    assert (await client.get(path, headers=bia)).status_code == 404
    assert (await client.get(f"{path}/sharing", headers=bia)).status_code == 404
    assert (await client.delete(path, headers=bia)).status_code == 404
    for scope in ("mine", "shared", "public", "available"):
        listed = await uuids(client, kind, bia, scope=scope, limit=100)
        assert things[kind]["uuid"] not in listed


@pytest.mark.parametrize("kind", KINDS)
async def test_shared_can_be_seen_but_not_changed(client, things, kind, ana, bia):
    thing, path = things[kind], f"/{kind}/{things[kind]['uuid']}"
    shared = await share(client, kind, thing, ana, emails=[f" {email_of(bia).upper()}"])
    assert shared.json() == {"visibility": "private", "emails": [email_of(bia)]}

    seen = (await client.get(path, headers=bia)).json()
    assert (seen["mine"], seen["owner_name"]) == (False, "Ana")
    # Neither the number nor the email of someone else
    assert seen["owner_email"] is None
    assert ana["X-OWNER-ID"] not in str(seen)
    assert await uuids(client, kind, bia, scope="shared") == [thing["uuid"]]
    assert thing["uuid"] not in await uuids(client, kind, bia)

    assert (await client.get(f"{path}/sharing", headers=bia)).status_code == 404
    assert (await share(client, kind, thing, bia, "public")).status_code == 404
    assert (await client.delete(path, headers=bia)).status_code == 404

    await share(client, kind, thing, ana)
    assert (await client.get(path, headers=bia)).status_code == 404


@pytest.mark.parametrize("kind", KINDS)
async def test_public_is_for_everyone_until_an_admin_closes_it(
    client, things, kind, ana, bia, admin
):
    thing, path = things[kind], f"/{kind}/{things[kind]['uuid']}"
    await publish(client, kind, thing, ana)
    assert (await client.get(path, headers=bia)).json()["visibility"] == "public"
    assert thing["uuid"] in await uuids(client, kind, bia, scope="public", limit=100)

    assert (await share(client, kind, thing, admin, "public")).status_code == 404
    closed = await share(client, kind, thing, admin, emails=["x@example.com"])
    assert closed.json() == {"visibility": "private", "emails": []}
    assert (await client.get(path, headers=bia)).status_code == 404


@pytest.mark.parametrize("kind", KINDS)
async def test_admins_see_and_search_everyones(client, things, kind, ana, bia, admin):
    params = {"scope": "everyone", "search": email_of(ana)}
    assert await uuids(client, kind, admin, **params) == [things[kind]["uuid"]]
    seen = await client.get(f"/{kind}/{things[kind]['uuid']}", headers=admin)
    assert seen.json()["owner_email"] == email_of(ana)
    # Seeing is not changing
    path = f"/{kind}/{things[kind]['uuid']}"
    assert (await client.delete(path, headers=admin)).status_code == 404

    refused = await client.get(f"/{kind}", params=params, headers=bia)
    assert refused.status_code == 403


async def test_an_email_not_proven_opens_nothing(client, things, ana, bia):
    await share(client, "algorithms", things["algorithms"], ana, emails=[email_of(bia)])
    path = f"/algorithms/{things['algorithms']['uuid']}"
    not_proven = {**bia, "X-OWNER-EMAIL-PROVEN": "false"}
    assert (await client.get(path, headers=not_proven)).status_code == 404
    # Also when the caller forgets to say it
    del not_proven["X-OWNER-EMAIL-PROVEN"]
    assert (await client.get(path, headers=not_proven)).status_code == 404
    assert (await client.get(path, headers=bia)).status_code == 200


async def test_the_search_finds_part_of_the_name_only_in_the_scope(client, things, bia):
    assert await uuids(client, "algorithms", bia, search="osest") == []
    assert await uuids(client, "algorithms", bia, search="%", scope="public") == []


# Versions


async def save(client, person, algorithm, code, version, note=""):
    return await client.post(
        f"/algorithms/{algorithm['uuid']}/versions",
        json={"code": code, "note": note, "based_on_version": version},
        headers=person,
    )


async def test_versions_are_kept_as_they_were(client, things, ana):
    algorithm = things["algorithms"]
    saved = await save(client, ana, algorithm, CODE + "# 2", 1, "Better")
    assert saved.json()["latest_version"] == 2
    # Without changes there is nothing to save
    assert (await save(client, ana, algorithm, CODE + "# 2", 2)).json()[
        "latest_version"
    ] == 2

    path = f"/algorithms/{algorithm['uuid']}/versions"
    versions = (await client.get(path, headers=ana)).json()
    assert [(v["number"], v["note"]) for v in versions] == [(2, "Better"), (1, "")]
    assert (await client.get(f"{path}/1", headers=ana)).json()["code"] == CODE
    assert (await client.get(f"{path}/3", headers=ana)).status_code == 404


async def test_simultaneous_saves_do_not_lose_changes(client, things, ana):
    responses = await asyncio.gather(
        *(save(client, ana, things["algorithms"], f"{CODE}# {i}", 1) for i in range(8))
    )
    assert sorted(r.status_code for r in responses) == [201] + [409] * 7


async def test_only_the_owner_saves_versions(client, things, ana, bia, admin):
    algorithm = things["algorithms"]
    await publish(client, "algorithms", algorithm, ana)
    for person in (bia, admin):
        assert (await save(client, person, algorithm, "x", 1)).status_code == 404
        renamed = await client.patch(
            f"/algorithms/{algorithm['uuid']}", json={"name": "x"}, headers=person
        )
        assert renamed.status_code == 404


@pytest.mark.parametrize("code", ["", "a\0b", "x" * (MAX_CODE_LENGTH + 1)])
async def test_what_is_not_code_is_refused(client, ana, code):
    body = {"name": "x", "code": code}
    response = await client.post("/algorithms", json=body, headers=ana)
    assert response.status_code == 422


async def test_the_limit_of_algorithms_holds(client, ana, monkeypatch):
    monkeypatch.setattr(Config, "MAX_ALGORITHMS", 3)
    body = {"name": "x", "code": CODE}
    responses = await asyncio.gather(
        *(client.post("/algorithms", json=body, headers=ana) for _ in range(20))
    )
    assert sorted(r.status_code for r in responses) == [201] * 3 + [403] * 17


# Runs


async def test_a_run_says_its_version_whatever_happens_later(client, things, ana):
    algorithm, run = things["algorithms"], things["runs"]
    assert (run["algorithm"], run["algorithm_name"]) == ("custom", "Closest")
    await save(client, ana, algorithm, CODE + "# 2", 1)
    code = (await client.get(f"/runs/{run['uuid']}/algorithm", headers=ana)).json()
    assert code == {"name": "Closest", "version": 1, "code": CODE}

    await client.delete(f"/algorithms/{algorithm['uuid']}", headers=ana)
    kept = (await client.get(f"/runs/{run['uuid']}", headers=ana)).json()
    assert (kept["algorithm_name"], kept["algorithm_version"]) == ("Closest", 1)
    gone = await client.get(f"/runs/{run['uuid']}/algorithm", headers=ana)
    assert gone.status_code == 404


async def test_others_run_what_they_can_see(client, things, ana, bia):
    body = {
        "scenario_uuid": things["scenarios"]["uuid"],
        "algorithm_uuid": things["algorithms"]["uuid"],
    }
    assert (await client.post("/runs", json=body, headers=bia)).status_code == 404
    await share(client, "scenarios", things["scenarios"], ana, emails=[email_of(bia)])
    assert (await client.post("/runs", json=body, headers=bia)).status_code == 404
    await publish(client, "algorithms", things["algorithms"], ana)
    run = await client.post("/runs", json=body, headers=bia)
    assert run.status_code == 201

    # Closed again before it starts
    await share(client, "algorithms", things["algorithms"], ana)
    path = f"/runs/{run.json()['uuid']}/algorithm"
    assert (await client.get(path, headers=bia)).status_code == 404


async def test_a_shared_run_does_not_share_its_code(client, things, ana, bia):
    run = things["runs"]
    await share(client, "runs", run, ana, emails=[email_of(bia)])
    assert (await client.get(f"/runs/{run['uuid']}", headers=bia)).status_code == 200
    path = f"/runs/{run['uuid']}/algorithm"
    assert (await client.get(path, headers=bia)).status_code == 404
    claimed = await client.post(f"/runs/{run['uuid']}/claim", headers=bia)
    assert claimed.status_code == 404


async def test_a_version_that_does_not_exist_can_not_run(client, things, ana):
    body = {
        "scenario_uuid": things["scenarios"]["uuid"],
        "algorithm_uuid": things["algorithms"]["uuid"],
        "algorithm_version": 9,
    }
    assert (await client.post("/runs", json=body, headers=ana)).status_code == 404
    body.update(algorithm_uuid=str(uuid4()), algorithm_version=1)
    assert (await client.post("/runs", json=body, headers=ana)).status_code == 404


async def test_addresses_of_files_say_nothing_about_who(client, things, ana):
    paths = [things["scenarios"]["file_path"], things["runs"]["trace_path"]]
    assert not any(ana["X-OWNER-ID"] in path for path in paths)
