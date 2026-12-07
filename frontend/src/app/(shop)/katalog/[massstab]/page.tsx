import type { Metadata } from "next";

import { resolveLocation, ScaleCatalog } from "@/components/shop/scale-catalog";
import { scaleLabel } from "@/lib/catalog/scales";
import { loadNavigation } from "@/lib/catalog/store-data";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata({ params }: PageProps<"/katalog/[massstab]">): Promise<Metadata> {
  const t = await getT();
  const navigation = await loadNavigation();
  const resolved = navigation && resolveLocation(navigation, (await params).massstab, undefined);
  if (!resolved) {
    return { title: t("Maßstab nicht gefunden") };
  }
  return {
    title: t("Modelle in {scale}", { scale: scaleLabel(resolved.scale) }),
    description: t("Handgefertigte Modelle im Maßstab {ratio}: Fahrzeuge für Schiene und Straße.", { ratio: resolved.scale.ratio }),
  };
}

export default async function ScalePage({ params, searchParams }: PageProps<"/katalog/[massstab]">) {
  return <ScaleCatalog scaleSlug={(await params).massstab} searchParams={await searchParams} />;
}
