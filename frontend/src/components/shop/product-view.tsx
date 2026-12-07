"use client";

import Link from "next/link";
import { useMemo, useRef, useState } from "react";

import { AddToCart } from "@/components/shop/add-to-cart";
import { BuyBar } from "@/components/shop/buy-bar";
import { ColorDot } from "@/components/ui/color-dot";
import { OptionGroup, OptionPill } from "@/components/ui/option-pill";
import { PartnerLogo, isPartnerLabel } from "@/components/ui/partner-logo";
import { ProductStage, type StageItem } from "@/components/ui/product-stage";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { RadioGroup } from "@/components/ui/radio-group";
import { ScaleTile } from "@/components/ui/scale-tile";
import { SpecLine } from "@/components/ui/spec-line";
import { useGetProductAvailability } from "@/lib/api/generated/store-inventory/store-inventory";
import type { KitPartOut, StoreGalleryItemOut, StoreProductOut, StoreScaleOut } from "@/lib/api/generated/model";
import { sameColor } from "@/lib/catalog/colors";
import {
  dimensionsLine,
  finishLabel,
  formatGrams,
  scaleSpec,
  formatPrice,
  formatProductNumber,
} from "@/lib/catalog/format";
import { DECALS_SLUG } from "@/lib/catalog/decals";
import { scaleLabel } from "@/lib/catalog/scales";
import { caps, cn } from "@/lib/utils";
import { useT } from "@/lib/i18n/client";
import type { Translate } from "@/lib/i18n/locale";
import { rich } from "@/lib/i18n/rich";

/** The price on a scale's tile: that of the chosen finish, else the lowest, "ab" only if prices differ. */
function scaleNote(scale: StoreScaleOut, selection: Selection, t: Translate): string {
  const chosen = variantFor(scale, selection.finish, selection.color);
  if (chosen && chosen.finish_code === selection.finish) {
    return formatPrice(chosen.price_cents);
  }
  const prices = scale.variants.map((v) => v.price_cents);
  const lowest = Math.min(...prices);
  return prices.some((cents) => cents !== lowest) ? t("ab {price}", { price: formatPrice(lowest) }) : formatPrice(lowest);
}

/** The finish code of a kit (Bausatz): only a kit lists its parts. */
const KIT_FINISH = "unpainted";

/** The chosen scale, finish and colour ("" for a kit or a model in one colour). */
type Selection = { scale: string; finish: string; color: string };

/** Photos of the chosen scale, finish and colour first, then untagged ones, then the others. */
export function galleryFor(gallery: readonly StoreGalleryItemOut[], selection: Selection): StageItem[] {
  const score = (tag: string | null, chosen: string) => (tag === null ? 1 : sameColor(tag, chosen) ? 0 : 2);
  // Like the cart's picture (catalog/contracts/variants.py): a kit has no colour, so a
  // photo tagged with one shows another variant.
  const total = (item: StoreGalleryItemOut) =>
    score(item.scale_code, selection.scale) + score(item.finish_code, selection.finish) + score(item.color, selection.color);
  return gallery
    .map((item, position) => ({ item, position }))
    .sort((a, b) => total(a.item) - total(b.item) || a.position - b.position)
    .map(({ item }) => ({ key: item.image.asset_id, image: item.image, alt: item.alt_text }));
}

/** The variant of a scale closest to what was chosen: same finish and colour, else the next best. */
function variantFor(scale: StoreScaleOut | undefined, finish: string, color: string) {
  const ofFinish = scale?.variants.filter((v) => v.finish_code === finish) ?? [];
  return ofFinish.find((v) => sameColor(v.color, color)) ?? ofFinish[0] ?? scale?.variants[0];
}

function selectionOf(scale: StoreScaleOut | undefined, finish: string, color: string): Selection {
  const variant = variantFor(scale, finish, color);
  return { scale: scale?.code ?? "", finish: variant?.finish_code ?? "", color: variant?.color ?? "" };
}

function initialSelection(product: StoreProductOut, scaleCode: string | undefined): Selection {
  const scale = product.scales.find((s) => s.code === scaleCode) ?? product.scales[0];
  return selectionOf(scale, scale?.variants[0]?.finish_code ?? "", "");
}

type ProductViewProps = {
  product: StoreProductOut;
  /** The scale to open with, e.g. the one of the list the visitor came from. */
  initialScale?: string;
};

/**
 * The upper part of a product page: the photo stage on the left, the choice of
 * scale, finish and colour with price, quantity and "In den Warenkorb" on the right.
 */
