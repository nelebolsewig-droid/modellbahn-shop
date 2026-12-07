import Link from "next/link";
import type { Route } from "next";

import { formatPrice } from "@/lib/catalog/format";

import { isPartnerLabel } from "./partner-logo";
import { PhotoMark } from "./photo-mark";
import { ResponsivePicture, type PictureImage } from "./responsive-picture";
import { SpecLine } from "./spec-line";
import { translator, type Translate } from "@/lib/i18n/locale";

type ProductCardProps = {
  href: Route;
  name: string;
  /** Scales for sale, by name, e.g. ["H0", "1:24"]. */
  scales: readonly string[];
  priceFromCents: number | null;
  /** Several prices behind it (kit and finished model, other scales): "ab" before the price. */
  priceVaries?: boolean;
  /** The visitor's language for the card's own words (server and client parents pass theirs). */
  t?: Translate;
  image: PictureImage | null;
  /** What the model is sold as, by name ("Bausatz", "Fertigmodell"), shown on the photo. */
  finishes?: readonly string[];
  /** The label it is sold under; a partner label's logo (not adp's) is shown on the photo. */
  label?: string;
  /** The first cards of a page are above the fold. */
  priority?: boolean;
};

/**
 * A product in the catalogue. The whole card is the link; there is no button on it. Only
 * the name in bold, no summary below it: that only repeated name, scale and finish.
 */
export function ProductCard({
  href,
  name,
  scales,
  priceFromCents,
  priceVaries = true,
  image,
  finishes = [],
  label,
  priority = false,
  t = translator({}),
}: ProductCardProps) {
  const partner = isPartnerLabel(label) ? label : null;
  return (
    <Link href={href} className="group block rounded-md">
      <div className="relative aspect-square rounded-md bg-stage transition-colors duration-150 group-hover:bg-sunken">
        {image ? (
          <>
            <div className="absolute inset-6">
              <ResponsivePicture
                image={image}
                alt=""
                sizes="(min-width: 1024px) 30vw, (min-width: 640px) 45vw, 90vw"
                priority={priority}
              />
            </div>
            <PhotoMark finishes={finishes} partner={partner} size="small" />
          </>
        ) : (
          <p className="absolute inset-0 flex items-center justify-center label-caps text-ink-tertiary">
            {t("Foto folgt")}
          </p>
        )}
      </div>
      {/* The name has the whole width; scales and price share the line below. */}
      <h3 className="mt-4 text-[1.25rem] leading-7 font-bold tracking-[-0.01em] text-ink hyphens-auto break-words group-hover:underline group-hover:underline-offset-4">
        {name}
      </h3>
      <div className="mt-1 flex items-baseline justify-between gap-4">
        {scales.length > 0 ? <SpecLine values={scales} size="small" /> : <span />}
        {priceFromCents !== null ? (
          <p className="shrink-0 text-small text-ink-secondary tabular-nums">
            {priceVaries ? t("ab {price}", { price: formatPrice(priceFromCents) }) : formatPrice(priceFromCents)}
          </p>
        ) : null}
      </div>
    </Link>
  );
}
