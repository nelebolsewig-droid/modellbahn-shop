"use client";

import type { Route } from "next";
import Link from "next/link";

import { ResponsivePicture } from "@/components/ui/responsive-picture";
import type { AddressOut, OrderLineOut, OrderOut } from "@/lib/api/generated/model";
import { formatPrice } from "@/lib/catalog/format";
import { formatClock } from "@/lib/format";
import { readyBy, type LeadTime } from "@/lib/sales/availability";
import { cn } from "@/lib/utils";
import { useLongDate, useCountryName, useT } from "@/lib/i18n/client";

/*
 * The pieces every view of an order shares: the shop's status page, the customer's
 * order history and the admin area.
 */

type Station = { label: string; at: string | null; done?: boolean; note?: string | undefined };

function leadTime(order: OrderOut): LeadTime {
  return [order.lead_time_min_weeks ?? 0, order.lead_time_max_weeks ?? 0];
}

/** Some pieces were made for the customer (the checkout named a lead time). */
function madeToOrder(order: OrderOut): boolean {
  return (order.lead_time_max_weeks ?? 0) > 0;
}

/**
 * The order's way as a timetable line: placed, paid, shipped. Reached stations are
 * filled, the line between them drawn; a cancelled order ends in its own station.
 */
export function OrderTimeline({ order, className }: { order: OrderOut; className?: string }) {
  const t = useT();
  const longDate = useLongDate();
  const stations: Station[] =
    order.status === "cancelled"
      ? [
          { label: t("Bestellt"), at: order.placed_at },
          ...(order.paid_at ? [{ label: t("Bezahlt"), at: order.paid_at }] : []),
          { label: t("Storniert"), at: order.cancelled_at },
        ]
      : [
          { label: t("Bestellt"), at: order.placed_at },
          { label: t("Bezahlt"), at: order.paid_at },
          // Made for the customer: a station of its own, so the weeks between paying and
          // shipping read as work in progress, not as standing still.
          ...(madeToOrder(order)
            ? [
                {
                  label: order.shipped_at ? t("Gefertigt") : t("Wird gefertigt"),
                  at: null,
                  done: order.shipped_at !== null,
                  note:
                    order.shipped_at || !order.paid_at
                      ? undefined
                      : t("bis ca. {longDate}", { longDate: longDate(readyBy(order.paid_at, leadTime(order))) }),
                },
              ]
            : []),
          { label: t("Versendet"), at: order.shipped_at },
        ];
  const isDone = (station: Station) => station.at !== null || station.done === true;
  const reached = stations.filter(isDone).length;
  // The station being worked on right now: paid, not yet shipped, made to order.
  const working = order.status === "paid" && madeToOrder(order) ? reached : -1;

  return (
    <ol aria-label={t("Verlauf der Bestellung")} className={cn("grid", className)} style={{ gridTemplateColumns: `repeat(${stations.length}, minmax(0, 1fr))` }}>
      {stations.map((station, index) => {
        const done = isDone(station);
        const current = index === working;
        const cancelled = order.status === "cancelled" && index === stations.length - 1;
        return (
          <li key={station.label} className="relative pt-7">
            {/* The track to the next station. */}
            {index < stations.length - 1 ? (
              <span
                aria-hidden="true"
                className={cn(
                  "absolute top-[0.6875rem] left-3 h-0.5 w-full",
                  index + 1 < reached ? "bg-selected" : "bg-line-strong",
                )}
              />
            ) : null}
            <span
              aria-hidden="true"
              className={cn(
                "absolute top-1 left-0 size-6 rounded-full border-2",
                done
                  ? cancelled
                    ? "border-ink-secondary bg-ink-secondary"
                    : "border-selected bg-selected"
                  : current
                    ? "border-accent bg-canvas"
                    : "border-line-strong bg-canvas",
                current && "motion-safe:animate-lamp-pulse",
                done && index === reached - 1 && !cancelled && order.status !== "shipped" && "ring-4 ring-accent-subtle",
              )}
            />
            <p className={cn("text-small font-medium", !done && !current && "text-ink-tertiary", current && "text-accent")}>
              {station.label}
              <span className="sr-only">{done ? "" : current ? t(" (gerade)") : t(" (noch nicht)")}</span>
            </p>
            {station.note ? <p className="mt-0.5 text-hint text-ink-tertiary">{station.note}</p> : null}
            {station.at ? (
              <p className="mt-0.5 text-hint text-ink-tertiary">
                <time dateTime={station.at}>
                  {longDate(new Date(station.at))}, {formatClock(new Date(station.at))}
                </time>
              </p>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}

/** The ordered articles with photo, quantity and price as they were bought. */
export function OrderLines({ lines, linkToProducts = true }: { lines: readonly OrderLineOut[]; linkToProducts?: boolean }) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {lines.map((line) => (
        <li key={`${line.variant_id}-${line.sku}`} className="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-center gap-5 py-4">
          <span className="relative aspect-square rounded-md bg-stage p-1.5">
            {line.image ? <ResponsivePicture image={line.image} alt="" sizes="72px" variant="thumb" /> : null}
          </span>
          <span className="min-w-0">
            <span className="block font-medium">
              {linkToProducts ? (
                <Link href={`/produkte/${line.product_slug}` as Route} className="hover:underline hover:underline-offset-4">
                  {line.title}
                </Link>
              ) : (
                line.title
              )}
            </span>
            <span className="mt-1 block text-hint text-ink-tertiary">
              <span className="font-mono">{line.sku}</span> · {line.quantity} × {formatPrice(line.unit_price_cents)}
            </span>
          </span>
          <span className="tabular-nums">{formatPrice(line.line_total_cents)}</span>
        </li>
      ))}
    </ul>
  );
}

/** A postal address as printed on the parcel. */
export function PostalAddress({ address, className }: { address: AddressOut; className?: string }) {
  const countryName = useCountryName();
  return (
    <address className={cn("text-small not-italic", className)}>
      {address.recipient}
      <br />
      {address.street}
      <br />
      {address.postal_code} {address.city}
      <br />
      {countryName(address.country_code, address.country_name)}
    </address>
  );
}
