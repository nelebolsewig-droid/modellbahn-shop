"use client";

import type { Route } from "next";
import Link from "next/link";

import { FreeShippingMeter, OrderTotals } from "@/components/shop/order-totals";
import { PaymentMethods } from "@/components/shop/payment-methods";
import { WarrantyNotice } from "@/components/shop/warranty-notice";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ColorDot } from "@/components/ui/color-dot";
import { PendingNotice } from "@/components/ui/pending-notice";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { StatusBadge } from "@/components/ui/status-badge";
import type { CartLineOut, CartOut } from "@/lib/api/generated/model";
import { finishLabel, formatPrice } from "@/lib/catalog/format";
import { errorMessage } from "@/lib/i18n/problems";
import { cartLeadTime, cartLineNote, leadTimeText } from "@/lib/sales/availability";
import { shippingGroups } from "@/lib/sales/countries";
import { useCart, useCartChange } from "@/lib/sales/cart";
import { cn } from "@/lib/utils";
import { useCountryName, useT } from "@/lib/i18n/client";
import type { Translate } from "@/lib/i18n/locale";

/** The cart page: lines with quantities, the totals and the way to the checkout. */
export function CartView() {
  const t = useT();
  const cart = useCart();
  const change = useCartChange();

  if (cart.isPending) {
    return <PendingNotice className="mt-10">{t("Der Warenkorb wird geladen …")}</PendingNotice>;
  }
  if (cart.isError) {
    return (
      <Alert tone="danger" title={t("Der Warenkorb konnte nicht geladen werden")} className="mt-10 max-w-xl">
        <p>{t(errorMessage(cart.error))}</p>
      </Alert>
    );
  }
  const data = cart.data;
  if (data.lines.length === 0) {
    return <EmptyCart />;
  }
  const unavailable = data.lines.filter((line) => !line.available);

  return (
    <div className="mt-10 grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_22rem] lg:gap-14">
      <section aria-label={t("Artikel")}>
        {unavailable.length > 0 ? (
          <Alert tone="danger" title={t("Nicht alles ist so lieferbar")} className="mb-6">
            <p>
              {unavailable.length === 1
                ? t("Ein Artikel ist nicht mehr erhältlich oder nicht in dieser Menge vorrätig. Passe die Menge an oder entferne ihn, dann geht es weiter zur Kasse.")
                : t("{count} Artikel sind nicht mehr erhältlich oder nicht in dieser Menge vorrätig. Passe die Menge an oder entferne sie, dann geht es weiter zur Kasse.", { count: unavailable.length })}
            </p>
          </Alert>
        ) : null}
        <ul className="divide-y divide-line border-y border-line">
          {data.lines.map((line) => (
            <CartLine
              key={line.variant_id}
              line={line}
              busy={change.isPending && change.variables.variantId === line.variant_id}
              onQuantity={(quantity) => change.mutate({ variantId: line.variant_id, quantity })}
            />
          ))}
        </ul>
        <div role="alert" className="not-empty:mt-4">
          {change.isError ? <p className="text-small text-danger">{t(errorMessage(change.error))}</p> : null}
        </div>
        <p className="mt-6">
          <Link href="/katalog" className="text-small font-medium text-accent underline-offset-4 hover:underline">
            {t("← Weiter einkaufen")}
          </Link>
        </p>
      </section>
      <CartSummary cart={data} />
    </div>
  );
}

