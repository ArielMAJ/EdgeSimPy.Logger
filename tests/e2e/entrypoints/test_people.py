"""Admins find people by what they know about them."""

import random
from urllib.parse import quote

import pytest

pytestmark = pytest.mark.anyio


@pytest.fixture
async def person(client):
    number = random.randint(10**6, 10**12)
    headers = {
        "X-OWNER-ID": str(number),
        "X-OWNER-EMAIL": f"joao_{number}@example.com",
        "X-OWNER-NAME": quote(f"Jo\u00e3o 100% {number}"),
    }
    assert (await client.post("/accounts/me", headers=headers)).status_code == 204
    return headers


@pytest.fixture
def admin():
    return {"X-OWNER-ID": "1", "X-OWNER-UNLIMITED": "true"}


async def search(client, admin, text):
    response = await client.get("/people", params={"search": text}, headers=admin)
    assert response.status_code == 200, response.text
    return response.json()


async def test_search(client, person, admin):
    number = person["X-OWNER-ID"]
    for text in (
        number,
        f"JOAO_{number}@",
        f"jo\u00e3o 100% {number}",
        f" {number}@example ",
    ):
        [found] = await search(client, admin, text)
        assert found["id"] == int(number)
        assert found["name"] == f"Jo\u00e3o 100% {number}"
    # They are normal characters here, and not "anything"
    assert not await search(client, admin, f"joao%{number}")
    assert not await search(client, admin, "9" * 40)
    assert len(await search(client, admin, "")) > 0


async def test_new_name_is_remembered(client, person, admin):
    changed = {**person, "X-OWNER-NAME": "Ana Lima"}
    await client.post("/accounts/me", headers=changed)
    # Without it, what is known stays
    await client.post("/accounts/me", headers={"X-OWNER-ID": person["X-OWNER-ID"]})
    [found] = await search(client, admin, person["X-OWNER-EMAIL"])
    assert found["name"] == "Ana Lima"


async def test_only_admins(client, person):
    assert (await client.get("/people", headers=person)).status_code == 403