export function ProductView({ product, initialScale }: ProductViewProps) {
  const t = useT();
  const [selection, setSelection] = useState<Selection>(() => initialSelection(product, initialScale));
  const scale = product.scales.find((s) => s.code === selection.scale) ?? product.scales[0];
  const variant = variantFor(scale, selection.finish, selection.color);
  const finish = product.finishes.find((f) => f.code === variant?.finish_code);
  // Only what this scale is made in: a finish the workshop doesn't make here isn't shown.
  const finishes = product.finishes.filter((f) => scale?.variants.some((v) => v.finish_code === f.code));
  const colors = scale?.variants.filter((v) => v.finish_code === variant?.finish_code && v.color !== "") ?? [];
  // Decals are no kit and no finished model: their finish is never named.
  const decal = product.category_path[0]?.slug === DECALS_SLUG;
  // Decals and the partners' products show their photos as they come (no tags on them).
  const partner = isPartnerLabel(product.label);
  const finishName = finish && !decal ? finishLabel(finish.name, t(variant?.color ?? "")) : null;
  const items = useMemo(() => galleryFor(product.gallery, selection), [product.gallery, selection]);
  // Stock changes by the minute, so it is fetched live; the page itself stays cached.
  const availability = useGetProductAvailability(product.slug, { query: { refetchOnWindowFocus: true } });
  // German compounds ("Löschgruppenfahrzeug") do not fit the column in display size.
  const longWord = product.name.split(/\s+/).some((word) => word.length > 14);
  const buyBlock = useRef<HTMLDivElement>(null);
  const title = scale ? [product.name, scale.name, ...(finishName ? [finishName] : [])].join(" · ") : product.name;
  const variantAvailability = availability.data?.items.find((item) => item.variant_id === variant?.id);
  // A kit shows what comes in the box: the parts of its bill of materials, with their photos.
  const kitParts = !decal && variant?.finish_code === KIT_FINISH ? (scale?.kit_parts ?? []) : [];
  const pieceCount = kitParts.reduce((sum, part) => sum + part.quantity, 0);

  // Keep finish and colour where the new choice has them, otherwise take the next best.
  function chooseScale(code: string) {
    setSelection(selectionOf(product.scales.find((s) => s.code === code), selection.finish, selection.color));
  }

  // On the phone one column that never grows past the screen, however long a word is.
  return (
    <>
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-16">
      {/* A new selection starts the stage at its best matching photo. */}
      <ProductStage
        key={`${selection.scale}-${selection.finish}-${selection.color}`}
        items={items}
        aspect="4/5"
        finishes={finishes.map((f) => f.name)}
        plain={decal || partner}
      />

      <div className="lg:sticky lg:top-8">
        <div className="flex items-center justify-between gap-4">
          <p className="font-mono text-hint text-ink-tertiary">{formatProductNumber(product.number)}</p>
          {partner ? <PartnerLogo label={product.label} className="h-7" /> : null}
        </div>
        <h1
          className={cn(
            "mt-3 hyphens-auto break-words",
            longWord ? "text-heading sm:text-title" : "text-title sm:text-display",
          )}
        >
          {product.name}
        </h1>
        {scale ? (
          <SpecLine values={[scaleLabel(scale), ...(finishName ? [finishName] : [])]} className="mt-4" />
        ) : null}
        {product.summary ? <p className="mt-5 text-body-lg text-ink-secondary">{product.summary}</p> : null}

        {scale && variant ? (
          <div className="mt-10 space-y-8">
            <div>
              <p className="label-caps text-ink-tertiary" aria-hidden="true">
                {caps(t("Maßstab"))}
              </p>
              <RadioGroup
                aria-label={t("Maßstab")}
                value={selection.scale}
                onValueChange={chooseScale}
                className="mt-3 flex flex-wrap gap-3"
              >
                {product.scales.map((option) => (
                  <ScaleTile
                    key={option.code}
                    value={option.code}
                    name={option.name}
                    spec={scaleSpec(option, t).slice(1)}
                    note={scaleNote(option, selection, t)}
                  />
                ))}
              </RadioGroup>
            </div>

            {decal ? null : finishes.length > 1 ? (
              <OptionGroup
                label={t("Ausführung")}
                aside={finish?.name}
                value={variant.finish_code}
                onValueChange={(code) => setSelection(selectionOf(scale, code, selection.color))}
              >
                {finishes.map((option) => (
                  <OptionPill key={option.code} value={option.code}>
                    {option.name}
                  </OptionPill>
                ))}
              </OptionGroup>
            ) : finish ? (
              // Made in one finish only (e.g. only as a ready-made model): nothing to choose.
              <p className="flex items-baseline justify-between gap-4">
                <span className="label-caps text-ink-tertiary">{t("Ausführung")}</span>
                <span className="text-body">{t("nur als {finish}", { finish: finish.name })}</span>
              </p>
            ) : null}

            {colors.length > 0 ? (
              <OptionGroup
                label={t("Farbe")}
                aside={colors.length > 1 ? t("{count} Farben", { count: colors.length }) : undefined}
                value={variant.color}
                onValueChange={(color) => setSelection({ ...selection, finish: variant.finish_code, color })}
              >
                {colors.map((option) => (
                  <OptionPill key={option.id} value={option.color} className="group pl-2.5">
                    <ColorDot
                      color={option.color}
                      className="group-data-[state=checked]:ring-2 group-data-[state=checked]:ring-on-selected"
                    />
                    {t(option.color)}
                  </OptionPill>
                ))}
              </OptionGroup>
            ) : null}

            <div className="border-t border-line pt-8">
              <p className="flex items-baseline gap-3">
                <span className="text-heading tabular-nums">{formatPrice(variant.price_cents)}</span>
                {variant.compare_at_price_cents !== null ? (
                  <s className="text-ink-tertiary tabular-nums">
                    <span className="sr-only">{t("statt")} </span>
                    {formatPrice(variant.compare_at_price_cents)}
                  </s>
                ) : null}
              </p>
              <p className="mt-1 text-hint text-ink-tertiary">
                {rich(t("inkl. MwSt., zzgl. {shipping}"), {
                  shipping: (
                    <Link href="/versand" className="underline underline-offset-4 hover:text-ink">
                      {t("Versand")}
                    </Link>
                  ),
                })}
              </p>
              <div ref={buyBlock} className="mt-6">
                {/* A new selection starts with quantity 1 and without the last confirmation. */}
                <AddToCart key={variant.id} variantId={variant.id} title={title} availability={variantAvailability} />
              </div>
              <BuyBar
                target={buyBlock}
                variantId={variant.id}
                title={title}
                priceCents={variant.price_cents}
                availability={variantAvailability}
              />
            </div>

            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 border-t border-line pt-8 text-small">
              <dt className="text-ink-tertiary">{t("Artikelnummer")}</dt>
              <dd className="font-mono">{variant.sku}</dd>
              {dimensionsLine(scale).length > 0 ? (
                <>
                  <dt className="text-ink-tertiary">{t("Maße in {scale}", { scale: scale.name })}</dt>
                  <dd>{dimensionsLine(scale, t).join(" · ")}</dd>
                </>
              ) : null}
              {scale.weight_g !== null ? (
                <>
                  <dt className="text-ink-tertiary">{t("Gewicht")}</dt>
                  <dd>{formatGrams(scale.weight_g)}</dd>
                </>
              ) : null}
              {kitParts.length > 0 ? (
                <>
                  <dt className="text-ink-tertiary">{t("Lieferumfang")}</dt>
                  <dd>
                    <a href="#lieferumfang" className="underline-offset-4 hover:underline">
                      {pieceCount === 1 ? t("1 Teil, unlackiert") : t("{count} Teile, unlackiert", { count: pieceCount })}
                    </a>
                  </dd>
                </>
              ) : null}
            </dl>
          </div>
        ) : null}
      </div>
      </div>
      {kitParts.length > 0 && scale ? <KitContents parts={kitParts} scaleName={scale.name} /> : null}
      {/* Room for the buy bar on the phone, so it never covers the end of the page. */}
      <div aria-hidden="true" className="h-20 lg:hidden" />
    </>
  );
}

