import { describe, expect, it } from "vitest";

import {
  assetIdOf,
  isManufacturingEvent,
  mergeFeed,
  orderEventOf,
  parseFeedEntry,
  STAFF_EVENT_TYPES,
  stockEventOf,
  type FeedEntry,
} from "./events";

function message(overrides: Record<string, unknown> = {}): string {
  return JSON.stringify({
    id: "0192f1c4-7a3e-7cc2-9d5e-1b2c3d4e5f60",
    type: "identity.customer.registered",
    occurred_at: "2026-10-22T12:32:05.123456Z",
    data: { account_id: "0192f1c4-0000-7000-8000-000000000001", display_name: "Erika Mustermann" },
    truncated: false,
    ...overrides,
  });
}

function entry(id: string): FeedEntry {
  return { id, type: "t", label: "t", occurredAt: new Date(0), truncated: false };
}

describe("parseFeedEntry", () => {
  it("reads a staff event with its German label and the account's display name", () => {
    expect(parseFeedEntry(message())).toEqual({
      id: "0192f1c4-7a3e-7cc2-9d5e-1b2c3d4e5f60",
      type: "identity.customer.registered",
      label: "Neue Registrierung",
      occurredAt: new Date("2026-10-22T12:32:05.123Z"),
      account: { id: "0192f1c4-0000-7000-8000-000000000001", displayName: "Erika Mustermann" },
      truncated: false,
    });
  });

  it("labels a verified address", () => {
    expect(parseFeedEntry(message({ type: "identity.account.email_verified" }))?.label).toBe(
      "E-Mail-Adresse bestätigt",
    );
  });

  it("shows an unknown event type as it is, without an account if the payload has none", () => {
    const parsed = parseFeedEntry(message({ type: "planning.run.finished", data: { sku: "1" } }));
    expect(parsed?.label).toBe("planning.run.finished");
    expect(parsed?.account).toBeUndefined();
    expect(parsed?.subject).toBeUndefined();
  });

  it("names the product of a catalogue event", () => {
    const parsed = parseFeedEntry(
      message({ type: "catalog.product.published", data: { product_id: "p1", name: "Stellwerk Altenau" } }),
    );
    expect(parsed?.label).toBe("Modell veröffentlicht");
    expect(parsed?.subject).toBe("Stellwerk Altenau");
    expect(parsed?.account).toBeUndefined();
  });

  it.each([
    ["not json", "{"],
    ["no id", message({ id: "" })],
    ["bad timestamp", message({ occurred_at: "gestern" })],
    ["data not an object", message({ data: "x" })],
  ])("ignores a malformed message (%s)", (_, raw) => {
    expect(parseFeedEntry(raw)).toBeNull();
  });

  it("listens to every staff event type", () => {
    expect(STAFF_EVENT_TYPES).toEqual([
      "identity.customer.registered",
      "identity.account.email_verified",
      "catalog.product.published",
      "catalog.product.archived",
      "media.asset.ready",
      "media.asset.failed",
      "sales.order.placed",
      "sales.order.paid",
      "sales.order.bank_transfer_chosen",
      "sales.order.shipped",
      "sales.order.cancelled",
      "sales.order.refunded",
      "sales.order.return_label_booked",
      "sales.order.replacement_shipped",
      "sales.withdrawal.received",
      "inventory.allocation.backordered",
      "inventory.parts.arrived",
      "manufacturing.printer.status_changed",
      "manufacturing.print_job.completed",
      "manufacturing.print_job.failed",
      "site.fair.announced",
    ]);
  });

  it("names a printer by its code and new state, a plate by its number and printer", () => {
    const report = parseFeedEntry(
      message({
        type: "manufacturing.printer.status_changed",
        data: { printer_id: "p1", code: "D03", status: "defective", previous_status: "in_service" },
      }),
    );
    expect(report?.label).toBe("Druckerzustand gemeldet");
    expect(report?.subject).toBe("D03 · defekt");
    const done = parseFeedEntry(
      message({
        type: "manufacturing.print_job.completed",
        data: { job_id: "j1", number: 17, printer_id: "p1", printer_code: "D03", status: "done", good_parts: 11 },
      }),
    );
    expect(done?.label).toBe("Druck fertig");
    expect(done?.subject).toBe("Druck 17 · D03");
  });

  it("tells manufacturing events apart", () => {
    expect(isManufacturingEvent(message({ type: "manufacturing.print_job.changed", data: { job_id: "j1" } }))).toBe(
      true,
    );
    expect(isManufacturingEvent(message())).toBe(false);
    expect(isManufacturingEvent("{")).toBe(false);
  });

  it("names an announced fair", () => {
    const parsed = parseFeedEntry(
      message({ type: "site.fair.announced", data: { fair_id: "f1", name: "Kleinserienmesse Dresden" } }),
    );
    expect(parsed?.label).toBe("Messe angekündigt");
    expect(parsed?.subject).toBe("Kleinserienmesse Dresden");
  });

  it("names an order by number and total, never by customer", () => {
    const parsed = parseFeedEntry(
      message({
        type: "sales.order.paid",
        data: { order_id: "o1", number: "MB-2026-00042", total_cents: 8480 },
      }),
    );
    expect(parsed?.label).toBe("Bestellung bezahlt");
    expect(parsed?.subject).toBe("MB-2026-00042 · 84,80\u00a0€");
    expect(parsed?.account).toBeUndefined();
  });
});

