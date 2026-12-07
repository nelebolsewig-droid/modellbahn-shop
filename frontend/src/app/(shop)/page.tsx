import type { Metadata, Route } from "next";
import Link from "next/link";
import { connection } from "next/server";

import { HomeActions } from "@/components/site/home-actions";
import { JsonLd } from "@/components/site/json-ld";
import { NextFair } from "@/components/site/next-fair";
import { RangeTiles } from "@/components/site/range-tiles";
import { SloganBand } from "@/components/site/slogan-band";
import { ScrollFilm } from "@/components/site/scroll-film/scroll-film";
import { ProductCard } from "@/components/ui/product-card";
import type {
  FairCalendarOut,
  FairOut,
  NavigationOut,
  StoreProductCardOut,
  StoreProductPageOut,
} from "@/lib/api/generated/model";
import { fetchStore } from "@/lib/api/server";
import { loadNavigation } from "@/lib/catalog/store-data";
import { finishName } from "@/components/ui/photo-mark";
import { SHOP_NAME } from "@/lib/config";
import { loadImprint } from "@/lib/site/imprint";
import { publicBaseUrl } from "@/lib/site/sitemap";
import { storeJsonLd } from "@/lib/site/structured-data";
import { getT } from "@/lib/i18n/server";

// The words people search for (ADR 0051): what the models are and what they are for.
export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: { absolute: `${SHOP_NAME} – ${t("Fahrzeugmodelle für die Modellbahn aus dem 3D-Druck")}` },
    description: t("Handgefertigte Resin-Modelle in Kleinserie: Lkw, Autokrane, Pkw und Schienenfahrzeuge nach DDR-Vorbild für Modellbahn und Sammler."),
  };
}

const NEWEST_COUNT = "4";

/** The newest products in the shop; none (and no section) while the API is unreachable. */
async function newestProducts(): Promise<StoreProductCardOut[]> {
  try {
    const page = await fetchStore<StoreProductPageOut>("/products", { limit: NEWEST_COUNT });
    return page?.items ?? [];
  } catch {
    return [];
  }
}

/** The next fair still to come; null if none is planned or the API is unreachable. */
async function nextFair(): Promise<FairOut | null> {
  try {
    const calendar = await fetchStore<FairCalendarOut>("/fairs");
    return calendar?.upcoming[0] ?? null;
  } catch {
    return null;
  }
}

/** Scales and categories for the tiles; none while the API is unreachable. */
async function navigationOrNull(): Promise<NavigationOut | null> {
  try {
    return await loadNavigation();
  } catch {
    return null;
  }
}

export default async function HomePage() {
  const t = await getT();
  // Rendered per request, so a newly published model shows up at once.
  await connection();
  const [newest, navigation, fair, imprint] = await Promise.all([
    newestProducts(),
    navigationOrNull(),
    nextFair(),
    loadImprint(),
  ]);
  const scaleNames = new Map((navigation?.scales ?? []).map((scale) => [scale.code, scale.name]));
  return (
    <>
      <JsonLd data={storeJsonLd(imprint, publicBaseUrl(), SHOP_NAME)} />
      <ScrollFilm actions={<HomeActions />} />

      <RangeTiles navigation={navigation} />

      {fair ? <NextFair fair={fair} /> : null}

      {newest.length > 0 ? (
        <section aria-labelledby="neu" className="border-t border-line">
          <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-16">
            <div className="flex flex-wrap items-baseline justify-between gap-4">
              <h2 id="neu" className="text-heading">
                {t("Neu aus der Werkstatt")}
              </h2>
              <Link href="/katalog" className="text-small font-medium text-accent hover:underline">
                {t("Alle Produkte")}
              </Link>
            </div>
            <ul className="mt-8 grid grid-cols-2 gap-x-5 gap-y-8 lg:grid-cols-4 lg:gap-x-6">
              {newest.map((item) => (
                <li key={item.slug} className="home-rise">
                  <ProductCard
                    href={`/produkte/${item.slug}` as Route}
                    name={item.name}
                    scales={item.scale_codes.map((code) => scaleNames.get(code) ?? code)}
                    priceFromCents={item.price_from_cents}
                    priceVaries={item.price_varies}
                    image={item.image}
                    finishes={item.finish_codes.map(finishName)}
                    label={item.label}
                  />
                </li>
              ))}
            </ul>
          </div>
        </section>
      ) : null}

      <SloganBand />
    </>
  );
}
