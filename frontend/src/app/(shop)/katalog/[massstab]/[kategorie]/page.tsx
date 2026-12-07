import type { Metadata } from "next";

import { resolveLocation, ScaleCatalog } from "@/components/shop/scale-catalog";
import { loadNavigation } from "@/lib/catalog/store-data";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata({
  params,
}: PageProps<"/katalog/[massstab]/[kategorie]">): Promise<Metadata> {
  const t = await getT();
  const { massstab, kategorie } = await params;
  const navigation = await loadNavigation();
  const resolved = navigation && resolveLocation(navigation, massstab, kategorie);
  if (!resolved?.category) {
    return { title: t("Kategorie nicht gefunden") };
  }
  return { title: t("{category} in {scale}", { category: resolved.category.name, scale: resolved.scale.name }) };
}

export default async function ScaleCategoryPage({ params, searchParams }: PageProps<"/katalog/[massstab]/[kategorie]">) {
  const { massstab, kategorie } = await params;
  return <ScaleCatalog scaleSlug={massstab} categorySlug={kategorie} searchParams={await searchParams} />;
}
