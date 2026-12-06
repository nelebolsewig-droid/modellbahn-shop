"""Help topics ("Hilfestellung") and the photos of projects and help topics."""

from typing import Final
from uuid import UUID, uuid4

from httpx import AsyncClient

from tests.api.helpers import MEDIA, SHOP, assert_problem
from tests.conftest import Deliver
from tests.media_support import InMemoryMediaStorage, photo, sha256

HELP: Final = "/api/v1/admin/help-topics"
PROJECTS: Final = "/api/v1/admin/projects"


async def upload(staff: AsyncClient, storage: InMemoryMediaStorage, width: int) -> str:
    data = photo(width, 600)
    ticket = (
        await staff.post(
            f"{MEDIA}/uploads",
            json={
                "filename": "schritt.jpg",
                "mime_type": "image/jpeg",
                "size_bytes": len(data),
                "sha256": sha256(data),
                "studio": False,
            },
        )
    ).json()
    asset_id: str = ticket["asset"]["id"]
    storage.upload(UUID(asset_id), data)
    await staff.post(f"{MEDIA}/{asset_id}/complete")
    return asset_id


async def test_staff_write_help_and_the_shop_shows_the_published(
    staff_client: AsyncClient,
    client: AsyncClient,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> None:
    first = await upload(staff_client, media_storage, 800)
    second = await upload(staff_client, media_storage, 900)
    created = await staff_client.post(
        HELP,
        json={
            "title": " Teile vom Druckträger lösen ",
            "summary": "Ohne dass etwas bricht",
            "text": "Erst einweichen.\n\nDann vorsichtig lösen.",
            "photo_ids": [second, first, second],
            "published": True,
        },
    )
    assert created.status_code == 201, created.text
    topic = created.json()
    assert topic["title"] == "Teile vom Druckträger lösen"
    # In the order given, each once; staff see them while they are being prepared.
    assert [p["asset_id"] for p in topic["photos"]] == [second, first]
    draft = await staff_client.post(HELP, json={"title": "Lackieren"})
    assert draft.status_code == 201

    # The shop waits for the sizes and shows only what is published.
    shown = (await client.get(f"{SHOP}/help-topics")).json()["items"]
    assert [(t["title"], t["photos"]) for t in shown] == [("Teile vom Druckträger lösen", [])]
    await deliver()
    one = await client.get(f"{SHOP}/help-topics/{topic['id']}")
    assert [p["width"] for p in one.json()["photos"]] == [900, 800]
    assert_problem(
        await client.get(f"{SHOP}/help-topics/{draft.json()['id']}"), 404, "help_topic_not_found"
    )

    assert one.json()["photo_layout"] == "below"
    beside = await staff_client.put(
        f"{HELP}/{topic['id']}",
        json={"title": "Teile vom Druckträger lösen", "photo_layout": "beside", "published": True},
    )
    assert beside.json()["photo_layout"] == "beside"
    odd = await staff_client.put(
        f"{HELP}/{topic['id']}", json={"title": "x", "photo_layout": "top"}
    )
    assert_problem(odd, 422, "validation_failed")

    changed = await staff_client.put(
        f"{HELP}/{topic['id']}", json={"title": "Lösen", "photo_ids": [first]}
    )
    assert changed.json()["published"] is False
    assert changed.json()["photo_layout"] == "below"
    assert [p["asset_id"] for p in changed.json()["photos"]] == [first]
    assert (await client.get(f"{SHOP}/help-topics")).json()["items"] == []
    assert len((await staff_client.get(HELP)).json()["items"]) == 2

    assert (await staff_client.delete(f"{HELP}/{topic['id']}")).status_code == 204
    assert_problem(await staff_client.delete(f"{HELP}/{topic['id']}"), 404, "help_topic_not_found")


async def test_unknown_photos_and_empty_titles_are_refused(staff_client: AsyncClient) -> None:
    unknown = await staff_client.post(HELP, json={"title": "Kleben", "photo_ids": [str(uuid4())]})
    assert_problem(unknown, 404, "photo_not_found")
    empty = await staff_client.post(HELP, json={"title": "  "})
    assert assert_problem(empty, 422, "validation_failed")["errors"][0]["field"] == "title"


async def test_projects_carry_photos(
    staff_client: AsyncClient,
    client: AsyncClient,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> None:
    asset = await upload(staff_client, media_storage, 1000)
    created = await staff_client.post(
        PROJECTS,
        json={"name": "EDK 6", "stage": "probedruck", "note": "Bald", "photo_ids": [asset]},
    )
    assert created.status_code == 201, created.text
    await deliver()
    shown = (await client.get(f"{SHOP}/projects")).json()["items"][0]
    assert [p["asset_id"] for p in shown["photos"]] == [asset]
    unknown = await staff_client.put(
        f"{PROJECTS}/{created.json()['id']}",
        json={"name": "EDK 6", "stage": "bald", "photo_ids": [str(uuid4())]},
    )
    assert_problem(unknown, 404, "photo_not_found")


async def test_packers_keep_out(packer_client: AsyncClient) -> None:
    assert_problem(await packer_client.get(HELP), 403, "insufficient_role")
