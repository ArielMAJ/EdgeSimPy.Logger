"""Asking to show an algorithm to everyone, with its paper."""

import asyncio
from uuid import uuid4

import pytest

from tests.e2e.entrypoints.test_sharing import (  # noqa: F401
    CODE,
    admin,
    ana,
    bia,
    email_of,
    share,
    someone,
    things,
    uuids,
)

pytestmark = pytest.mark.anyio

PAPER = {
    "url": "https://doi.org/10.1000/182",
    "title": "The closest server",
    "authors": "Ana Souza, Bia Lima",
    "abstract": "It is the closest one.\nWith two lines.",
}


@pytest.fixture
def algorithm(things):  # noqa: F811
    return things["algorithms"]


async def ask(client, algorithm, person, **changes):
    path = f"/algorithms/{algorithm['uuid']}/publication"
    return await client.put(path, json={**PAPER, **changes}, headers=person)


async def decide(client, request, person, approved=True, reason=""):
    return await client.post(
        f"/publications/{request['uuid']}/decision",
        json={"approved": approved, "reason": reason},
        headers=person,
    )


async def seen(client, algorithm, person):
    return await client.get(f"/algorithms/{algorithm['uuid']}", headers=person)


async def listed(client, person):
    found = set()
    for scope in ("public", "available", "shared"):
        response = await client.get(
            "/algorithms", params={"scope": scope, "limit": 100}, headers=person
        )
        found |= {item["uuid"] for item in response.json()}
    return found


async def waiting(client, person):
    found, offset = [], 0
    while page := (
        await client.get(
            "/publications", params={"limit": 100, "offset": offset}, headers=person
        )
    ).json():
        found += page
        offset += 100
    return found


async def test_everyone_sees_it_after_an_admin_approves(
    client, algorithm, ana, bia, admin  # noqa: F811
):
    # Not even its owner can skip it
    refused = await share(client, "algorithms", algorithm, ana, "public")
    assert refused.status_code == 409
    request = (await ask(client, algorithm, ana)).json()
    assert (request["status"], request["paper"]) == ("pending", PAPER)
    # Meanwhile it opens by its address, and isn't in the list of everyone
    for person in (ana, bia):
        opened = (await seen(client, algorithm, person)).json()
        assert (opened["waiting"], opened["paper"]) == (True, PAPER)
        assert opened["visibility"] == "private"
    code = await client.get(f"/algorithms/{algorithm['uuid']}/versions/1", headers=bia)
    assert code.status_code == 200
    assert algorithm["uuid"] not in await listed(client, bia)

    [mine] = [r for r in await waiting(client, admin) if r["uuid"] == request["uuid"]]
    assert mine["algorithm_uuid"] == algorithm["uuid"]
    assert (mine["owner_name"], mine["owner_email"]) == ("Ana", email_of(ana))

    decided = (await decide(client, request, admin)).json()
    assert decided["status"] == "approved"
    public = (await seen(client, algorithm, bia)).json()
    assert not public["waiting"]
    assert algorithm["uuid"] in await listed(client, bia)
    assert (public["visibility"], public["paper"]) == ("public", PAPER)
    assert request["uuid"] not in [r["uuid"] for r in await waiting(client, admin)]
    # Twice is once
    assert (await decide(client, request, admin, False)).status_code == 404


async def test_a_refusal_says_why_only_to_its_owner(
    client, algorithm, ana, bia, admin  # noqa: F811
):
    request = (await ask(client, algorithm, ana)).json()
    await decide(client, request, admin, False, "The link doesn't open.")
    assert (await seen(client, algorithm, bia)).status_code == 404
    path = f"/algorithms/{algorithm['uuid']}/publication"
    last = (await client.get(path, headers=ana)).json()
    assert (last["status"], last["reason"]) == ("refused", "The link doesn't open.")
    assert (await client.get(path, headers=bia)).status_code == 404
    await share(client, "algorithms", algorithm, ana, emails=[email_of(bia)])
    assert (await client.get(path, headers=bia)).status_code == 404
    # And can ask again
    assert (await ask(client, algorithm, ana)).json()["status"] == "pending"


async def test_the_link_closes_when_the_request_is_cancelled(
    client, algorithm, ana, bia  # noqa: F811
):
    await ask(client, algorithm, ana)
    assert (await seen(client, algorithm, bia)).status_code == 200
    path = f"/algorithms/{algorithm['uuid']}"
    # Opening isn't changing, and doesn't tell with whom it was shared
    assert (await client.patch(path, json={"name": "x"}, headers=bia)).status_code == 404
    assert (await client.get(f"{path}/sharing", headers=bia)).status_code == 404
    await client.delete(f"{path}/publication", headers=ana)
    assert (await seen(client, algorithm, bia)).status_code == 404


async def test_nobody_approves_what_changed_meanwhile(
    client, algorithm, ana, admin  # noqa: F811
):
    first = (await ask(client, algorithm, ana)).json()
    second = (await ask(client, algorithm, ana, title="Another one")).json()
    assert (await decide(client, first, admin)).status_code == 404
    assert (await decide(client, second, admin)).status_code == 200
    # The paper of a public one stays until the new one is approved
    third = (await ask(client, algorithm, ana, title="A third")).json()
    paper = (await seen(client, algorithm, ana)).json()["paper"]
    assert paper["title"] == "Another one"
    path = f"/algorithms/{algorithm['uuid']}/publication"
    assert (await client.delete(path, headers=ana)).status_code == 204
    assert (await decide(client, third, admin)).status_code == 404


async def test_only_admins_decide_and_only_owners_ask(
    client, algorithm, ana, bia, admin  # noqa: F811
):
    assert (await ask(client, algorithm, bia)).status_code == 404
    assert (await ask(client, algorithm, admin)).status_code == 404
    request = (await ask(client, algorithm, ana)).json()
    for person in (ana, bia):
        assert (await decide(client, request, person)).status_code == 403
        response = await client.get("/publications", headers=person)
        assert response.status_code == 403
    assert (await decide(client, {"uuid": uuid4()}, admin)).status_code == 404


async def test_admins_do_not_wait_for_themselves(client, admin, bia):  # noqa: F811
    body = {"name": "Mine", "code": CODE}
    mine = (await client.post("/algorithms", json=body, headers=admin)).json()
    assert (await ask(client, mine, admin)).json()["status"] == "approved"
    assert (await seen(client, mine, bia)).json()["visibility"] == "public"


async def test_only_one_waits_for_each_algorithm(
    client, algorithm, ana, admin  # noqa: F811
):
    asked = await asyncio.gather(*(ask(client, algorithm, ana) for _ in range(6)))
    assert {response.status_code for response in asked} == {200}
    mine = [
        r
        for r in await waiting(client, admin)
        if r["algorithm_uuid"] == algorithm["uuid"]
    ]
    assert len(mine) == 1
    await client.delete(f"/algorithms/{algorithm['uuid']}", headers=ana)
    assert (await decide(client, mine[0], admin)).status_code == 404


@pytest.mark.parametrize(
    "wrong",
    [
        {"url": "javascript:alert(1)"},
        {"url": "https://a.example/ <b>"},
        {"url": "https://" + "a" * 500},
        {"title": "x" * 301},
        {"abstract": "x" * 5001},
        {"abstract": "a\0b"},
    ],
)
async def test_strange_papers_are_refused(client, algorithm, ana, wrong):  # noqa: F811
    assert (await ask(client, algorithm, ana, **wrong)).status_code == 422
