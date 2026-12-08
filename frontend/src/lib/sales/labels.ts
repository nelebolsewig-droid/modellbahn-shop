import type { StatusTone } from "@/components/ui/status-badge";
import type {
  CancelReason,
  OrderStatus,
  PaymentInMethod,
  PaymentOut,
  PaymentStatus,
} from "@/lib/api/generated/model";
import { formatPrice } from "@/lib/catalog/format";
import { translator, type Translate } from "@/lib/i18n/locale";
import { m } from "@/lib/i18n/locale";

export const ORDER_STATUS_LABELS = {
  pending_payment: m("Zahlung offen"),
  paid: m("Bezahlt"),
  shipped: m("Versendet"),
  cancelled: m("Storniert"),
} as const satisfies Record<OrderStatus, string>;

export const ORDER_STATUS_TONES = {
  pending_payment: "warning",
  paid: "accent",
  shipped: "success",
  cancelled: "neutral",
} as const satisfies Record<OrderStatus, StatusTone>;

export const CANCEL_REASON_LABELS = {
  payment_timeout: m("Die Zahlung ist nicht innerhalb von 24 Stunden eingegangen."),
  by_shop: m("Wir haben die Bestellung storniert."),
  by_marketplace: m("Die Bestellung wurde auf eBay storniert; eBay erstattet den Betrag."),
  withdrawn: m("Du hast die Bestellung vor dem Versand widerrufen; wir haben sie storniert und erstatten den Betrag."),
} as const satisfies Record<CancelReason, string>;

/** "Bezahlt", or "Teilweise erstattet (49,90 €)" once part of a captured payment went back. */
/** The provider of payment in advance (ADR 0022): no page, the staff book the transfer. */
export const BANK_TRANSFER = "bank_transfer";
/** Paid at the fair stand after ordering on the fair's iPad (ADR 0058); the staff book it. */
export const AT_STAND = "stand";

export function paymentLabel(
  payment: Pick<PaymentOut, "status" | "refunded_cents" | "provider">,
  t: Translate = translator({}),
): string {
  if (payment.status === "captured" && payment.refunded_cents > 0) {
    return t("Teilweise erstattet ({price})", { price: formatPrice(payment.refunded_cents) });
  }
  if (payment.provider === BANK_TRANSFER) {
    return t(BANK_TRANSFER_STATUS_LABELS[payment.status]);
  }
  if (payment.provider === AT_STAND) {
    return t(AT_STAND_STATUS_LABELS[payment.status]);
  }
  return t(PAYMENT_STATUS_LABELS[payment.status]);
}

export const BANK_TRANSFER_STATUS_LABELS = {
  pending: m("Wartet auf Überweisung"),
  captured: m("Überweisung eingegangen"),
  failed: m("Überweisung nicht eingegangen"),
  refunded: m("Zurücküberwiesen"),
} as const satisfies Record<PaymentStatus, string>;

export const AT_STAND_STATUS_LABELS = {
  pending: m("Zahlung am Messestand offen"),
  captured: m("Am Messestand bezahlt"),
  failed: m("Am Messestand nicht bezahlt"),
  refunded: m("Erstattet"),
} as const satisfies Record<PaymentStatus, string>;

export const PAYMENT_STATUS_LABELS = {
  pending: m("Offen bei SumUp"),
  captured: m("Bezahlt"),
  failed: m("Abgelehnt"),
  refunded: m("Erstattet"),
} as const satisfies Record<PaymentStatus, string>;

/** The outcomes of the test payment, as the payment page offers them. */
export const TEST_PAYMENT_METHODS: readonly {
  value: PaymentInMethod;
  label: string;
  description: string;
}[] = [
  {
    value: "succeeds",
    label: m("Zahlung gelingt"),
    description: m("Die Testkarte wird belastet, die Bestellung ist bezahlt."),
  },
  {
    value: "declined",
    label: m("Zahlung wird abgelehnt"),
    description: m("Die Bank lehnt ab. Die Bestellung bleibt offen, du kannst es erneut versuchen."),
  },
  {
    value: "fails",
    label: m("Zahlungsdienst gestört"),
    description: m("Der Dienst antwortet nicht. Es wird nichts abgebucht."),
  },
];

/** Carriers the admin area offers when shipping (free text is allowed too). */
export const CARRIERS = ["DHL", m("Deutsche Post"), "DPD", "GLS", m("Hermes"), m("Österreichische Post")];