/**
 * "Lieferumfang": every part of the kit on its own, rendered from its STL in grey resin,
 * with how many of it come in the box. Parts without a photo yet are named only.
 */
function KitContents({ parts, scaleName }: { parts: readonly KitPartOut[]; scaleName: string }) {
  const t = useT();
  return (
    <section id="lieferumfang" aria-labelledby="lieferumfang-titel" className="mt-16 scroll-mt-24 border-t border-line pt-10">
      <div className="flex flex-wrap items-baseline justify-between gap-4">
        <h2 id="lieferumfang-titel" className="text-heading">
          {t("Lieferumfang")}
        </h2>
        <p className="text-small text-ink-tertiary">
          {t("Bausatz in {scale}, unlackiert, ohne Kleber und Farbe", { scale: scaleName })}
        </p>
      </div>
      <ul className="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {parts.map((part, index) => (
          <li key={`${part.name}-${index}`} className="group">
            <div className="relative aspect-square overflow-hidden rounded-md bg-stage shadow-[inset_0_-24px_32px_-28px_rgb(0_0_0_/_0.18)] transition-transform duration-300 group-hover:-translate-y-0.5">
              {part.image ? (
                <div className="absolute inset-4 drop-shadow-[0_10px_8px_rgb(0_0_0_/_0.16)]">
                  <ResponsivePicture
                    image={part.image}
                    alt={part.name}
                    sizes="(min-width: 1024px) 18vw, (min-width: 640px) 30vw, 45vw"
                  />
                </div>
              ) : (
                <p className="absolute inset-0 flex items-center justify-center px-3 text-center text-hint text-ink-tertiary">
                  {t("Foto folgt")}
                </p>
              )}
            </div>
            <p className="mt-2 text-small hyphens-auto break-words">
              {part.quantity > 1 ? <span className="tabular-nums">{part.quantity} × </span> : null}
              {part.name}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
