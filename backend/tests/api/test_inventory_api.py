"""The inventory API: locations, units, scans, pick lists, labels, availability, articles."""

import csv
import io
from io import BytesIO
from typing import Any
from uuid import UUID, uuid4
from zipfile import ZipFile

import pytest
from httpx import AsyncClient
from PIL import Image

from modellbahn.modules.catalog.application.services import CatalogService, ProductDetails
from modellbahn.modules.inventory.application.units import UnitService
from modellbahn.modules.media.application.services import MediaService
from tests.api.helpers import SHOP, assert_problem
from tests.conftest import Deliver
from tests.media_support import InMemoryMediaStorage
from tests.sales_support import shop_product, variant_id

INVENTORY = "/api/v1/admin/inventory"


@pytest.fixture
async def product(
    catalog: CatalogService,
    media: MediaService,
    media_storage: InMemoryMediaStorage,
    deliver: Deliver,
) -> ProductDetails:
    return await shop_product(catalog, media, media_storage, deliver, made_to_order=False)


@pytest.fixture
def painted(product: ProductDetails) -> UUID:
    return variant_id(product, "H0", "painted")


async def build_store(staff: AsyncClient) -> None:
    for body in (
        {"segment": "LAGER", "kind": "site", "name": "Werkstatt"},
        {"parent_code": "LAGER", "segment": "R01", "kind": "shelf", "name": "Regal 1"},
        {"parent_code": "R01", "segment": "F01", "kind": "compartment"},
    ):
        response = await staff.post(f"{INVENTORY}/locations", json=body)
        assert response.status_code == 201, response.text


async def scan(
    staff: AsyncClient, raw: str, mode: str, *, quantity: int = 1, **context: str
) -> dict[str, Any]:
    response = await staff.post(
        f"{INVENTORY}/scans",
        json={
            "scan_id": str(uuid4()),
            "raw": raw,
            "mode": mode,
            "source": "camera",
            "context": context,
            "quantity": quantity,
        },
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


class TestLocations:
    async def test_build_rename_look_inside_and_remove(self, staff_client: AsyncClient) -> None:
        await build_store(staff_client)
        tree = (await staff_client.get(f"{INVENTORY}/locations")).json()["items"]
        assert [(n["code"], n["path"], n["holds_goods"]) for n in tree] == [
            ("LAGER", "LAGER", False),
            ("R01", "LAGER.R01", False),
            ("R01-F01", "LAGER.R01.F01", True),
        ]
        renamed = await staff_client.patch(f"{INVENTORY}/locations/r01", json={"name": "Fenster"})
        assert renamed.json()["name"] == "Fenster"
        inside = (await staff_client.get(f"{INVENTORY}/locations/R01")).json()
        assert [c["code"] for c in inside["children"]] == ["R01-F01"]
        assert [a["code"] for a in inside["ancestors"]] == ["LAGER"]
        assert (await staff_client.delete(f"{INVENTORY}/locations/R01-F01")).status_code == 204
        # Empty: the whole store goes, with everything below it.
        assert (await staff_client.delete(f"{INVENTORY}/locations/LAGER")).status_code == 204
        assert (await staff_client.get(f"{INVENTORY}/locations")).json()["items"] == []

    async def test_refusals(self, staff_client: AsyncClient) -> None:
        await build_store(staff_client)
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/locations",
                json={"parent_code": "LAGER", "segment": "R01", "kind": "shelf"},
            ),
            409,
            "location_code_taken",
        )
        body = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/locations",
                json={"parent_code": "LAGER", "segment": "X1", "kind": "box"},
            ),
            422,
            "validation_failed",
        )
        assert body["errors"][0]["code"] == "invalid_parent"
        assert_problem(
            await staff_client.get(f"{INVENTORY}/locations/NIRGENDS"), 404, "location_not_found"
        )

    async def test_packers_scan_but_do_not_build(
        self, packer_client: AsyncClient, client: AsyncClient
    ) -> None:
        assert (await packer_client.get(f"{INVENTORY}/locations")).status_code == 200
        assert_problem(
            await packer_client.post(
                f"{INVENTORY}/locations", json={"segment": "X", "kind": "site"}
            ),
            403,
            "insufficient_role",
        )
        assert_problem(await client.get(f"{INVENTORY}/stock"), 401, "not_authenticated")