function CartLine({
  line,
  busy,
  onQuantity,
}: {
  line: CartLineOut;
  busy: boolean;
  onQuantity: (quantity: number) => void;
}) {
  const t = useT();
  const productHref = `/produkte/${line.product_slug}` as Route;
  const variantLabel = finishLabel(line.finish_name, line.color);
  // Still for sale, just not that many: the customer can bring the quantity down.
  const short = !line.available && line.free_units > 0;
  return (
    <li className={cn("grid grid-cols-[5.5rem_minmax(0,1fr)] gap-x-5 gap-y-4 py-6 sm:grid-cols-[7rem_minmax(0,1fr)_auto]", busy && "opacity-70")}>
      <Link
        href={productHref}
        tabIndex={-1}
        aria-hidden="true"
        className={cn("relative aspect-square rounded-md bg-stage p-2", !line.available && "opacity-50 grayscale")}
      >
        {line.image ? <ResponsivePicture image={line.image} alt="" sizes="112px" variant="thumb" /> : null}
      </Link>
      <div className="min-w-0">
        <h3 className="text-body font-medium">
          <Link href={productHref} className="hover:underline hover:underline-offset-4">
            {line.product_name}
          </Link>
        </h3>
        <p className="mt-1 flex items-center gap-2 text-small text-ink-secondary">
          {line.color !== "" ? <ColorDot color={line.color} size="sm" /> : null}
          <span>
            {[line.scale_name, variantLabel].filter(Boolean).join(" · ")}
          </span>
        </p>
        <p className="mt-1 font-mono text-hint text-ink-tertiary">{line.sku}</p>
        {line.available ? (
          <p className="mt-2 text-hint text-ink-tertiary tabular-nums">{t("je {price}", { price: formatPrice(line.unit_price_cents) })}</p>
        ) : null}
        <LineAvailability line={line} />
      </div>
      <div className="col-span-2 flex items-center justify-between gap-4 sm:col-span-1 sm:flex-col sm:items-end sm:justify-start">
        <p className={cn("text-body font-medium tabular-nums sm:order-last sm:mt-auto", !line.available && "text-ink-tertiary line-through")}>
          {formatPrice(line.line_total_cents)}
        </p>
        <div className="flex items-center gap-2">
          {line.available || short ? (
            <QuantityStepper
              value={line.quantity}
              onChange={onQuantity}
              label={`Menge ${line.product_name}, ${line.scale_name}, ${variantLabel}`}
              disabled={busy}
            />
          ) : null}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={busy}
            onClick={() => onQuantity(0)}
            aria-label={`${line.product_name}, ${line.scale_name}, ${variantLabel} entfernen`}
          >
            {t("Entfernen")}
          </Button>
        </div>
      </div>
    </li>
  );
}

/**
 * "Sofort lieferbar", "3 sofort lieferbar, 2 auf Wunsch gefertigt · Lieferzeit 2–4
 * Wochen", or what keeps it from the checkout.
 */
function LineAvailability({ line }: { line: CartLineOut }) {
  const t = useT();
  if (!line.available) {
    return (
      <p className="mt-2 text-hint font-medium text-danger">
        {line.free_units > 0
          ? t("Nur noch {free_units} Stück vorrätig", { free_units: line.free_units })
          : t("Derzeit nicht lieferbar")}
      </p>
    );
  }
  const note = cartLineNote(line);
  return (
    <p className="mt-2 flex flex-wrap items-baseline gap-x-2">
      <StatusBadge tone={note.tone}>{note.label}</StatusBadge>
      {line.availability === "made_to_order" && note.detail ? <span className="text-hint text-ink-tertiary">· {note.detail}</span> : null}
    </p>
  );
}

/**
 * When the parcel can leave: once the last piece made for the customer is done, or (with
 * `fromShelf`, at the checkout) within days when everything lies on the shelf.
 */
export function DeliveryNote({ cart, fromShelf = false, className }: { cart: CartOut; fromShelf?: boolean; className?: string }) {
  const t = useT();
  const weeks = cartLeadTime(cart.lines);
  if (weeks === null) {
    return fromShelf ? (
      <p className={cn("rounded-sm bg-sunken px-4 py-3 text-small text-ink-secondary", className)}>
        {t("Alles ist vorrätig. Wir verschicken dein Paket in der Regel 1–3 Werktage, nachdem deine Zahlung eingegangen ist.")}
      </p>
    ) : null;
  }
  return (
    <p className={cn("rounded-sm bg-accent-subtle px-4 py-3 text-small text-accent", className)}>
      {t("Mindestens ein Modell wird nach Bestellung gefertigt. Wir schicken alles zusammen in voraussichtlich {leadTimeText}.", { leadTimeText: leadTimeText(weeks) })}
    </p>
  );
}

