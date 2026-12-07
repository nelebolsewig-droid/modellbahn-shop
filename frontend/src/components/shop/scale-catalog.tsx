import type { Route } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import {
  CatalogSort,
  CategoryTree,
  EpochFilter,
  epochLine,
  FinishSwitch,
  LabelFilter,
  ScaleSwitch,
  categoryTrail,
  sortFor,
} from "@/components/shop/catalog-nav";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ProductCard } from "@/components/ui/product-card";
import { ScaleRule } from "@/components/ui/scale-rule";
import type { NavigationOut, StoreProductPageOut } from "@/lib/api/generated/model";
import { fetchStore } from "@/lib/api/server";
import { DECALS_SLUG, categoriesOf } from "@/lib/catalog/decals";
import { FINISH_FILTERS, finishFor, labelFor, labelName } from "@/lib/catalog/filters";
import { catalogPath, findScale, millimetresPerMetre, scaleLabel, scaleSlug, type CatalogLocation } from "@/lib/catalog/scales";
import { RememberScale } from "@/lib/catalog/last-scale";
import { loadNavigation } from "@/lib/catalog/store-data";
import { firstParam } from "@/lib/search-params";
import { finishName } from "@/components/ui/photo-mark";
import { caps } from "@/lib/utils";
import { getT } from "@/lib/i18n/server";

const PAGE_SIZE = "24";

type SearchParams = Record<string, string | string[] | undefined>;

/** Scale and category an address names, or null if either does not exist. */
export function resolveLocation(
  navigation: NavigationOut,
  scaleSlugParam: string,
  categorySlug: string | undefined,
  params: SearchParams = {},
) {
  const scale = findScale(navigation.scales, decodeURIComponent(scaleSlugParam));
  const category = categorySlug
    ? navigation.categories.find((candidate) => candidate.slug === decodeURIComponent(categorySlug))
    : undefined;
  if (scale === undefined || (categorySlug !== undefined && category === undefined)) {
    return null;
  }
  const location: CatalogLocation = {
    scale: scale.code,
    category: category?.slug,
    ausfuehrung: finishFor(firstParam(params.ausfuehrung)) ? firstParam(params.ausfuehrung) : undefined,
    label: labelFor(firstParam(params.label)),
    epoche: firstParam(params.epoche) || undefined,
    suche: firstParam(params.suche)?.trim() || undefined,
    sortierung: firstParam(params.sortierung) || undefined,
  };
  return { scale, category, location };
}

type ScaleCatalogProps = {
  scaleSlug: string;
  categorySlug?: string;
  searchParams: SearchParams;
};

/**
 * The models of one scale, narrowed by category, epoch and search: the shop's list
 * below /katalog/{maßstab}. Categories without models in this scale are not offered.
 */