class TestUnitsAndScans:
    async def test_book_in_store_look_up_scrap(
        self, staff_client: AsyncClient, units: UnitService, painted: UUID
    ) -> None:
        await build_store(staff_client)
        without_place = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units", json={"variant_id": str(painted), "quantity": 2}
            ),
            422,
            "validation_failed",
        )
        assert without_place["errors"][0]["field"] == "location_code"
        created = await staff_client.post(
            f"{INVENTORY}/units",
            json={"variant_id": str(painted), "quantity": 2, "location_code": "r01-f01"},
        )
        assert created.status_code == 201, created.text
        first, second = created.json()["items"]
        assert (first["status"], first["location"]["code"]) == ("in_stock", "R01-F01")
        assert first["display_code"].replace(" ", "") == first["code"]
        # A piece labelled before model labels, never put away.
        (older,) = await units.label_units(
            variant_id=painted, quantity=1, location_code=None, staff_id=None
        )

        selected = await scan(staff_client, "R01-F01", "put_away")
        assert selected["outcome"] == "selected"
        stored = await scan(staff_client, first["code"], "put_away", location_code="R01-F01")
        assert (stored["outcome"], stored["message"]) == ("applied", "booked_in")
        assert stored["stock_effect"]["stored"] == 1
        assert stored["stock_effect"]["in_location"] == 3
        assert stored["effect"] is None
        undone = await staff_client.post(f"{INVENTORY}/scans/{stored['scan_id']}/undo")
        assert undone.json()["undone"] is True
        assert_problem(
            await staff_client.post(f"{INVENTORY}/scans/{stored['scan_id']}/undo"),
            409,
            "scan_already_undone",
        )
        await scan(staff_client, second["code"], "put_away", location_code="R01-F01")

        details = (await staff_client.get(f"{INVENTORY}/units/{older.unit.code}")).json()
        assert [h["reason"] for h in details["history"]] == [
            "label",
            "put_away",
            "undo",
            "put_away",
        ]
        assert details["location"]["code"] == "R01-F01"
        stock = (await staff_client.get(f"{INVENTORY}/stock")).json()["items"]
        assert [(s["labeled"], s["in_stock"]) for s in stock] == [(0, 3)]
        looked_up = await scan(staff_client, second["code"], "lookup")
        assert (looked_up["message"], looked_up["unit"]["code"]) == ("unit", second["code"])

        no_reason = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/{second['code']}/scrap", json={"note": "Dach gebrochen"}
            ),
            422,
            "validation_failed",
        )
        assert no_reason["errors"][0]["field"] == "reason"
        scrapped = await staff_client.post(
            f"{INVENTORY}/units/{second['code']}/scrap",
            json={"reason": "damaged", "note": "Dach gebrochen"},
        )
        assert [scrapped.json()[k] for k in ("status", "scrap_reason", "scrap_note")] == [
            "scrapped",
            "damaged",
            "Dach gebrochen",
        ]
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/{second['code']}/scrap", json={"reason": "damaged"}
            ),
            409,
            "invalid_unit_state",
        )
        assert_problem(
            await staff_client.get(f"{INVENTORY}/units/0000000000"), 404, "unit_not_found"
        )

    async def test_a_reused_scan_id_is_refused(
        self, staff_client: AsyncClient, painted: UUID
    ) -> None:
        await build_store(staff_client)
        body = {"scan_id": str(uuid4()), "raw": "R01-F01", "mode": "lookup", "source": "camera"}
        first = await staff_client.post(f"{INVENTORY}/scans", json=body)
        again = await staff_client.post(f"{INVENTORY}/scans", json=body)
        assert first.json() == again.json()
        assert_problem(
            await staff_client.post(f"{INVENTORY}/scans", json={**body, "raw": "R01"}),
            409,
            "scan_id_reused",
        )
        assert_problem(
            await staff_client.post(f"{INVENTORY}/scans", json={**body, "quantity": 2}),
            409,
            "scan_id_reused",
        )
        assert_problem(
            await staff_client.post(f"{INVENTORY}/scans/{uuid4()}/undo"), 404, "scan_not_found"
        )