/** "In die übrigen EU-Länder: 16,90 €." – the terms of the countries not chosen, grouped. */
function otherTerms(cart: CartOut, t: Translate, countryName: (code: string, german: string) => string): string {
  const other = cart.countries.filter((country) => country.code !== cart.shipping_country.code);
  return shippingGroups(other)
    .map((group) => {
      const first = group[0];
      if (first === undefined) {
        return "";
      }
      const where = group.length === 1 ? t("Nach {name}", { name: countryName(first.code, first.name) }) : t("In die übrigen EU-Länder");
      const free = first.free_from_cents === null ? "" : t(", ab {price} kostenlos", { price: formatPrice(first.free_from_cents) });
      return `${where}: ${formatPrice(first.rate_cents)}${free}.`;
    })
    .join(" ");
}

function CartSummary({ cart }: { cart: CartOut }) {
  const t = useT();
  const countryName = useCountryName();
  return (
    <aside aria-label={t("Summe")} className="rounded-lg bg-surface p-6 sm:p-8 lg:sticky lg:top-8">
      <h2 className="text-heading">{t("Übersicht")}</h2>
      <OrderTotals totals={cart.totals} countryName={countryName(cart.shipping_country.code, cart.shipping_country.name)} className="mt-6" />
      <FreeShippingMeter
        country={cart.shipping_country}
        subtotalCents={cart.totals.subtotal_cents}
        className="mt-6"
      />
      <DeliveryNote cart={cart} className="mt-6" />
      {cart.ready_for_checkout ? (
        <Button asChild className="mt-8 w-full">
          <Link href="/kasse">{t("Zur Kasse")}</Link>
        </Button>
      ) : (
        <Button type="button" className="mt-8 w-full" disabled>
          {t("Zur Kasse")}
        </Button>
      )}
      <p className="mt-4 text-hint text-ink-tertiary">
        {otherTerms(cart, t, countryName)}{" "}
        <Link href="/versand" className="underline underline-offset-4 hover:text-ink">
          {t("Versand und Lieferung")}
        </Link>
      </p>
      <PaymentMethods className="mt-2 text-hint text-ink-tertiary" />
      <WarrantyNotice compact className="mt-6" />
    </aside>
  );
}

function EmptyCart() {
  const t = useT();
  return (
    <div className="mt-12 flex flex-col items-start gap-6 rounded-lg bg-surface p-8 sm:flex-row sm:items-center sm:p-10">
      {/* An empty goods wagon on a short track. */}
      <svg viewBox="0 0 120 64" className="h-16 w-30 shrink-0 text-drawing-line" fill="none" stroke="currentColor" strokeWidth="1.2" aria-hidden="true">
        <path d="M14 18h92v28H14z" />
        <path d="M14 18l8-8h76l8 8" strokeDasharray="3 3" />
        <circle cx="34" cy="52" r="6" />
        <circle cx="86" cy="52" r="6" />
        <path d="M2 58h116" />
        <path d="M8 58v4M24 58v4M40 58v4M56 58v4M72 58v4M88 58v4M104 58v4" />
      </svg>
      <div>
        <h2 className="text-heading">{t("Dein Warenkorb ist noch leer")}</h2>
        <p className="mt-2 text-ink-secondary">{t("Hier findest du alle Produkte, in jedem Maßstab und jeder Ausführung.")}</p>
        <Button asChild className="mt-6">
          <Link href="/katalog">{t("Zu den Produkten")}</Link>
        </Button>
      </div>
    </div>
  );
}
