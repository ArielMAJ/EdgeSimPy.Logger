"""The algorithms that come with the system, and the tips that each person closed."""

import asyncio
from uuid import uuid4

import pytest

from tests.e2e.entrypoints.test_sharing import (  # noqa: F401
    admin,
    ana,
    bia,
    someone,
)

pytestmark = pytest.mark.anyio

PAPER = {
    "title": "The closest",
    "authors": "Ana Souza",
    "url": "https://doi.org/10.1/2",
}


@pytest.fixture
def example():
    """Another in each test, as they stay in the database."""
    return {
        "id": f"t{uuid4().hex[:12]}",
        "name": "Closest",
        "description": "The closest server.",
        "paper": PAPER,
        "version": 2,
        "code": "def algorithm(parameters): ...",
    }


async def keep(client, *examples):
    response = await client.put("/algorithms/standard", json=list(examples))
    assert response.status_code == 204


async def find(client, example, person, scope="standard"):
    response = await client.get(
        "/algorithms", params={"scope": scope, "limit": 100}, headers=person
    )
    found = [it for it in response.json() if it["standard"] == example["id"]]
    return found[0] if found else None


async def test_they_are_of_nobody_and_open_for_everyone(
    client, example, ana, bia
):  # noqa: F811
    await keep(client, example)
    one = await find(client, example, ana)
    assert one["mine"] is False and one["owner_name"] == ""
    assert one["visibility"] == "public" and one["latest_version"] == 2
    assert one["paper"] == {**PAPER, "abstract": ""}
    # With their own list, they aren't among the ones that people saved
    assert await find(client, example, ana, "available") is None
    assert await find(client, example, ana, "mine") is None

    path = f"/algorithms/{one['uuid']}"
    assert (await client.get(path, headers=bia)).status_code == 200
    code = await client.get(f"{path}/versions/2", headers=bia)
    assert code.json()["code"] == example["code"]


async def test_they_say_the_license_of_the_code_of_others(client, example, ana):  # noqa: F811
    source = "https://github.com/someone/algorithms"
    await keep(client, {**example, "license": "GPL-3.0", "source_url": source})
    one = await find(client, example, ana)
    assert (one["license"], one["source_url"]) == ("GPL-3.0", source)

    # The simulator had this one before
    moved = {**example, "id": f"{example['id']}m"}
    await keep(client, moved)
    assert (await find(client, moved, ana))["license"] is None
    await keep(
        client,
        {**moved, "version": 3, "code": "x = 1", "license": "GPL-3.0", "source_url": source}
    )
    one = await find(client, moved, ana)
    assert (one["license"], one["source_url"]) == ("GPL-3.0", source)
    assert one["standard_version"] == 3
    # Another number for the same code isn't a version
    await keep(client, {**moved, "version": 4, "code": "x = 1", "license": None})
    one = await find(client, moved, ana)
    assert (one["latest_version"], one["license"]) == (3, None)

    for wrong in ("javascript:alert(1)", "http://example.com", 'https://a.b/"x'):
        body = [{**example, "source_url": wrong}]
        response = await client.put("/algorithms/standard", json=body)
        assert response.status_code == 422, wrong


async def test_what_is_about_the_code_changes_without_another_version(
    client, example, ana, admin  # noqa: F811
):
    await keep(client, example)
    one = await find(client, example, ana)
    assert (one["is_instant"], one["license"], one["source_url"]) == (False, None, None)
    path = f"/algorithms/{one['uuid']}"
    await client.patch(path, json={"name": "By an admin"}, headers=admin)

    source = "https://github.com/someone/algorithms"
    about = {"is_instant": True, "license": "GPL-3.0", "source_url": source}
    await keep(client, {**example, **about})
    one = await find(client, example, ana)
    assert {name: one[name] for name in about} == about
    assert (one["name"], one["latest_version"]) == ("By an admin", 2)
    # An older Orch, which doesn't know them
    await keep(client, example)
    one = await find(client, example, ana)
    assert {name: one[name] for name in about} == about


async def test_a_copy_is_instant_when_the_original_is(client, example, ana, bia):  # noqa: F811
    await keep(client, {**example, "is_instant": True})
    origin = (await find(client, example, ana))["uuid"]

    async def copy(person, uuid, name="Another name"):
        body = {"name": name, "code": "x = 1", "based_on_uuid": uuid}
        made = await client.post("/algorithms", json=body, headers=person)
        assert made.status_code == 201
        return made.json()

    mine = await copy(ana, origin)
    assert mine["is_instant"] is True
    assert (await copy(ana, mine["uuid"]))["is_instant"] is True
    # The name says nothing, and what bia can't see isn't told
    assert (await copy(ana, None, "Thea (instant)"))["is_instant"] is False
    assert (await copy(bia, mine["uuid"]))["is_instant"] is False


