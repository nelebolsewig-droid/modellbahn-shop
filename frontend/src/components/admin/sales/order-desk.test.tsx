import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { act } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type {
  AdminOrderOut,
  PickItemOut,
  PickListOut,
} from "@/lib/api/generated/model";
import { FakeEventSource, latestSource } from "@/test/event-source";
import { requestsTo, routeFetch } from "@/test/fetch-routes";
import { jsonResponse, renderWithQueryClient } from "@/test/render";
import { orderOut } from "@/test/sales";

import { OrderDesk } from "./order-desk";

const fetchMock = vi.fn<typeof fetch>();
const ORDER = "GET /api/v1/admin/orders/o1";
const PICK_LIST = "GET /api/v1/admin/inventory/orders/o1/pick-list";

function piece(position: number, state: PickItemOut["state"]): PickItemOut {
  return {
    allocation_id: `a${position}`,
    order_line_id: "l1",
    piece: position,
    position,
    sku: "MB-000006-H0-B",
    title: "Stellwerk Altenau · H0 · bemalt",
    variant_id: "v-painted",
    state,
    unit_code: state === "backordered" ? null : "J4WZXRT2S2",
    location:
      state === "backordered"
        ? null
        : {
            id: "loc",
            code: "R01-F02",
            name: "",
            kind: "compartment",
            depth: 2,
            holds_goods: true,
            parent_id: null,
            path: "L.R01.F02",
          },
    place: state === "backordered" ? null : "Regal 1, Boden 2",
  };
}

function pickList(...states: PickItemOut["state"][]): PickListOut {
  const items = states.map((state, index) => piece(index + 1, state));
  const picked = states.filter((state) => state === "picked").length;
  return {
    order_id: "o1",
    order_number: "MB-2026-00042",
    order_status: "paid",
    ship_recipient: "Erika Mustermann",
    allocated: true,
    items,
    picked,
    total: items.length,
    complete: picked === items.length,
  };
}

/** SumUp refused the refund: the backend passes its words on as the problem's detail. */
function refusal(reason: string): Response {
  return jsonResponse(
    {
      type: "/problems/refund-rejected",
      title: "Conflict",
      status: 409,
      detail: reason,
      code: "refund_rejected",
    },
    409,
    "application/problem+json",
  );
}

function adminOrder(overrides: Partial<AdminOrderOut> = {}): AdminOrderOut {
  return {
    ...orderOut({
      status: "paid",
      paid_at: "2026-10-25T09:02:00Z",
      payment_due_at: null,
    }),
    id: "o1",
    customer_account_id: null,
    cancel_note: "",
    channel: "shop",
    external_ref: null,
    repayment: null,
    ...overrides,
  };
}

beforeEach(() => {
  FakeEventSource.instances = [];
  vi.stubGlobal("EventSource", FakeEventSource);
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  fetchMock.mockReset();
});

