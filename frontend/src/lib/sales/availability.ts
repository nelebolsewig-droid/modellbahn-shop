/*
 * Whether a variant can be delivered, in the shop's words. Mirrors the backend
 * (inventory/domain/availability.py): enough free pieces on the shelf ship at once;
 * beyond them the workshop makes more within the lead time (every model, unless it is a
 * one-off, ADR 0029); anything else cannot be ordered right now. The words say how many
 * ship at once and that the rest is made, never that the whole line is.
 */

import type { StatusTone } from "@/components/ui/status-badge";
import type { Availability, CartLineOut, VariantAvailabilityOut } from "@/lib/api/generated/model";

export type LeadTime = readonly [min: number, max: number];

/** "4–6 Wochen", "3 Wochen", "1 Woche". */
export function leadTimeText([min, max]: LeadTime): string {
  if (min === max) {
    return min === 1 ? "1 Woche" : `${min} Wochen`;
  }
  return `${min}–${max} Wochen`;
}

/** The day by which a lead time counted from ``from`` runs out (its longer end). */
export function readyBy(from: string, [, max]: LeadTime): Date {
  const date = new Date(from);
  date.setDate(date.getDate() + max * 7);
  return date;
}

function leadTimeOf(min: number | null, max: number | null): LeadTime | null {
  return min === null || max === null ? null : [min, max];
}

/** The answer for `wanted` pieces, from what the availability endpoint says about one. */
export function availabilityFor(info: VariantAvailabilityOut, wanted: number): Availability {
  if (info.free_units >= wanted) {
    return "in_stock";
  }
  return info.lead_time_min_weeks !== null ? "made_to_order" : "unavailable";
}

/** How many of a variant fit in the cart: the shelf limits only what is not made to order. */
export function orderableMax(info: VariantAvailabilityOut | undefined, cap = 99): number {
  if (info === undefined || info.lead_time_min_weeks !== null) {
    return cap;
  }
  return Math.min(cap, info.free_units);
}

export type AvailabilityNote = { label: string; tone: StatusTone; detail: string | null };

/** What a note needs to know about how a variant is made beyond the stock (ADR 0041). */
type Making = {
  lead_time_min_weeks: number | null;
  lead_time_max_weeks: number | null;
  preorder?: boolean;
  available_from?: string | null;
};

/** "15. Januar 2027" for an ISO day ("2027-01-15"), in German. */
export function dayText(iso: string): string {
  const [year = 0, month = 1, day = 1] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
}

/** Whether an ISO day ("2027-01-15") is still ahead of today, in the shop's time. */
export function isAhead(iso: string, today: Date = new Date()): boolean {
  const local = new Date(today.getTime() - today.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
  return iso > local;
}

/**
 * "voraussichtlich lieferbar ab 15. Januar 2027" for a pre-order whose day is still ahead,
 * else "Lieferzeit 2–4 Wochen".
 */
function whenText(making: Making, weeks: LeadTime | null): string | null {
  if (making.preorder && making.available_from && isAhead(making.available_from)) {
    return `voraussichtlich lieferbar ab ${dayText(making.available_from)}`;
  }
  return weeks ? `Lieferzeit ${leadTimeText(weeks)}` : null;
}

/** The words for pieces beyond the stock: "Vorbestellung" or "Auf Wunsch gefertigt". */
function madeLabel(making: Making): string {
  return making.preorder ? "Vorbestellung" : "Auf Wunsch gefertigt";
}

/** The button: "Vorbestellen" when what is added is a pre-order, else "In den Warenkorb". */
export function buyLabel(availability: Availability | null, making: Making | undefined): string {
  return availability === "made_to_order" && making?.preorder ? "Vorbestellen" : "In den Warenkorb";
}

/** Up to this many pieces on the shelf, the shop says how few are left. */
const FEW = 3;

/**
 * Badge text and tone for a variant on its page, plus a quieter second line: "Nur noch
 * 3 Stück sofort lieferbar – weitere auf Wunsch gefertigt (Lieferzeit 2–4 Wochen)" when
 * the shelf runs short of a model that is made again; "Vorbestellung · voraussichtlich
 * lieferbar ab …" for a pre-order (ADR 0041).
 */
export function availabilityNote(
  availability: Availability,
  freeUnits: number,
  leadTime: Making,
): AvailabilityNote {
  const weeks = leadTimeOf(leadTime.lead_time_min_weeks, leadTime.lead_time_max_weeks);
  const few = freeUnits > 0 && freeUnits <= FEW;
  if (weeks !== null && availability !== "unavailable" && freeUnits > 0 && (few || availability === "made_to_order")) {
    const more = leadTime.preorder ? "weitere vorbestellbar" : "weitere auf Wunsch gefertigt";
    return {
      label: `Nur noch ${freeUnits} Stück sofort lieferbar`,
      tone: availability === "in_stock" ? "success" : "accent",
      detail: `– ${more} (${whenText(leadTime, weeks)})`,
    };
  }
  if (availability === "in_stock") {
    return {
      label: "Sofort lieferbar",
      tone: "success",
      // Honest scarcity: only shown when it is really just a few.
      detail: few ? `Nur noch ${freeUnits} Stück` : null,
    };
  }
  if (availability === "made_to_order") {
    return { label: madeLabel(leadTime), tone: "accent", detail: whenText(leadTime, weeks) };
  }
  return { label: "Derzeit nicht lieferbar", tone: "neutral", detail: null };
}

/**
 * A cart line in the shop's words: "Sofort lieferbar", "3 sofort lieferbar, 2 auf Wunsch
 * gefertigt · Lieferzeit 2–4 Wochen", "Auf Wunsch gefertigt · Lieferzeit …", or the same
 * with "vorbestellt" / "Vorbestellung" for a pre-order.
 */
export function cartLineNote(line: CartLineOut): AvailabilityNote {
  const weeks = leadTimeOf(line.lead_time_min_weeks, line.lead_time_max_weeks);
  if (line.availability === "in_stock") {
    return { label: "Sofort lieferbar", tone: "success", detail: null };
  }
  if (line.availability === "unavailable") {
    return availabilityNote(line.availability, line.free_units, line);
  }
  const detail = whenText(line, weeks);
  const fromShelf = Math.min(line.free_units, line.quantity);
  if (fromShelf <= 0) {
    return { label: madeLabel(line), tone: "accent", detail };
  }
  const made = line.quantity - fromShelf;
  return {
    label: `${fromShelf} sofort lieferbar, ${made} ${line.preorder ? "vorbestellt" : "auf Wunsch gefertigt"}`,
    tone: "accent",
    detail,
  };
}

/** The longest lead time of the lines that are built to order; null if all ship at once. */
export function cartLeadTime(lines: readonly CartLineOut[]): LeadTime | null {
  let result: LeadTime | null = null;
  for (const line of lines) {
    const weeks = leadTimeOf(line.lead_time_min_weeks, line.lead_time_max_weeks);
    if (line.available && line.availability === "made_to_order" && weeks !== null) {
      result = result === null ? weeks : [Math.max(result[0], weeks[0]), Math.max(result[1], weeks[1])];
    }
  }
  return result;
}
