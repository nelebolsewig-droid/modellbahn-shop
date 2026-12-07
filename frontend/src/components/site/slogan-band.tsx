import type { Route } from "next";
import Link from "next/link";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";

// What sets the workshop apart, from its own website (Über uns, Sonderanfertigung).
const TRAITS = [
  { title: m("Kleinserie statt Fließband"), text: m("Von Hand gemacht, in kleiner Auflage."), href: "/ueber-uns" },
  { title: m("Gefertigt, wenn du bestellst"), text: m("Wie lange es dauert, siehst du schon vor dem Kauf."), href: "/der-weg-zum-perfekten-modell" },
  { title: m("Dein eigenes Modell"), text: m("3D-Druck und Lasercutting ab einem Stück."), href: "/sonderanfertigung" },
] as const satisfies readonly { title: string; text: string; href: Route }[];

/** The workshop's slogan with a layered edge and, beside it, what sets the workshop apart; closes the start page. */
export async function SloganBand() {
  const t = await getT();
  return (
    <section aria-label={t("Unser Motto")} className="overflow-hidden border-t border-line bg-stage">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-12 sm:px-8 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-16 lg:py-16">
        <p className="home-rise font-display text-[2rem] leading-[1] font-extrabold tracking-[-0.04em] text-balance sm:text-[3rem]">
          {t("Modellbau ist mehr als ein Hobby.")}
          <span className="slogan-edge mt-1 block">{t("Baue, was du liebst.")}</span>
        </p>
        <ul className="home-rise grid gap-0">
          {TRAITS.map((item) => (
            <li key={t(item.title)} className="border-t border-line-strong last:border-b">
              <Link href={item.href} className="group flex items-baseline justify-between gap-4 py-3">
                <span>
                  <span className="block font-medium">{t(item.title)}</span>
                  <span className="block text-small text-ink-secondary">{t(item.text)}</span>
                </span>
                <span aria-hidden="true" className="text-accent transition-transform duration-150 group-hover:translate-x-1">
                  →
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
