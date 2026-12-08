"use client";

import type { Route } from "next";
import Link from "next/link";

import { RegistrationForm } from "@/components/account/registration-form";
import { BankTransferDetails } from "@/components/shop/bank-transfer-details";
import { InvoiceDocuments } from "@/components/shop/invoice-documents";
import { OrderLines, OrderTimeline, PostalAddress } from "@/components/shop/order-parts";
import { WorkshopTicker } from "@/components/shop/workshop-ticker";
import { OrderTotals } from "@/components/shop/order-totals";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PendingNotice } from "@/components/ui/pending-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import type { OrderOut } from "@/lib/api/generated/model";
import { getGetOrderInvoiceDocumentUrl, useGetOrderByToken } from "@/lib/api/generated/store-sales/store-sales";
import { isApiProblem } from "@/lib/api/problem";
import { formatPrice } from "@/lib/catalog/format";
import { formatClock } from "@/lib/format";
import { errorMessage } from "@/lib/i18n/problems";
import {
  AT_STAND,
  BANK_TRANSFER,
  CANCEL_REASON_LABELS,
  ORDER_STATUS_LABELS,
  ORDER_STATUS_TONES,
  paymentLabel,
} from "@/lib/sales/labels";
import { leadTimeText, readyBy } from "@/lib/sales/availability";
import { useCustomerSession } from "@/lib/session/customer";
import { useLongDate, useCountryName, useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";
import { rich } from "@/lib/i18n/rich";

/** The status page behind the link in the order e-mails: works without an account. */
export function OrderStatusView({ token }: { token: string }) {
  const t = useT();
  const order = useGetOrderByToken(token);

  if (order.isPending) {
    return <PendingNotice>{t("Deine Bestellung wird geladen …")}</PendingNotice>;
  }
  if (order.isError) {
    const missing = isApiProblem(order.error) && order.error.status === 404;
    return (
      <div className="max-w-xl space-y-6">
        <Alert tone="danger" title={missing ? t("Diese Bestellung gibt es nicht") : t("Die Bestellung konnte nicht geladen werden")}>
          <p>
            {missing
              ? t("Prüfe bitte den Link aus deiner E-Mail; er muss vollständig sein.")
              : t(errorMessage(order.error))}
          </p>
        </Alert>
        <Button asChild variant="secondary">
          <Link href="/">{t("Zur Startseite")}</Link>
        </Button>
      </div>
    );
  }
  return <OrderDetails order={order.data} payHref={`/bestellung/${token}/bezahlen` as Route} />;
}

type OrderDetailsProps = {
  order: OrderOut;
  /** Where to pay an open order; absent where paying is not offered. */
  payHref?: Route;
};

/** Headline, timeline, lines, totals and address of an order, for the customer. */
export function OrderDetails({ order, payHref }: OrderDetailsProps) {
  const t = useT();
  const countryName = useCountryName();
  const headline = t(HEADLINES[order.status]);
  return (
    <div>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-2 font-mono text-hint text-ink-tertiary">
        <span>{t("Bestellung {number}", { number: order.number })}</span>
        <StatusBadge tone={ORDER_STATUS_TONES[order.status]}>{t(ORDER_STATUS_LABELS[order.status])}</StatusBadge>
      </p>
      <h1 className="mt-4 text-title sm:text-display">{headline}</h1>
      <div className="mt-5 max-w-2xl space-y-3 text-body-lg text-ink-secondary">
        <StatusText order={order} />
      </div>
      {order.bank_transfer ? (
        <section aria-labelledby="ueberweisung" className="mt-10 max-w-3xl rounded-lg border border-line bg-surface p-6 sm:p-8">
          <h2 id="ueberweisung" className="label-caps text-ink-tertiary">
            {t("Überweisung")}
          </h2>
          <BankTransferDetails transfer={order.bank_transfer} token={order.public_token} className="mt-5" />
        </section>
      ) : order.status === "pending_payment" && payHref && !paysAtStand(order) ? (
        <Button asChild className="mt-8">
          <Link href={payHref}>{t("Jetzt {price} bezahlen", { price: formatPrice(order.totals.total_cents) })}</Link>
        </Button>
      ) : null}

      <OrderTimeline order={order} className="mt-12 max-w-2xl" />
      <WorkshopTicker order={order} className="mt-8 max-w-2xl" />

      <div className="mt-14 grid items-start gap-12 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-16">
        <section aria-labelledby="artikel">
          <h2 id="artikel" className="label-caps text-ink-tertiary">
            {t("Artikel")}
          </h2>
          <div className="mt-4">
            <OrderLines lines={order.lines} />
          </div>
          <OrderTotals totals={order.totals} countryName={countryName(order.shipping_address.country_code, order.shipping_address.country_name)} className="mt-6 sm:ml-auto sm:max-w-sm" />
        </section>
        <aside className="space-y-8">
          {order.status !== "cancelled" ? <GuestAccountOffer order={order} /> : null}
          <section aria-labelledby="lieferadresse">
            <h2 id="lieferadresse" className="label-caps text-ink-tertiary">
              {t("Lieferadresse")}
            </h2>
            <PostalAddress address={order.shipping_address} className="mt-3" />
          </section>
          <section aria-labelledby="kontakt">
            <h2 id="kontakt" className="label-caps text-ink-tertiary">
              {t("E-Mail-Adresse")}
            </h2>
            <p className="mt-3 text-small break-all">{order.email}</p>
          </section>
          {order.invoices.length > 0 ? (
            <section aria-labelledby="rechnungen">
              <h2 id="rechnungen" className="label-caps text-ink-tertiary">
                {order.invoices.length > 1 ? t("Rechnungen") : t("Rechnung")}
              </h2>
              <InvoiceDocuments
                invoices={order.invoices}
                urlOf={(invoice) => getGetOrderInvoiceDocumentUrl(order.public_token, invoice.id)}
                className="mt-3"
              />
            </section>
          ) : null}
          {order.status === "paid" || order.status === "shipped" ? (
            <section aria-labelledby="widerruf">
              <h2 id="widerruf" className="label-caps text-ink-tertiary">
                {t("Widerruf")}
              </h2>
              <p className="mt-3 text-small text-ink-secondary">
                {t("Du kannst diese Bestellung innerhalb von 14 Tagen nach Erhalt der Ware widerrufen.")}
              </p>
              <Link
                href={`/widerruf/erklaeren?bestellung=${encodeURIComponent(order.number)}` as Route}
                className="mt-2 inline-block text-small font-medium text-ink underline underline-offset-4 hover:text-accent"
              >
                {t("Vertrag widerrufen")}
              </Link>
            </section>
          ) : null}
          {order.payments.length > 0 ? (
            <section aria-labelledby="zahlungen">
              <h2 id="zahlungen" className="label-caps text-ink-tertiary">
                {t("Zahlungen")}
              </h2>
              <ul className="mt-3 space-y-1 text-small">
                {order.payments.map((payment) => (
                  <li key={payment.created_at} className="flex justify-between gap-4">
                    <span>
                      {paymentLabel(payment, t)}
                      <span className="text-ink-tertiary"> · {formatClock(new Date(payment.created_at))}</span>
                    </span>
                    <span className="tabular-nums">{formatPrice(payment.amount_cents)}</span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}

const HEADLINES = {
  pending_payment: m("Fast geschafft"),
  paid: m("Danke für deine Bestellung!"),
  shipped: m("Dein Paket ist unterwegs"),
  cancelled: m("Bestellung storniert"),
} as const satisfies Record<OrderOut["status"], string>;

function StatusText({ order }: { order: OrderOut }) {
  const t = useT();
  const longDate = useLongDate();
  switch (order.status) {
    case "pending_payment":
      if (paysAtStand(order)) {
        return <p>{t("Deine Bestellung ist angelegt. Du bezahlst direkt bei uns am Messestand; danach bekommst du eine E-Mail und wir legen los.")}</p>;
      }
      if (order.bank_transfer) {
        return (
          <p>
            {t("Deine Bestellung ist angelegt und wartet auf deine Überweisung. Sobald das Geld da ist, bekommst du eine E-Mail und wir machen dein Paket fertig.")}
          </p>
        );
      }
      return (
        <p>
          {t("Deine Bestellung ist angelegt und wartet auf die Zahlung.")}
          {order.payment_due_at ? (
            <>
              {" "}
              {t("Bitte bezahle bis {longDate}, {clock} Uhr; danach stornieren wir sie automatisch.", {
                longDate: longDate(new Date(order.payment_due_at)),
                clock: formatClock(new Date(order.payment_due_at)),
              })}
            </>
          ) : null}
        </p>
      );
    case "paid": {
      const weeks = leadTimeOf(order);
      if (weeks) {
        return (
          <p>
            {rich(
              t(
                "Die Zahlung ist eingegangen, die Bestellung ist verbindlich. Was nicht im Regal lag, fertigen wir jetzt für dich ({leadTime}). Wir schicken alles zusammen in einem Paket, voraussichtlich bis {date}, und schreiben dir an {email}, sobald es unterwegs ist.",
                { leadTime: leadTimeText(weeks) },
              ),
              {
                date: <span className="text-ink">{longDate(readyBy(order.paid_at ?? order.placed_at, weeks))}</span>,
                email: <span className="text-ink">{order.email}</span>,
              },
            )}
          </p>
        );
      }
      return (
        <p>
          {rich(
            t("Die Zahlung ist eingegangen, die Bestellung ist verbindlich. Wir bereiten alles vor und schreiben dir an {email}, sobald das Paket unterwegs ist."),
            { email: <span className="text-ink">{order.email}</span> },
          )}
        </p>
      );
    }
    case "shipped":
      return (
        <p>
          {t("Wir haben deine Bestellung verschickt.")}
          {order.tracking_number ? (
            <>
              {" "}
              {rich(
                order.carrier
                  ? t("Die Sendungsnummer bei {carrier} ist {number}.", { carrier: order.carrier })
                  : t("Die Sendungsnummer ist {number}."),
                { number: <span className="font-mono text-ink">{order.tracking_number}</span> },
              )}
            </>
          ) : null}{" "}
          {t("Viel Freude beim Bauen!")}
        </p>
      );
    case "cancelled":
      return (
        <>
          <p>{order.cancel_reason ? t(CANCEL_REASON_LABELS[order.cancel_reason]) : t("Die Bestellung ist storniert.")}</p>
          {order.payments.some((payment) => payment.status === "refunded") ? (
            <p>
              {order.payments.some((payment) => payment.provider === BANK_TRANSFER)
                ? t("Den bezahlten Betrag überweisen wir auf das Konto zurück, von dem deine Überweisung kam.")
                : t("Den bezahlten Betrag erstatten wir auf dem Weg, auf dem du bezahlt hast.")}
            </p>
          ) : null}
        </>
      );
  }
}

function leadTimeOf(order: OrderOut): readonly [number, number] | null {
  const min = order.lead_time_min_weeks ?? null;
  const max = order.lead_time_max_weeks ?? null;
  return min !== null && max !== null ? [min, max] : null;
}

/**
 * Ordered as a guest: an account in one step, with the name and address of the order.
 * Once the address is confirmed, this order (and every earlier one) shows up there.
 */
function GuestAccountOffer({ order }: { order: OrderOut }) {
  const t = useT();
  const session = useCustomerSession();
  if (session.status !== "anonymous") {
    return null;
  }
  return (
    <section aria-labelledby="konto-anlegen" className="rounded-lg border border-line bg-surface p-6">
      <h2 id="konto-anlegen" className="text-body font-semibold">
        {t("Konto in einem Schritt")}
      </h2>
      <p className="mt-2 text-small text-ink-secondary">
        {t("Nur noch ein Passwort: Dann findest du diese Bestellung unter „Mein Konto“ und bestellst beim nächsten Mal mit gespeicherter Adresse.")}
      </p>
      <div className="mt-5">
        <RegistrationForm preset={{ display_name: order.shipping_address.recipient, email: order.email }} />
      </div>
    </section>
  );
}

/** Ordered on the fair's iPad, to be paid at the stand (ADR 0058): no payment page. */
function paysAtStand(order: OrderOut): boolean {
  return order.payments.some((payment) => payment.status === "pending" && payment.provider === AT_STAND);
}