describe("assetIdOf", () => {
  it("reads the asset of a media event", () => {
    expect(assetIdOf(message({ type: "media.asset.ready", data: { asset_id: "a1" } }))).toBe("a1");
  });

  it.each([["not json", "{"], ["no asset", message()], ["malformed", message({ id: "" })]])(
    "is null for anything else (%s)",
    (_, raw) => {
      expect(assetIdOf(raw)).toBeNull();
    },
  );
});

describe("orderEventOf", () => {
  it("reads type and order of an order event", () => {
    const raw = message({
      type: "sales.order.paid",
      data: { order_id: "o1", number: "MB-2026-00042", total_cents: 8480 },
    });
    expect(orderEventOf(raw)).toEqual({ type: "sales.order.paid", orderId: "o1" });
  });

  it.each([["not json", "{"], ["no order", message()], ["asset", message({ data: { asset_id: "a1" } })]])(
    "is null for anything else (%s)",
    (_, raw) => {
      expect(orderEventOf(raw)).toBeNull();
    },
  );
});

describe("stockEventOf", () => {
  it("reads unit, variant, order and both locations of a stock change", () => {
    const raw = message({
      type: "inventory.stock.changed",
      data: {
        unit_id: "u1",
        unit_code: "J4WZXRT2S2",
        variant_id: "v1",
        reason: "move",
        status: "in_stock",
        location_code: "R01-F02",
        previous_location_code: "R01-F01",
        order_id: null,
      },
    });
    expect(stockEventOf(raw)).toEqual({
      type: "inventory.stock.changed",
      variantId: "v1",
      orderId: null,
      unitCode: "J4WZXRT2S2",
      partNumber: null,
      locationCodes: ["R01-F02", "R01-F01"],
    });
  });

  it("reads the part and the box of a change in the parts store", () => {
    const raw = message({
      type: "inventory.part_stock.changed",
      data: {
        part_id: "p1",
        part_number: "STW-ALT-DACH-H0",
        reason: "receive",
        quantity: 7,
        location_code: "R01-F01-B02",
        previous_location_code: null,
      },
    });
    expect(stockEventOf(raw)).toMatchObject({ partNumber: "STW-ALT-DACH-H0", locationCodes: ["R01-F01-B02"] });
  });

  it("names the plate whose parts arrived in receiving", () => {
    const entry = parseFeedEntry(
      message({ type: "inventory.parts.arrived", data: { job_id: "j1", number: 17, parts: 11 } }),
    );
    expect(entry).toMatchObject({ label: "Teile im Wareneingang", subject: "Druck 17 · 11 Teile" });
  });

  it("reads the code of a changed location", () => {
    const raw = message({
      type: "inventory.location.changed",
      data: { location_id: "l1", code: "R03", change: "created" },
    });
    expect(stockEventOf(raw)?.locationCodes).toEqual(["R03"]);
  });

  it.each([["not json", "{"], ["an order event", message({ type: "sales.order.paid", data: { order_id: "o1" } })]])(
    "is null for anything else (%s)",
    (_, raw) => {
      expect(stockEventOf(raw)).toBeNull();
    },
  );
});

describe("mergeFeed", () => {
  it("puts the newest event first, ordered by UUIDv7", () => {
    const merged = mergeFeed([entry("0192-b"), entry("0192-a")], entry("0192-c"), 10);
    expect(merged.map((item) => item.id)).toEqual(["0192-c", "0192-b", "0192-a"]);
  });

  it("sorts an event replayed out of order into place", () => {
    const merged = mergeFeed([entry("0192-c"), entry("0192-a")], entry("0192-b"), 10);
    expect(merged.map((item) => item.id)).toEqual(["0192-c", "0192-b", "0192-a"]);
  });

  it("ignores an event it already shows (replay after a reconnect)", () => {
    const merged = mergeFeed([entry("0192-a")], entry("0192-a"), 10);
    expect(merged).toHaveLength(1);
  });

  it("keeps at most `limit` entries", () => {
    const merged = mergeFeed([entry("0192-b"), entry("0192-a")], entry("0192-c"), 2);
    expect(merged.map((item) => item.id)).toEqual(["0192-c", "0192-b"]);
  });
});