export async function ScaleCatalog({ scaleSlug: scaleParam, categorySlug, searchParams }: ScaleCatalogProps) {
  const t = await getT();
  const navigation = await loadNavigation();
  const resolved = navigation === null ? null : resolveLocation(navigation, scaleParam, categorySlug, searchParams);
  if (navigation === null || resolved === null) {
    notFound();
  }
  const { scale, category, location } = resolved;
  const fullTrail = categoryTrail(navigation.categories, category?.slug);
  // Decals stand beside the models: each side lists and filters only its own branch.
  const decals = fullTrail[0]?.slug === DECALS_SLUG;
  const side = { ...navigation, categories: categoriesOf(navigation.categories, decals) };
  const page = await fetchStore<StoreProductPageOut>("/products", {
    scale: scale.code,
    category: category?.slug,
    exclude_category: decals ? undefined : DECALS_SLUG,
    epoch: location.epoche,
    finish: finishFor(location.ausfuehrung),
    label: location.label,
    q: location.suche,
    sort: sortFor(location.sortierung),
    cursor: firstParam(searchParams.weiter) || undefined,
    limit: PAGE_SIZE,
  });
  const items = page?.items ?? [];
  const trail = decals ? fullTrail.slice(1) : fullTrail;
  const thing = decals ? t("Decals") : t("Produkte");
  const scaleNames = new Map(navigation.scales.map((s) => [s.code, s.name]));
  const filtered = Boolean(
    location.suche || location.epoche || location.category || location.ausfuehrung || location.label,
  );

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-16">
      <RememberScale code={scale.code} name={scale.name} />
      <nav aria-label={t("Brotkrumen")}>
        <ol className="flex flex-wrap items-center gap-2 text-hint text-ink-tertiary">
          <li>
            <Link href="/katalog" className="hover:text-ink">
              {t("Produkte")}
            </Link>
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden="true">/</span>
            <Link
              href={catalogPath({ scale: scale.code, category: decals ? DECALS_SLUG : undefined })}
              className="hover:text-ink"
            >
              {scaleLabel(scale)}
            </Link>
          </li>
          {trail.map((step) => (
            <li key={step.id} className="flex items-center gap-2">
              <span aria-hidden="true">/</span>
              <Link href={catalogPath({ scale: scale.code, category: step.slug })} className="hover:text-ink">
                {step.name}
              </Link>
            </li>
          ))}
        </ol>
      </nav>

      <header className="mt-8 grid items-end gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,20rem)]">
        <div>
          <p className="label-caps text-ink-tertiary">{caps(t("Maßstab {scale}", { scale: scaleLabel(scale) }))}</p>
          <h1 className="mt-4 text-title hyphens-auto break-words sm:text-display">{category && trail.length > 0
              ? category.name
              : decals
                ? t("Alle Decals in {scale}", { scale: scale.name })
                : t("Alle Produkte in {scale}", { scale: scale.name })}</h1>
        </div>
        {/* Against the largest scale of the shop, so the tape shows how big this one is. */}
        <ScaleRule
          ratioDenominator={scale.ratio_denominator}
          longestMillimetres={Math.max(...navigation.scales.map((s) => millimetresPerMetre(s.ratio_denominator)))}
        />
      </header>
      <div className="mt-8 flex flex-wrap items-center gap-x-8 gap-y-3">
        <ScaleSwitch location={location} scales={navigation.scales} categories={side.categories} />
        <FinishSwitch location={location} decals={decals} />
      </div>

      <div className="mt-10 grid gap-10 lg:mt-12 lg:grid-cols-[16rem_minmax(0,1fr)] lg:gap-14">
        {/* Phones: the filters fold away, so the models come right after the heading. */}
        <details className="group rounded-lg border border-line bg-surface lg:hidden">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 px-5 py-4 [&::-webkit-details-marker]:hidden">
            <span>
              <span className="block label-caps text-ink-tertiary">{t("Filter")}</span>
              <span className="mt-1 block text-small font-medium">
                {[
                  category?.name ?? t("Alle Kategorien"),
                  t(FINISH_FILTERS.find((entry) => entry.param === location.ausfuehrung)?.label ?? ""),
                  location.label && labelName(location.label),
                  location.epoche && epochLine(navigation.epochs, location.epoche, t),
                  location.suche && `„${location.suche}“`,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </span>
            <span aria-hidden="true" className="text-ink-tertiary transition-transform duration-150 group-open:rotate-180">
              ▾
            </span>
          </summary>
          <div className="space-y-10 border-t border-line px-5 py-6">
            <Filters navigation={side} decals={decals} location={location} scaleName={scale.name} inputId="suche-mobil" />
          </div>
        </details>
        <aside className="hidden space-y-10 lg:block">
          <Filters navigation={side} decals={decals} location={location} scaleName={scale.name} inputId="suche" />
        </aside>

        <section aria-label={thing}>
          {items.length > 0 ? <CatalogSort location={location} className="mb-8 lg:justify-end" /> : null}
          {items.length === 0 ? (
            <EmptyState title={filtered ? t("Nichts gefunden") : t("Kommt bald")}>
              <p>
                {filtered
                  ? decals
                    ? t("Zu dieser Auswahl gibt es in {scale} noch keine Decals.", { scale: scale.name })
                    : t("Zu dieser Auswahl gibt es in {scale} noch kein Produkt.", { scale: scale.name })
                  : decals
                    ? t("Die ersten Decals in {scale} werden gerade fotografiert.", { scale: scale.name })
                    : t("Die ersten Produkte in {scale} werden gerade fotografiert.", { scale: scale.name })}
              </p>
              {filtered ? (
                <Link
                  href={catalogPath({ scale: scale.code, category: decals ? DECALS_SLUG : undefined })}
                  className="mt-4 inline-block text-accent underline-offset-4 hover:underline"
                >
                  {decals
                    ? t("Alle Decals in {scale}", { scale: scale.name })
                    : t("Alle Produkte in {scale}", { scale: scale.name })}
                </Link>
              ) : null}
            </EmptyState>
          ) : (
            <>
              <ul className="grid gap-x-8 gap-y-12 sm:grid-cols-2 xl:grid-cols-3">
                {items.map((item, index) => (
                  <li key={item.slug}>
                    <ProductCard
                      href={`/produkte/${item.slug}?massstab=${scaleSlug(scale.code)}` as Route}
                      name={item.name}
                      scales={item.scale_codes.map((code) => scaleNames.get(code) ?? code)}
                      priceFromCents={item.price_from_cents}
                      priceVaries={item.price_varies}
                      image={item.image}
                      finishes={item.finish_codes.map((code) => t(finishName(code)))}
                      t={t}
                      label={item.label}
                      priority={index < 3}
                    />
                  </li>
                ))}
              </ul>
              {page?.next_cursor ? (
                <div className="mt-14 flex justify-center">
                  <Button asChild variant="secondary">
                    <Link href={catalogPath({ ...location, weiter: page.next_cursor })}>
                      {decals ? t("Weitere Decals") : t("Weitere Produkte")}
                    </Link>
                  </Button>
                </div>
              ) : null}
            </>
          )}
        </section>
      </div>
    </div>
  );
}

type FiltersProps = {
  navigation: NavigationOut;
  location: CatalogLocation;
  scaleName: string;
  /** The decals side: search hints for decals. */
  decals: boolean;
  /** The page shows the filters twice (folded on phones), each with its own field id. */
  inputId: string;
};

/** Search within the scale, kit or finished model, label, the category tree and the epochs. */
async function Filters({ navigation, location, scaleName, decals, inputId }: FiltersProps) {
  const t = await getT();
  return (
    <>
      <form action={catalogPath({ scale: location.scale, category: location.category })} role="search" className="space-y-3">
        <label htmlFor={inputId} className="label-caps text-ink-tertiary">
          {t("Suche in {scale}", { scale: scaleName })}
        </label>
        {location.ausfuehrung ? <input type="hidden" name="ausfuehrung" value={location.ausfuehrung} /> : null}
        {location.label ? <input type="hidden" name="label" value={location.label} /> : null}
        {location.epoche ? <input type="hidden" name="epoche" value={location.epoche} /> : null}
        {location.sortierung ? <input type="hidden" name="sortierung" value={location.sortierung} /> : null}
        <Input id={inputId} name="suche" type="search" defaultValue={location.suche} placeholder={decals ? t("z. B. Beschriftung") : t("z. B. Feuerwehr")} />
        <Button type="submit" variant="secondary" size="sm">
          {t("Suchen")}
        </Button>
      </form>
      <LabelFilter location={location} />
      <CategoryTree location={location} categories={navigation.categories} />
      <EpochFilter location={location} epochs={navigation.epochs} />
    </>
  );
}

export async function EmptyState({ title, children }: { title: string; children: ReactNode }) {
  const t = await getT();
  return (
    <div className="rounded-lg bg-stage px-8 py-16 text-center">
      <p className="label-caps text-ink-tertiary">{t("Gleis leer")}</p>
      <p className="mt-4 text-heading">{title}</p>
      <div className="mx-auto mt-3 max-w-md text-ink-secondary">{children}</div>
    </div>
  );
}