describe("OrderDesk", () => {
  it("lets a packer ship a paid order, but not cancel it", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "POST /api/v1/admin/orders/o1/ship": () =>
        jsonResponse(
          adminOrder({
            status: "shipped",
            shipped_at: "2026-10-25T14:00:00Z",
            carrier: "DHL",
            tracking_number: "00340434",
          }),
        ),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );

    const shipping = await screen.findByRole("form", {
      name: "Versand melden",
    });
    expect(screen.queryByRole("button", { name: /stornieren/ })).toBeNull();
    await user.type(
      within(shipping).getByLabelText("Sendungsnummer"),
      " 00340434 ",
    );
    await user.click(
      within(shipping).getByRole("button", { name: "Als versendet melden" }),
    );

    expect(await screen.findByText("00340434")).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/ship")[0]?.body,
    ).toEqual({
      carrier: "DHL",
      tracking_number: "00340434",
    });
  });

  it("cancels after confirming and says that the payment goes back", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "POST /api/v1/admin/orders/o1/cancel": () =>
        jsonResponse(
          adminOrder({
            status: "cancelled",
            cancelled_at: "2026-10-25T10:00:00Z",
            cancel_reason: "by_shop",
            cancel_note: "Nicht lieferbar",
          }),
        ),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText(/Die Zahlung über 79,90 € wird dabei erstattet/),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: "Bestellung stornieren …" }),
    );
    const dialog = screen.getByRole("dialog", {
      name: "MB-2026-00042 stornieren?",
    });
    await user.type(
      within(dialog).getByLabelText("Hinweis an den Kunden"),
      "Nicht lieferbar",
    );
    await user.click(
      within(dialog).getByRole("button", { name: "Stornieren" }),
    );

    expect(await screen.findByText("„Nicht lieferbar“")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(
      screen.getByText("Storniert – nicht verschicken."),
    ).toBeInTheDocument();
  });

  it("books a bank transfer once the money is in the account", async () => {
    const transfer = {
      status: "pending" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "bank_transfer",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const waiting = adminOrder({
      status: "pending_payment",
      paid_at: null,
      payment_due_at: "2026-11-04T09:00:00Z",
      payments: [transfer],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(waiting),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "POST /api/v1/admin/orders/o1/bank-transfer": () =>
        jsonResponse(
          adminOrder({ payments: [{ ...transfer, status: "captured" }] }),
        ),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText("Wartet auf Überweisung"),
    ).toBeInTheDocument();
    await user.click(
      screen.getByRole("button", { name: "Überweisung eingegangen" }),
    );
    const dialog = await screen.findByRole("dialog");
    await user.click(
      within(dialog).getByRole("button", { name: "Zahlung buchen" }),
    );

    expect(
      await screen.findByText("Überweisung eingegangen"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Überweisung eingegangen" }),
    ).toBeNull();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/bank-transfer"),
    ).toHaveLength(1);
  });

  it("reminds the customer of the transfer by hand", async () => {
    const transfer = {
      status: "pending" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "bank_transfer",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const waiting = adminOrder({
      status: "pending_payment",
      paid_at: null,
      payment_due_at: "2026-11-04T09:00:00Z",
      payments: [transfer],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(waiting),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "POST /api/v1/admin/orders/o1/payment-reminder": () =>
        jsonResponse({
          ...waiting,
          payment_reminded_at: "2026-11-01T10:00:00Z",
        }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText(/kommt automatisch nach 7 Tagen/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Erinnerung senden" }));

    expect(await screen.findByText(/gesendet am/)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Erneut erinnern" }),
    ).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/payment-reminder"),
    ).toHaveLength(1);
  });

  it("offers packers no booking of transfers", async () => {
    const waiting = adminOrder({
      status: "pending_payment",
      paid_at: null,
      payments: [
        {
          status: "pending",
          amount_cents: 7990,
          refunded_cents: 0,
          provider: "bank_transfer",
          failure_code: null,
          created_at: "2026-10-25T09:02:00Z",
        },
      ],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(waiting),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );
    expect(
      await screen.findByText("Wartet auf Überweisung"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Überweisung eingegangen" }),
    ).toBeNull();
  });

  it("cancels as refunded by hand once SumUp refused the refund", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "POST /api/v1/admin/orders/o1/cancel": (request) =>
        (request.body as { refunded_by_hand: boolean }).refunded_by_hand
          ? jsonResponse(
              adminOrder({
                status: "cancelled",
                cancelled_at: "2026-10-25T10:00:00Z",
                cancel_reason: "by_shop",
              }),
            )
          : refusal(
              "409 NOT_ALLOWED: The transaction is not eligible for a refund.",
            ),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    await user.click(
      await screen.findByRole("button", { name: "Bestellung stornieren …" }),
    );
    const dialog = screen.getByRole("dialog", {
      name: "MB-2026-00042 stornieren?",
    });
    expect(within(dialog).queryByRole("checkbox")).toBeNull();
    await user.click(
      within(dialog).getByRole("button", { name: "Stornieren" }),
    );

    expect(
      await within(dialog).findByText(/SumUp hat die Erstattung abgelehnt/),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText(
        "409 NOT_ALLOWED: The transaction is not eligible for a refund.",
      ),
    ).toBeInTheDocument();
    await user.click(
      within(dialog).getByRole("checkbox", {
        name: /im SumUp-Konto selbst erstattet/,
      }),
    );
    await user.click(
      within(dialog).getByRole("button", {
        name: "Stornieren (schon erstattet)",
      }),
    );

    expect(
      await screen.findByText("Storniert – nicht verschicken."),
    ).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/cancel").map(
        (r) => r.body,
      ),
    ).toEqual([
      { note: "", refunded_by_hand: false },
      { note: "", refunded_by_hand: true },
    ]);
  });

  it("ships without scanning once every piece has a place, but not while one waits", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () =>
        jsonResponse(pickList("picked", "reserved", "backordered")),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText(
        /es wartet auf die Fertigung: Stellwerk Altenau · H0 · bemalt/,
      ),
    ).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Versand melden" })).toBeNull();
    // Scanning is optional; the packing view names the place as people say it.
    expect(
      screen.getByRole("link", { name: "Mit dem Scanner abhaken (optional)" }),
    ).toHaveAttribute("href", "/admin/scanner?bestellung=o1");
    expect(screen.getByText("Regal 1, Boden 2")).toBeInTheDocument();
    expect(screen.getByText("Fertigung")).toBeInTheDocument();
    expect(screen.getByText("Entnommen")).toBeInTheDocument();
  });

  it("lists the invoice of a shipped order with its PDF", async () => {
    const invoice = {
      id: "inv-1",
      kind: "invoice" as const,
      number: "RE-2026-00001",
      issued_at: "2026-10-25T14:00:00Z",
      total_cents: 7990,
      filename: "Rechnung-RE-2026-00001.pdf",
    };
    routeFetch(fetchMock, {
      [ORDER]: () =>
        jsonResponse(
          adminOrder({
            status: "shipped",
            shipped_at: "2026-10-25T14:00:00Z",
            invoices: [invoice],
          }),
        ),
      "GET /api/v1/admin/shipping/setup": () =>
        jsonResponse({
          books_labels: false,
          carrier: "DHL",
          default_weight_g: 1000,
          issues_invoices: true,
        }),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="owner" onStreamClosed={vi.fn()} />,
    );
    expect(await screen.findByText("RE-2026-00001")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ansehen" })).toHaveAttribute(
      "href",
      "/api/v1/admin/orders/o1/invoices/inv-1/document.pdf",
    );
  });

  it("says why a shipped order has no invoice while the tax number is missing", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () =>
        jsonResponse(
          adminOrder({ status: "shipped", shipped_at: "2026-10-25T14:00:00Z" }),
        ),
      "GET /api/v1/admin/shipping/setup": () =>
        jsonResponse({
          books_labels: false,
          carrier: "DHL",
          default_weight_g: 1000,
          issues_invoices: false,
        }),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="owner" onStreamClosed={vi.fn()} />,
    );
    expect(
      await screen.findByText(/schreibt noch keine Rechnungen/),
    ).toBeInTheDocument();
  });

  it("offers dispatch for reserved pieces nobody scanned", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("reserved", "reserved")),
      "GET /api/v1/admin/shipping/setup": () =>
        jsonResponse({
          books_labels: false,
          carrier: "DHL",
          default_weight_g: 1000,
          issues_invoices: false,
        }),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );
    expect(
      await screen.findByRole("form", { name: "Versand melden" }),
    ).toBeInTheDocument();
  });

  it("refreshes the pick list when a piece of this order is picked", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("reserved", "backordered")),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );
    await screen.findByText(/wartet auf die Fertigung/);

    act(() =>
      latestSource().emit("inventory.stock.changed", {
        id: "e-pick",
        type: "inventory.stock.changed",
        occurred_at: "2026-10-25T14:00:00Z",
        data: {
          unit_code: "J4WZXRT2S2",
          variant_id: "v-painted",
          reason: "pick",
          status: "picked",
          location_code: null,
          previous_location_code: "R01-F02",
          order_id: "o1",
        },
        truncated: false,
      }),
    );

    await waitFor(() =>
      expect(requestsTo(fetchMock, PICK_LIST)).toHaveLength(2),
    );
  });

  it("reloads when an event about this order arrives", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="owner" onStreamClosed={vi.fn()} />,
    );
    await screen.findByRole("form", { name: "Versand melden" });

    const event = (orderId: string) => ({
      id: `e-${orderId}`,
      type: "sales.order.shipped",
      occurred_at: "2026-10-25T14:00:00Z",
      data: { order_id: orderId, number: "MB-2026-00042", total_cents: 7990 },
      truncated: false,
    });
    act(() =>
      latestSource().emit("sales.order.shipped", event("someone-else")),
    );
    act(() => latestSource().emit("sales.order.shipped", event("o1")));

    await waitFor(() => expect(requestsTo(fetchMock, ORDER)).toHaveLength(2));
  });

  it("shows a withdrawal of this order at the top", async () => {
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(adminOrder()),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "GET /api/v1/admin/withdrawals": () =>
        jsonResponse({
          items: [
            {
              id: "w1",
              received_at: "2026-11-04T14:42:00Z",
              name: "Erika Mustermann",
              order_number: "MB-2026-00042",
              email: "erika@example.de",
              scope: "",
              order_id: "o1",
              state: "to_check",
              order_status: "paid",
              refunded_cents: 0,
              refund_due_at: "2026-11-18T14:42:00Z",
            },
          ],
        }),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText(
        "Widerruf eingegangen am 4. November 2026, 15:42 Uhr",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Die ganze Bestellung, erklärt von Erika Mustermann/),
    ).toBeInTheDocument();
  });

  it("refunds a returned order with one click and a confirmation", async () => {
    const payment = {
      status: "captured" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "sumup",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const shipped = adminOrder({
      status: "shipped",
      shipped_at: "2026-10-26T09:00:00Z",
      payments: [payment],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(shipped),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
      "POST /api/v1/admin/orders/o1/refunds": () =>
        jsonResponse({
          ...shipped,
          payments: [{ ...payment, status: "refunded", refunded_cents: 7990 }],
        }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    await user.click(
      await screen.findByRole("button", {
        name: /^Rücksendung erhalten – 79,90\s€ erstatten$/,
      }),
    );
    const dialog = await screen.findByRole("dialog");
    expect(
      within(dialog).getByText(/lässt sich nicht rückgängig machen/),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Erstatten" }));

    expect(
      await screen.findByText("Erstattet: 79,90 €. Es ist nichts mehr offen."),
    ).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/refunds")[0]?.body,
    ).toEqual({
      amount_cents: 7990,
      refunded_by_hand: false,
    });
  });

  it("records a refund made in SumUp by hand after SumUp refused it", async () => {
    const payment = {
      status: "captured" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "sumup",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const shipped = adminOrder({
      status: "shipped",
      shipped_at: "2026-10-26T09:00:00Z",
      payments: [payment],
    });
    let calls = 0;
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(shipped),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
      "POST /api/v1/admin/orders/o1/refunds": () =>
        ++calls === 1
          ? refusal("422 : The refund could not be processed.")
          : jsonResponse({
              ...shipped,
              payments: [
                { ...payment, status: "refunded", refunded_cents: 7990 },
              ],
            }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    await user.click(
      await screen.findByRole("button", {
        name: /^Rücksendung erhalten – 79,90\s€ erstatten$/,
      }),
    );
    const dialog = await screen.findByRole("dialog");
    expect(
      within(dialog).getByRole("button", {
        name: "Schon in SumUp erstattet, nur vermerken",
      }),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole("button", { name: "Erstatten" }));

    expect(
      await within(dialog).findByText(/SumUp hat die Erstattung abgelehnt/),
    ).toBeInTheDocument();
    expect(
      within(dialog).getByText("422 : The refund could not be processed."),
    ).toBeInTheDocument();
    await user.click(
      within(dialog).getByRole("button", {
        name: "Im SumUp-Konto erstattet, nur vermerken",
      }),
    );

    expect(
      await screen.findByText("Erstattet: 79,90 €. Es ist nichts mehr offen."),
    ).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/refunds")[1]?.body,
    ).toEqual({
      amount_cents: 7990,
      refunded_by_hand: true,
    });
  });

  it("records a refund made in SumUp beforehand without asking SumUp", async () => {
    const payment = {
      status: "captured" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "sumup",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const shipped = adminOrder({
      status: "shipped",
      shipped_at: "2026-10-26T09:00:00Z",
      payments: [payment],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(shipped),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
      "POST /api/v1/admin/orders/o1/refunds": () =>
        jsonResponse({
          ...shipped,
          payments: [{ ...payment, status: "refunded", refunded_cents: 7990 }],
        }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    await user.click(
      await screen.findByRole("button", {
        name: /^Rücksendung erhalten – 79,90\s€ erstatten$/,
      }),
    );
    const dialog = await screen.findByRole("dialog");
    await user.click(
      within(dialog).getByRole("button", {
        name: "Schon in SumUp erstattet, nur vermerken",
      }),
    );

    expect(
      await screen.findByText("Erstattet: 79,90 €. Es ist nichts mehr offen."),
    ).toBeInTheDocument();
    const requests = requestsTo(
      fetchMock,
      "POST /api/v1/admin/orders/o1/refunds",
    );
    expect(requests).toHaveLength(1);
    expect(requests[0]?.body).toEqual({
      amount_cents: 7990,
      refunded_by_hand: true,
    });
  });

  it("leads from a refunded transfer to the GiroCode and on to done", async () => {
    const payment = {
      status: "refunded" as const,
      amount_cents: 7990,
      refunded_cents: 7990,
      provider: "bank_transfer",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const repayment = {
      amount_cents: 7990,
      holder: null,
      iban: null,
      reference: "Erstattung MB-2026-00042",
    };
    const cancelled = adminOrder({
      status: "cancelled",
      cancelled_at: "2026-10-26T09:00:00Z",
      cancel_reason: "by_shop",
      payments: [payment],
      repayment,
    });
    const withAccount = adminOrder({
      ...cancelled,
      repayment: {
        ...repayment,
        holder: "Erika Mustermann",
        iban: "DE89 3704 0044 0532 0130 00",
      },
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(cancelled),
      [PICK_LIST]: () => jsonResponse(pickList("reserved")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
      "PUT /api/v1/admin/orders/o1/repayment": () => jsonResponse(withAccount),
      "POST /api/v1/admin/orders/o1/repayment/done": () =>
        jsonResponse({ ...withAccount, repayment: null }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    expect(
      await screen.findByText("Geld zurücküberweisen"),
    ).toBeInTheDocument();
    const form = screen.getByRole("form", {
      name: "Konto für die Rückzahlung",
    });
    expect(within(form).getByLabelText(/Kontoinhaber/)).toHaveValue(
      "Erika Mustermann",
    );
    const iban = within(form).getByLabelText("IBAN");
    await user.type(iban, "DE89 3704 0044 0532 0130 01");
    await user.click(
      within(form).getByRole("button", { name: "QR-Code zeigen" }),
    );
    expect(
      await within(form).findByText(/Diese IBAN stimmt nicht/),
    ).toBeInTheDocument();
    expect(
      requestsTo(fetchMock, "PUT /api/v1/admin/orders/o1/repayment"),
    ).toHaveLength(0);

    await user.clear(iban);
    await user.type(iban, "de89 3704 0044 0532 0130 00");
    await user.click(
      within(form).getByRole("button", { name: "QR-Code zeigen" }),
    );
    const code = await screen.findByRole("img", {
      name: /GiroCode: 79,90\s€ an Erika Mustermann/,
    });
    expect(code.getAttribute("src")).toMatch(
      /^\/api\/v1\/admin\/orders\/o1\/repayment\/girocode\.svg/,
    );
    expect(
      requestsTo(fetchMock, "PUT /api/v1/admin/orders/o1/repayment")[0]?.body,
    ).toEqual({
      holder: "Erika Mustermann",
      iban: "de89 3704 0044 0532 0130 00",
    });

    await user.click(screen.getByRole("button", { name: "Überwiesen" }));
    const dialog = await screen.findByRole("dialog");
    await user.click(
      within(dialog).getByRole("button", { name: "Ja, ist überwiesen" }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("img", { name: /GiroCode/ })).toBeNull(),
    );
    expect(screen.queryByText("Geld zurücküberweisen")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Rückzahlung" })).toBeNull();
    expect(
      requestsTo(fetchMock, "POST /api/v1/admin/orders/o1/repayment/done"),
    ).toHaveLength(1);
  });

  it("refunds only the articles that came back", async () => {
    const payment = {
      status: "captured" as const,
      amount_cents: 7990,
      refunded_cents: 0,
      provider: "sumup",
      failure_code: null,
      created_at: "2026-10-25T09:02:00Z",
    };
    const shipped = adminOrder({
      status: "shipped",
      shipped_at: "2026-10-26T09:00:00Z",
      payments: [payment],
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(shipped),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
    });
    const user = userEvent.setup();
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="staff" onStreamClosed={vi.fn()} />,
    );

    await user.click(
      await screen.findByRole("radio", { name: "Einzelne Modelle" }),
    );
    expect(
      screen.getByRole("button", {
        name: /^Rücksendung erhalten – 0,00\s€ erstatten$/,
      }),
    ).toBeDisabled();
    await user.click(
      screen.getByRole("checkbox", { name: /Stellwerk Altenau/ }),
    );
    expect(
      screen.getByRole("button", {
        name: /^Rücksendung erhalten – 79,90\s€ erstatten$/,
      }),
    ).toBeEnabled();
  });

  it("offers no refund to packers", async () => {
    const shipped = adminOrder({
      status: "shipped",
      shipped_at: "2026-10-26T09:00:00Z",
    });
    routeFetch(fetchMock, {
      [ORDER]: () => jsonResponse(shipped),
      [PICK_LIST]: () => jsonResponse(pickList("picked")),
      "GET /api/v1/admin/withdrawals": () => jsonResponse({ items: [] }),
    });
    renderWithQueryClient(
      <OrderDesk orderId="o1" staffRole="packer" onStreamClosed={vi.fn()} />,
    );
    await screen.findByRole("heading", { name: "Versand" });
    expect(screen.queryByRole("heading", { name: "Erstattung" })).toBeNull();
  });
});
