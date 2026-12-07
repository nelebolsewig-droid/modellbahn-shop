"use client";

import Link from "next/link";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { QuantityStepper } from "@/components/ui/quantity-stepper";
import { StatusBadge } from "@/components/ui/status-badge";
import type { VariantAvailabilityOut } from "@/lib/api/generated/model";
import { errorMessage } from "@/lib/i18n/problems";
import { availabilityFor, availabilityNote, buyLabel, orderableMax } from "@/lib/sales/availability";
import { useCart, useCartChange } from "@/lib/sales/cart";
import { announceCartAdded } from "@/lib/sales/cart-added";
import { useLocale, useT } from "@/lib/i18n/client";

type AddToCartProps = {
  variantId: string;
  /** "Stellwerk Altenau · H0 · bemalt", for the confirmation. */
  title: string;
  /** What the shelf says; undefined while it loads (the cart checks again anyway). */
  availability?: VariantAvailabilityOut;
};

/**
 * Quantity and "In den Warenkorb". Adding counts on top of what is already in the
 * cart; the confirmation stays until the selection changes (the parent remounts it).
 */
export function AddToCart({ variantId, title, availability }: AddToCartProps) {
  const t = useT();
  const locale = useLocale();
  const [quantity, setQuantity] = useState(1);
  const cart = useCart();
  const change = useCartChange();
  const inCart = cart.data?.lines.find((line) => line.variant_id === variantId)?.quantity ?? 0;
  const max = Math.max(1, orderableMax(availability) - inCart);
  const state = availability ? availabilityFor(availability, inCart + quantity) : null;
  const note = availability && state ? availabilityNote(state, availability.free_units, availability, t, locale) : null;
  const soldOut = state === "unavailable";

  const add = () => {
    const added = Math.min(99, inCart + quantity) - inCart;
    change.mutate(
      { variantId, quantity: inCart + added },
      { onSuccess: () => announceCartAdded({ variantId, title, quantity: added }) },
    );
  };

  return (
    <div>
      <div aria-live="polite" className="mb-5 min-h-6">
        {note ? (
          <p className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <StatusBadge tone={note.tone} className="text-small">
              {note.label}
            </StatusBadge>
            {note.detail ? <span className="text-small text-ink-secondary">{note.detail}</span> : null}
          </p>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <QuantityStepper
          value={Math.min(quantity, max)}
          onChange={setQuantity}
          max={max}
          label={t("Menge")}
          disabled={change.isPending || soldOut}
        />
        <Button
          type="button"
          onClick={add}
          disabled={change.isPending || cart.isPending || soldOut}
          aria-busy={change.isPending || undefined}
          className="min-w-52"
        >
          {change.isPending
            ? t("Wird hinzugefügt …")
            : soldOut
              ? t("Derzeit nicht lieferbar")
              : buyLabel(state, availability, t)}
        </Button>
      </div>
      <div role="status" className="not-empty:mt-4">
        {change.isSuccess ? (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-small">
            <span className="inline-flex items-center gap-2 font-medium text-success">
              <svg viewBox="0 0 20 20" className="size-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                <path d="m4.5 10.5 3.5 3.5 7.5-8" />
              </svg>
              {t("Im Warenkorb:")} {title}
            </span>
            <Link href="/warenkorb" className="font-medium text-accent underline-offset-4 hover:underline">
              {t("Zum Warenkorb")} ({change.data.item_count})
            </Link>
          </p>
        ) : null}
      </div>
      {change.isError ? (
        <Alert tone="danger" title={t("Das hat nicht geklappt")} className="mt-4">
          <p>{t(errorMessage(change.error))}</p>
        </Alert>
      ) : null}
    </div>
  );
}