class TestSeveralUnitsAtOnce:
    async def label(self, units: UnitService, painted: UUID, quantity: int) -> list[dict[str, Any]]:
        """Pieces labelled before model labels and never put away (``id`` and ``code``)."""
        views = await units.label_units(
            variant_id=painted, quantity=quantity, location_code=None, staff_id=None
        )
        return [{"id": str(view.unit.id), "code": view.unit.code} for view in views]

    async def test_list_the_unbooked_and_put_them_away_in_one_go(
        self,
        staff_client: AsyncClient,
        packer_client: AsyncClient,
        units: UnitService,
        painted: UUID,
    ) -> None:
        await build_store(staff_client)
        labelled = await self.label(units, painted, 2)
        listed = await packer_client.get(f"{INVENTORY}/units", params={"status": "labeled"})
        assert listed.status_code == 200, listed.text
        assert [u["code"] for u in listed.json()["items"]] == [u["code"] for u in labelled]
        assert listed.json()["more"] is False

        # Packers put away with the scanner, so they may do it from the list too.
        moved = await packer_client.post(
            f"{INVENTORY}/units/moves",
            json={"unit_ids": [u["id"] for u in labelled], "location_code": "r01-f01"},
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["moved"] == 2
        assert moved.json()["already_there"] == 0
        assert moved.json()["reserved"] == 0
        assert moved.json()["location"]["code"] == "R01-F01"
        inside = (await staff_client.get(f"{INVENTORY}/locations/R01-F01")).json()["units"]
        assert {u["id"] for u in inside} == {u["id"] for u in labelled}
        mine = await staff_client.get(
            f"{INVENTORY}/units", params={"variant_id": str(painted), "status": ["in_stock"]}
        )
        assert [u["location"]["code"] for u in mine.json()["items"]] == ["R01-F01", "R01-F01"]

    async def test_refusals_and_roles(
        self,
        staff_client: AsyncClient,
        packer_client: AsyncClient,
        client: AsyncClient,
        units: UnitService,
        painted: UUID,
    ) -> None:
        await build_store(staff_client)
        first, second = await self.label(units, painted, 2)
        ids = [first["id"], second["id"]]
        gone = await staff_client.post(
            f"{INVENTORY}/units/scraps", json={"unit_ids": [second["id"]], "reason": "mistake"}
        )
        assert gone.json() == {"scrapped": 1, "already_scrapped": 0}

        refused = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/moves", json={"unit_ids": ids, "location_code": "R01-F01"}
            ),
            409,
            "units_not_movable",
        )
        assert second["code"] in refused["detail"]
        assert first["code"] not in refused["detail"]
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/moves", json={"unit_ids": ids[:1], "location_code": "R77"}
            ),
            404,
            "location_not_found",
        )
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/moves", json={"unit_ids": [], "location_code": "R01-F01"}
            ),
            422,
            "validation_failed",
        )
        unknown = str(uuid4())
        not_scrappable = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/scraps", json={"unit_ids": [unknown], "reason": "sold"}
            ),
            409,
            "units_not_scrappable",
        )
        assert unknown in not_scrappable["detail"]
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/units/scraps", json={"unit_ids": ids, "reason": "verschenkt"}
            ),
            422,
            "validation_failed",
        )
        # Taking stock out by hand is for owner and staff, like scrapping one unit.
        assert_problem(
            await packer_client.post(
                f"{INVENTORY}/units/scraps", json={"unit_ids": ids[:1], "reason": "sold"}
            ),
            403,
            "insufficient_role",
        )
        assert_problem(
            await client.post(
                f"{INVENTORY}/units/moves", json={"unit_ids": ids[:1], "location_code": "R01-F01"}
            ),
            401,
            "not_authenticated",
        )
        assert_problem(await client.get(f"{INVENTORY}/units"), 401, "not_authenticated")