async def test_runs_say_if_their_algorithm_is_instant(client, example, ana):  # noqa: F811
    await keep(client, {**example, "is_instant": True})
    normal = {**example, "id": f"{example['id']}n"}
    await keep(client, normal)
    scenario = (
        await client.post("/scenarios", json={"name": "City"}, headers=ana)
    ).json()
    for one, expected in ((example, True), (normal, False)):
        uuid = (await find(client, one, ana))["uuid"]
        # The first runs only have the id
        for which in ({"algorithm_uuid": uuid}, {"algorithm": one["id"]}):
            body = {
                "scenario_uuid": scenario["uuid"],
                "algorithm_version": one["version"],
                **which,
            }
            made = await client.post("/runs", json=body, headers=ana)
            assert made.status_code == 201
            path = f"/runs/{made.json()['uuid']}"
            for run in (made.json(), (await client.get(path, headers=ana)).json()):
                assert run["is_instant"] is expected
                assert run["algorithm_standard"] == one["id"]
            code = await client.get(f"{path}/algorithm", headers=ana)
            assert code.json()["code"] == one["code"]
            await client.delete(path, headers=ana)


async def test_only_admins_change_them(client, example, ana, admin):  # noqa: F811
    await keep(client, example)
    path = f"/algorithms/{(await find(client, example, ana))['uuid']}"
    changes = [
        ("PATCH", path, {"name": "Mine now"}),
        ("POST", f"{path}/versions", {"code": "x = 1", "based_on_version": 2}),
        ("PUT", f"{path}/sharing", {"visibility": "private"}),
        ("PUT", f"{path}/publication", {"title": "Another"}),
        ("DELETE", path, None),
    ]
    for method, address, data in changes:
        refused = await client.request(method, address, json=data, headers=ana)
        assert refused.status_code == 404, (method, address)
    for method, address, data in changes[:1] + changes[3:4]:
        done = await client.request(method, address, json=data, headers=admin)
        assert done.status_code in (200, 201), (method, address)
    changed = await find(client, example, ana)
    assert changed["name"] == "Mine now"
    assert changed["paper"]["title"] == "Another"
    # Its code only changes where it comes from. For something else there are copies
    method, address, data = changes[1]
    refused = await client.request(method, address, json=data, headers=admin)
    assert refused.status_code == 409 and "Make a copy" in refused.json()["detail"]
    assert changed["latest_version"] == changed["standard_version"] == 2
    # It would come back alone, so it is hidden instead
    refused = await client.delete(path, headers=admin)
    assert refused.status_code == 409


async def test_a_hidden_one_is_only_for_admins(
    client, example, ana, admin
):  # noqa: F811
    await keep(client, example)
    path = f"/algorithms/{(await find(client, example, ana))['uuid']}"
    for visibility, status in (("private", 404), ("public", 200)):
        done = await client.put(
            f"{path}/sharing", json={"visibility": visibility}, headers=admin
        )
        assert done.status_code == 200
        await keep(client, example)
        assert (await client.get(path, headers=ana)).status_code == status
        assert bool(await find(client, example, ana)) is (status == 200)
        assert await find(client, example, admin)
        # Who has no login, as chats that ask for the preview of a link
        nobody = {"X-OWNER-ID": "0"}
        assert (await client.get(path, headers=nobody)).status_code == status


async def test_news_arrive_without_replacing_what_an_admin_wrote(
    client, example, ana, admin  # noqa: F811
):
    # Many instances find out together
    await asyncio.gather(*(keep(client, example) for _ in range(5)))
    await client.patch(
        f"/algorithms/{(await find(client, example, ana))['uuid']}",
        json={"description": "By an admin"},
        headers=admin,
    )
    await keep(client, {**example, "version": 3, "code": "new = 1", "name": "Other"})
    # An older simulator that is still running
    await keep(client, example)
    one = await find(client, example, ana)
    assert (one["latest_version"], one["standard_version"]) == (3, 3)
    assert (one["name"], one["description"]) == ("Closest", "By an admin")

    path = f"/algorithms/{one['uuid']}/versions"
    kept = (await client.get(path, headers=ana)).json()
    assert [version["number"] for version in kept] == [3, 2]


async def test_closed_tips_are_of_each_person(client, ana, bia):  # noqa: F811
    for tip in ("editor", "algorithms", "editor"):
        done = await client.post("/closed-tips", json={"tip": tip}, headers=ana)
        assert done.status_code == 204
    assert (await client.get("/closed-tips", headers=ana)).json() == [
        "algorithms",
        "editor",
    ]
    assert (await client.get("/closed-tips", headers=bia)).json() == []
    for wrong in ("A,b", "", "a" * 61, "../limits"):
        refused = await client.post("/closed-tips", json={"tip": wrong}, headers=ana)
        assert refused.status_code == 422, wrong
    await client.delete("/closed-tips", headers=ana)
    assert (await client.get("/closed-tips", headers=ana)).json() == []


async def test_nobody_fills_the_database_with_tips(client, ana):  # noqa: F811
    for number in range(205):
        await client.post(
            "/closed-tips", json={"tip": f"t{number}"}, headers=ana
        )
    assert len((await client.get("/closed-tips", headers=ana)).json()) == 200
