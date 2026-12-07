import type { Route } from "next";
import Link from "next/link";

import { SHOP_NAME } from "@/lib/config";
import type { Translate } from "@/lib/i18n/locale";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";

const WORKSHOP = [
  { href: "/termine", label: m("Termine") },
  { href: "/ueber-uns", label: m("Über uns") },
  { href: "/so-entsteht-ein-modell", label: m("So entsteht ein Modell") },
  { href: "/der-weg-zum-perfekten-modell", label: m("Bauanleitung") },
  { href: "/projekte", label: m("Projekte") },
  { href: "/hilfestellung", label: m("Hilfestellung") },
  { href: "/sonderanfertigung", label: m("Sonderanfertigung") },
] as const satisfies readonly FooterLink[];

// "Vertrag widerrufen" is the withdrawal function (§ 356a BGB): on every page, and set off.
const LINKS = [
  { href: "/versand", label: m("Versand") },
  { href: "/agb", label: "AGB" },
  { href: "/widerruf", label: m("Widerrufsbelehrung") },
  { href: "/widerruf/erklaeren", label: m("Vertrag widerrufen"), strong: true },
  { href: "/impressum", label: m("Impressum") },
  { href: "/datenschutz", label: m("Datenschutz") },
] as const satisfies readonly FooterLink[];

type FooterLink = { href: Route; label: string; strong?: boolean };

export async function SiteFooter() {
  const t = await getT();
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto grid max-w-6xl gap-6 px-5 py-8 text-small text-ink-tertiary sm:px-8 lg:grid-cols-[minmax(14rem,1fr)_auto] lg:items-center">
        <div>
          <p>
            {SHOP_NAME} · {t("Fahrzeugmodelle in Handarbeit, seit 1992")}
          </p>
          <p className="mt-1 font-medium text-ink-secondary">
            {t("Modellbau ist mehr als ein Hobby. Baue, was du liebst.")}
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:gap-10">
          <FooterLinks label={t("Werkstatt")} links={WORKSHOP} t={t} />
          <FooterLinks label={t("Service und Rechtliches")} links={LINKS} t={t} />
        </div>
      </div>
    </footer>
  );
}

function FooterLinks({ label, links, t }: { label: string; links: readonly FooterLink[]; t: Translate }) {
  return (
    <nav aria-label={label}>
      <ul className="flex flex-wrap gap-x-6 gap-y-2">
        {links.map((link) => (
          <li key={link.href}>
            <Link
              href={link.href}
              className={
                link.strong
                  ? "rounded-xs font-medium text-ink underline underline-offset-4 hover:text-accent"
                  : "rounded-xs text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
              }
            >
              {t(link.label)}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