class TestPicking:
    async def test_pay_allocate_pick_list(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        deliver: Deliver,
        painted: UUID,
    ) -> None:
        await build_store(staff_client)
        await staff_client.post(
            f"{INVENTORY}/units",
            json={"variant_id": str(painted), "quantity": 1, "location_code": "R01-F01"},
        )
        assert (await client.put(f"{SHOP}/cart/lines/{painted}", json={"quantity": 1})).is_success
        cart = (await client.get(f"{SHOP}/cart")).json()
        assert cart["lines"][0]["availability"] == "in_stock"
        order = await client.post(
            f"{SHOP}/checkouts",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "expected_total_cents": cart["totals"]["total_cents"],
                "email": "erika@example.de",
                "address": {
                    "recipient": "Erika Mustermann",
                    "street": "Bahnhofstraße 12",
                    "postal_code": "38707",
                    "city": "Altenau",
                    "country_code": "DE",
                },
            },
        )
        assert order.status_code == 201, order.text
        (summary,) = (await staff_client.get("/api/v1/admin/orders")).json()["items"]
        order_id = summary["id"]
        not_allocated = (await staff_client.get(f"{INVENTORY}/orders/{order_id}/pick-list")).json()
        assert not_allocated["allocated"] is False
        assert_problem(
            await staff_client.post(f"{INVENTORY}/orders/{order_id}/allocation"),
            409,
            "order_not_allocatable",
        )
        paid = await client.post(
            f"{SHOP}/orders/{order.json()['public_token']}/payments",
            headers={"Idempotency-Key": str(uuid4())},
            json={"method": "succeeds"},
        )
        assert paid.status_code == 200, paid.text
        allocated = await staff_client.post(f"{INVENTORY}/orders/{order_id}/allocation")
        (item,) = allocated.json()["items"]
        assert (item["state"], item["location"]["code"]) == ("reserved", "R01-F01")
        await deliver()  # the handler finds the order allocated and changes nothing

        picked = await scan(staff_client, item["unit_code"], "pick", order_id=order_id)
        assert (picked["message"], picked["progress"]) == ("picked", {"picked": 1, "total": 1})
        done = (await staff_client.get(f"{INVENTORY}/orders/{order_id}/pick-list")).json()
        assert (done["complete"], done["items"][0]["state"]) == (True, "picked")
        assert_problem(
            await staff_client.get(f"{INVENTORY}/orders/{uuid4()}/pick-list"),
            404,
            "order_not_found",
        )


