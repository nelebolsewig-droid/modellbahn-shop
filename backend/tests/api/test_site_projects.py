"""Projects on /projekte: the staff keep them in the Stellwerk, the shop shows them."""

from httpx import AsyncClient

from tests.api.helpers import SHOP, assert_problem

PROJECTS = "/api/v1/admin/projects"
KRAN = {"name": "Eisenbahndrehkran EDK 6", "scales": ["H0", " TT ", "H0"], "stage": "probedruck"}


async def test_staff_keep_projects_and_the_shop_shows_them(
    staff_client: AsyncClient, client: AsyncClient
) -> None:
    created = await staff_client.post(PROJECTS, json=KRAN)
    assert created.status_code == 201, created.text
    kran = created.json()
    assert kran["scales"] == ["H0", "TT"]
    idea = await staff_client.post(PROJECTS, json={"name": "Skl 25", "stage": "idee"})
    assert idea.status_code == 201

    shown = await client.get(f"{SHOP}/projects")
    assert shown.headers["cache-control"] == "public, max-age=60"
    assert [p["name"] for p in shown.json()["items"]] == ["Eisenbahndrehkran EDK 6", "Skl 25"]

    changed = await staff_client.put(
        f"{PROJECTS}/{idea.json()['id']}",
        json={"name": "Skl 25", "stage": "bald", "timing": "Frühjahr 2027"},
    )
    assert changed.json()["timing"] == "Frühjahr 2027"
    shown = await client.get(f"{SHOP}/projects")
    assert [p["name"] for p in shown.json()["items"]] == ["Skl 25", "Eisenbahndrehkran EDK 6"]

    assert (await staff_client.delete(f"{PROJECTS}/{kran['id']}")).status_code == 204
    assert_problem(await staff_client.delete(f"{PROJECTS}/{kran['id']}"), 404, "project_not_found")
    assert len((await staff_client.get(PROJECTS)).json()["items"]) == 1


async def test_checks_the_name(staff_client: AsyncClient) -> None:
    response = await staff_client.post(PROJECTS, json={**KRAN, "name": "  "})
    body = assert_problem(response, 422, "validation_failed")
    assert body["errors"][0]["field"] == "name"


async def test_packers_keep_out(packer_client: AsyncClient) -> None:
    assert_problem(await packer_client.get(PROJECTS), 403, "insufficient_role")
