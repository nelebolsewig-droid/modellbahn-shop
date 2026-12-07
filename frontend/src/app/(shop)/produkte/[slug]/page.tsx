import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { connection } from "next/server";
import { cache } from "react";

import { ProductView } from "@/components/shop/product-view";
import { JsonLd } from "@/components/site/json-ld";
import type { StoreProductOut } from "@/lib/api/generated/model";
import { fetchStore } from "@/lib/api/server";
import { catalogPath, findScale, scaleLabel } from "@/lib/catalog/scales";
import { SHOP_NAME } from "@/lib/config";
import { firstParam } from "@/lib/search-params";
import { publicBaseUrl } from "@/lib/site/sitemap";
import { absoluteUrl, breadcrumbJsonLd, loadAvailability, productJsonLd } from "@/lib/site/structured-data";
import { getT } from "@/lib/i18n/server";

// Metadata and page ask for the same product; React's cache makes it one request.
const loadProduct = cache(async (slug: string): Promise<StoreProductOut | null> => {
  await connection();
  return fetchStore<StoreProductOut>(`/products/${encodeURIComponent(slug)}`);
});

export async function generateMetadata({ params }: PageProps<"/produkte/[slug]">): Promise<Metadata> {
  const t = await getT();
  const product = await loadProduct((await params).slug);
  if (product === null) {
    return { title: t("Produkt nicht gefunden") };
  }
  const og = product.gallery[0]?.image.renditions.find((r) => r.name === "og" && r.format === "webp");
  const base = publicBaseUrl();
  const scales = product.scales.map((scale) => scale.name).join(", ");
  return {
    title: scales ? `${product.name} – ${t("Modell {scales}", { scales })}` : product.name,
    description: product.summary || undefined,
    // One address per model, whichever scale the visitor came from (?massstab=).
    alternates: { canonical: absoluteUrl(base, `/produkte/${encodeURIComponent(product.slug)}`) },
    openGraph: og
      ? { type: "website", images: [{ url: absoluteUrl(base, og.url), width: og.width, height: og.height }] }
      : undefined,
  };
}

export default async function ProductPage({ params, searchParams }: PageProps<"/produkte/[slug]">) {
  const t = await getT();
  const product = await loadProduct((await params).slug);
  if (product === null) {
    notFound();
  }
  const base = publicBaseUrl();
  const availability = await loadAvailability(product.slug);
  const paragraphs = product.description.split(/\n{2,}/).filter(Boolean);
  // Coming from a scale's list, the page opens in that scale (and the crumbs lead back).
  const wanted = firstParam((await searchParams).massstab);
  const scale = (wanted ? findScale(product.scales, wanted) : undefined) ?? product.scales[0];

  return (
    <div className="mx-auto max-w-6xl px-5 py-10 sm:px-8 lg:py-14">
      <JsonLd data={productJsonLd(product, availability, base, SHOP_NAME)} />
      <JsonLd data={breadcrumbJsonLd(product, base)} />
      <nav aria-label={t("Brotkrumen")} className="mb-8">
        <ol className="flex flex-wrap items-center gap-2 text-hint text-ink-tertiary">
          <li>
            <Link href="/katalog" className="hover:text-ink">
              {t("Modelle")}
            </Link>
          </li>
          {scale ? (
            <li className="flex items-center gap-2">
              <span aria-hidden="true">/</span>
              <Link href={catalogPath({ scale: scale.code })} className="hover:text-ink">
                {scaleLabel(scale)}
              </Link>
            </li>
          ) : null}
          {scale
            ? product.category_path.map((category) => (
                <li key={category.slug} className="flex items-center gap-2">
                  <span aria-hidden="true">/</span>
                  <Link href={catalogPath({ scale: scale.code, category: category.slug })} className="hover:text-ink">
                    {category.name}
                  </Link>
                </li>
              ))
            : null}
        </ol>
      </nav>

      <ProductView product={product} initialScale={scale?.code} />

      {paragraphs.length > 0 || product.prototype || product.epochs.length > 0 ? (
        <section aria-labelledby="beschreibung" className="mt-20 grid gap-10 border-t border-line pt-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:gap-16">
          <div>
            <h2 id="beschreibung" className="text-heading">
              {t("Über das Modell")}
            </h2>
            <div className="mt-6 max-w-2xl space-y-4 text-ink-secondary">
              {paragraphs.map((paragraph) => (
                <p key={paragraph} className="whitespace-pre-line">
                  {paragraph}
                </p>
              ))}
            </div>
          </div>
          <dl className="space-y-6 text-small">
            {product.prototype ? (
              <div>
                <dt className="label-caps text-ink-tertiary">{t("Vorbild")}</dt>
                <dd className="mt-2">{product.prototype}</dd>
              </div>
            ) : null}
            {product.epochs.length > 0 ? (
              <div>
                <dt className="label-caps text-ink-tertiary">{t("Epoche")}</dt>
                <dd className="mt-2 space-y-1">
                  {product.epochs.map((epoch) => (
                    <p key={epoch.code}>
                      {epoch.name} <span className="text-ink-tertiary">({epoch.period})</span>
                    </p>
                  ))}
                </dd>
              </div>
            ) : null}
          </dl>
        </section>
      ) : null}
    </div>
  );
}
