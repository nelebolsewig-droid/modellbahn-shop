import type { Route } from "next";
import Link from "next/link";

import type { NavigationOut } from "@/lib/api/generated/model";
import { DECALS_SLUG } from "@/lib/catalog/decals";
import { branchCount, busiestScale, catalogPath } from "@/lib/catalog/scales";

import { TiltField } from "./tilt-field";

import "./range-tiles.css";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";

type Tile = { title: string; text: string; href: Route; count?: number; tone?: "action" | "deep" };

function products(count: number): string {
  return count === 1 ? "1 Produkt" : `${count} Produkte`;
}

/**
 * Everything the workshop offers, as the tiles of the start page: the kinds of product
 * first, then the shop's own top categories with what is in them, then the ways to an
 * own model. Without the navigation (API unreachable) only the fixed tiles are shown.
 */
function tilesOf(navigation: NavigationOut | null): Tile[] {
  const scales = navigation?.scales ?? [];
  const busiest = [...scales].sort((a, b) => b.product_count - a.product_count)[0];
  const kinds: Tile[] =
    busiest && busiest.product_count > 0
      ? [
          {
            title: m("Fertigmodelle"),
            text: m("Lackiert, beschriftet, montiert."),
            href: catalogPath({ scale: busiest.code, ausfuehrung: "fertigmodell" }),
            tone: "action",
          },
          {
            title: m("Bausätze"),
            text: m("Unlackiert, zum Selberbauen."),
            href: catalogPath({ scale: busiest.code, ausfuehrung: "bausatz" }),
          },
        ]
      : [];
  const categories: Tile[] = (navigation?.categories ?? [])
    .filter((category) => category.parent_id === null && category.slug !== DECALS_SLUG)
    .sort((a, b) => a.position - b.position)
    .flatMap((category) => {
      const scale = busiestScale(scales, navigation?.categories ?? [], category.id);
      if (!scale) {
        return [];
      }
      const count = scales.reduce((sum, each) => sum + branchCount(navigation?.categories ?? [], category.id, each.code), 0);
      return [{ title: category.name, text: products(count), href: catalogPath({ scale: scale.code, category: category.slug }) }];
    });
  return [
    ...kinds,
    { title: m("Decals"), text: m("Schriftzüge und Zeichen zum Aufschieben."), href: "/decals" },
    ...categories,
    { title: m("Sonderanfertigung"), text: m("Dein Vorbild, ab einem Stück."), href: "/sonderanfertigung", tone: "deep" },
    { title: m("In Planung"), text: m("Schau, was gerade auf der Werkbank liegt."), href: "/projekte" },
    { title: m("So entsteht ein Modell"), text: m("Vom Druck bis zum Lack."), href: "/so-entsteht-ein-modell" },
  ];
}

/** A small block in three shaded faces: the tile's printed part. */
function Block() {
  return (
    <svg className="block" aria-hidden="true" viewBox="0 0 40 40" width="40" height="40">
      <path className="top" d="M20 4 36 12 20 20 4 12Z" />
      <path className="left" d="M4 12 20 20v16L4 28Z" />
      <path className="right" d="M36 12 20 20v16l16-8Z" />
    </svg>
  );
}

export async function RangeTiles({ navigation }: { navigation: NavigationOut | null }) {
  const t = await getT();
  const tiles = tilesOf(navigation);
  return (
    <section aria-labelledby="programm" className="border-t border-line">
      <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-16">
        <div className="flex flex-wrap items-baseline justify-between gap-4">
          <h2 id="programm" className="text-heading">
            {t("Was wir bauen")}
          </h2>
          <Link href="/katalog" className="text-small font-medium text-accent hover:underline">
            {t("Alle Produkte")}
          </Link>
        </div>
        <TiltField className="range-tiles mt-8">
          {tiles.map((tile, index) => (
            <li key={t(tile.title)} className="tile" style={{ "--i": index } as React.CSSProperties}>
              <span className="slab" aria-hidden="true" />
              <Link href={tile.href} className={`face ${tile.tone ?? ""}`}>
                <span className="no" aria-hidden="true">
                  {String(index + 1).padStart(2, "0")}
                </span>
                <Block />
                <span className="name">{t(tile.title)}</span>
                <span className="text">{t(tile.text)}</span>
              </Link>
            </li>
          ))}
        </TiltField>
        {navigation ? (
          <p className="mt-8 flex flex-wrap items-center gap-2 text-small">
            <span className="mr-2 text-ink-tertiary">{t("Direkt zum Maßstab:")}</span>
            {/* Every scale the workshop builds in, also one whose products are still to come. */}
            {navigation.scales.map((scale) => (
              <Link key={scale.code} href={catalogPath({ scale: scale.code })} className="scale-chip">
                {scale.name} <span>{scale.ratio}</span>
              </Link>
            ))}
          </p>
        ) : null}
      </div>
    </section>
  );
}