class TestLabels:
    @pytest.mark.parametrize("sheet", ["a4_70x37", "ql_62x29"])
    async def test_models_units_and_locations_as_pdf(
        self, staff_client: AsyncClient, painted: UUID, sheet: str
    ) -> None:
        await build_store(staff_client)
        created = await staff_client.post(
            f"{INVENTORY}/units",
            json={"variant_id": str(painted), "quantity": 2, "location_code": "R01-F01"},
        )
        codes = [unit["code"] for unit in created.json()["items"]]
        response = await staff_client.post(
            f"{INVENTORY}/labels",
            json={
                "unit_codes": codes,
                "variants": [{"variant_id": str(painted), "quantity": 3}],
                "location_codes": ["R01-F01", "R01"],
                "sheet": sheet,
                "skip": 3,
            },
        )
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        assert response.headers["cache-control"] == "no-store"

    async def test_model_labels_make_no_pieces(
        self, staff_client: AsyncClient, painted: UUID
    ) -> None:
        response = await staff_client.post(
            f"{INVENTORY}/labels",
            json={"variants": [{"variant_id": str(painted), "quantity": 7}], "sheet": "a4_70x37"},
        )
        assert response.status_code == 200, response.text
        assert (await staff_client.get(f"{INVENTORY}/stock")).json()["items"] == []
        units = await staff_client.get(f"{INVENTORY}/units", params={"variant_id": str(painted)})
        assert units.json()["items"] == []

    async def test_pictures_for_the_brother_apps(
        self, staff_client: AsyncClient, painted: UUID
    ) -> None:
        await build_store(staff_client)
        created = await staff_client.post(
            f"{INVENTORY}/units",
            json={"variant_id": str(painted), "quantity": 1, "location_code": "R01-F01"},
        )
        (code,) = [unit["code"] for unit in created.json()["items"]]
        title = created.json()["items"][0]["variant"]["title"]
        one = await staff_client.post(
            f"{INVENTORY}/labels",
            json={"unit_codes": [code], "sheet": "ql_62x29", "format": "png"},
        )
        assert one.status_code == 200, one.text
        assert one.headers["content-type"] == "image/png"
        # Named after the model and variant only: the label names no piece.
        disposition = one.headers["content-disposition"]
        assert code not in disposition
        assert disposition.endswith(".png")
        assert "filename*=UTF-8''" in disposition
        picture = Image.open(BytesIO(one.content))
        # 62 x 29 mm at 300 dpi, black and white as the thermal printer prints.
        assert picture.size == (733, 343)
        assert picture.mode == "1"
        several = await staff_client.post(
            f"{INVENTORY}/labels",
            json={
                "variants": [{"variant_id": str(painted), "quantity": 2}],
                "location_codes": ["R01-F01"],
                "sheet": "ql_62x29",
                "format": "png",
            },
        )
        assert several.headers["content-type"] == "application/zip"
        with ZipFile(BytesIO(several.content)) as archive:
            names = archive.namelist()
        model = title.replace(" · ", " ").replace(",", "")
        assert names == [f"01 {model}.png", f"02 {model}.png", "03 Platz R01-F01.png"]
        assert "und 1 weitere.zip" in several.headers["content-disposition"]
        sheet = await staff_client.post(
            f"{INVENTORY}/labels",
            json={"unit_codes": [code], "sheet": "a4_70x37", "format": "png"},
        )
        assert_problem(sheet, 422, "validation_failed")

    async def test_unknown_codes_and_empty_requests_are_refused(
        self, staff_client: AsyncClient
    ) -> None:
        body = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/labels", json={"unit_codes": ["0000000000"], "sheet": "a4_70x37"}
            ),
            422,
            "validation_failed",
        )
        assert body["errors"][0]["field"] == "unit_codes.0"
        unknown = assert_problem(
            await staff_client.post(
                f"{INVENTORY}/labels",
                json={
                    "variants": [{"variant_id": str(uuid4()), "quantity": 1}],
                    "sheet": "a4_70x37",
                },
            ),
            422,
            "validation_failed",
        )
        assert unknown["errors"][0]["field"] == "variants.0.variant_id"
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/labels",
                json={
                    "variants": [{"variant_id": str(uuid4()), "quantity": 241}],
                    "sheet": "a4_70x37",
                },
            ),
            422,
            "validation_failed",
        )
        assert_problem(
            await staff_client.post(
                f"{INVENTORY}/labels", json={"location_codes": ["NIRGENDS"], "sheet": "ql_62x29"}
            ),
            422,
            "validation_failed",
        )
        assert_problem(
            await staff_client.post(f"{INVENTORY}/labels", json={"sheet": "a4_70x37"}),
            422,
            "validation_failed",
        )


class TestShop:
    async def test_availability_per_variant(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        catalog: CatalogService,
        product: ProductDetails,
        painted: UUID,
    ) -> None:
        unpainted = variant_id(product, "H0", "unpainted")
        await catalog.change_variant(
            unpainted, expected_version=None, allow_backorder=True, lead_time_weeks=(2, 3)
        )
        response = await client.get(f"{SHOP}/products/{product.product.slug}/availability")
        assert response.headers["cache-control"] == "public, max-age=15"
        found = {item["variant_id"]: item for item in response.json()["items"]}
        assert found[str(painted)]["availability"] == "unavailable"
        assert (
            found[str(unpainted)]["availability"],
            found[str(unpainted)]["lead_time_min_weeks"],
            found[str(unpainted)]["lead_time_max_weeks"],
        ) == ("made_to_order", 2, 3)
        assert_problem(
            await client.get(f"{SHOP}/products/gibt-es-nicht/availability"),
            404,
            "product_not_found",
        )
        assert_problem(
            await client.put(f"{SHOP}/cart/lines/{painted}", json={"quantity": 1}),
            409,
            "insufficient_stock",
        )

    async def test_a_pre_order_says_so_with_its_date(
        self,
        client: AsyncClient,
        staff_client: AsyncClient,
        product: ProductDetails,
    ) -> None:
        unpainted = variant_id(product, "H0", "unpainted")
        response = await staff_client.patch(
            f"/api/v1/admin/variants/{unpainted}",
            json={"allow_backorder": True, "preorder": True, "available_from": "2099-03-01"},
        )
        assert response.status_code == 200, response.text
        variants = [v for s in response.json()["scales"] for v in s["variants"]]
        changed = next(v for v in variants if v["id"] == str(unpainted))
        assert (changed["preorder"], changed["available_from"]) == (True, "2099-03-01")
        response = await client.get(f"{SHOP}/products/{product.product.slug}/availability")
        found = {item["variant_id"]: item for item in response.json()["items"]}
        item = found[str(unpainted)]
        # Far ahead: the weeks until then, capped at a year.
        assert (item["availability"], item["preorder"], item["available_from"]) == (
            "made_to_order",
            True,
            "2099-03-01",
        )
        assert (item["lead_time_min_weeks"], item["lead_time_max_weeks"]) == (52, 52)
        response = await staff_client.patch(
            f"/api/v1/admin/variants/{unpainted}", json={"available_from": None}
        )
        assert response.status_code == 200, response.text
        response = await client.get(f"{SHOP}/products/{product.product.slug}/availability")
        item = {i["variant_id"]: i for i in response.json()["items"]}[str(unpainted)]
        assert (item["preorder"], item["available_from"]) == (True, None)

    async def test_the_article_list_for_the_till(
        self, staff_client: AsyncClient, catalog: CatalogService, product: ProductDetails
    ) -> None:
        unpainted = variant_id(product, "H0", "unpainted")
        await catalog.change_variant(unpainted, expected_version=None, allow_backorder=True)
        await catalog.change_default_lead_time((3, 5))
        response = await staff_client.get("/api/v1/admin/catalog/articles.csv")
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert response.content.startswith(b"\xef\xbb\xbf")
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
        assert rows[0][:5] == ["Name", "Variante", "Artikelnummer", "EAN", "Preis"]
        lines = {row[2]: row for row in rows[1:]}
        skus = {v.finish_code: v.sku for s in product.product.scales for v in s.variants}
        painted_line = lines[skus["painted"]]
        assert painted_line[1] == "H0 · Fertigmodell"
        assert painted_line[3].startswith("20")
        assert (painted_line[4], painted_line[5], painted_line[7], painted_line[8]) == (
            "49,90",
            "19",
            "nur vorrätig",
            "ja",
        )
        # Made again in the shop's lead time, read as it is now.
        assert lines[skus["unpainted"]][7] == "vorrätig, sonst 3-5 Wochen"


class TestTill:
    async def test_assign_names_and_see_what_waits(
        self, staff_client: AsyncClient, packer_client: AsyncClient, painted: UUID
    ) -> None:
        empty = (await staff_client.get(f"{INVENTORY}/till")).json()
        assert empty == {
            "enabled": False,
            "since": None,
            "last_sync_at": None,
            "last_error": "",
            "booked_today": 0,
            "open": [],
            "items": [],
        }
        assigned = await staff_client.put(
            f"{INVENTORY}/till/items",
            json={"name": " EDK 6  Knickausleger TT ", "variant_id": str(painted)},
        )
        assert assigned.status_code == 200, assigned.text
        (item,) = assigned.json()["items"]
        assert (item["name"], item["ignored"], item["variant"]["variant_id"]) == (
            "EDK 6 Knickausleger TT",
            False,
            str(painted),
        )
        assert_problem(
            await staff_client.put(
                f"{INVENTORY}/till/items", json={"name": "K700", "variant_id": str(uuid4())}
            ),
            404,
            "variant_not_found",
        )
        assert_problem(
            await staff_client.put(
                f"{INVENTORY}/till/items", json={"name": "Individueller Betrag", "ignored": True}
            ),
            422,
            "validation_failed",
        )
        assert_problem(
            await staff_client.post(f"{INVENTORY}/till/lines/{uuid4()}/done"),
            404,
            "till_line_not_found",
        )
        # Packers do not see the till's prices.
        assert (await packer_client.get(f"{INVENTORY}/till")).status_code == 403
