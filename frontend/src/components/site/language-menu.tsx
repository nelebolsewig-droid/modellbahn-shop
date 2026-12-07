"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

/** The languages Google Translate offers for the shop, in the order the menu shows them. */
export const LANGUAGES = [
  { code: "en", short: "EN", name: "English" },
  { code: "fr", short: "FR", name: "Français" },
  { code: "nl", short: "NL", name: "Nederlands" },
  { code: "cs", short: "CS", name: "Čeština" },
  { code: "uk", short: "UK", name: "Українська" },
  { code: "ru", short: "RU", name: "Русский" },
] as const;

const PUBLIC_HOST = "www.adp-modelle.de";

/**
 * The address of ``path`` on ``host`` as Google's translation proxy serves it
 * (www.adp-modelle.de → www-adp--modelle-de.translate.goog).
 */
export function translateUrl(host: string, path: string, language: string): string {
  const proxied = host.replaceAll("-", "--").replaceAll(".", "-");
  const url = new URL(`https://${proxied}.translate.goog${path}`);
  url.searchParams.set("_x_tr_sl", "de");
  url.searchParams.set("_x_tr_tl", language);
  url.searchParams.set("_x_tr_hl", language);
  return url.toString();
}

/**
 * Language buttons: a click opens the page translated by Google Translate. Nothing is loaded
 * from Google before the click (no widget, no script), so the shop stays free of third parties.
 */
export function LanguageMenu() {
  const pathname = usePathname() || "/";
  const menu = useRef<HTMLDetailsElement>(null);
  // A click beside the open menu closes it, as with any other menu.
  useEffect(() => {
    const close = (event: PointerEvent) => {
      if (menu.current?.open && !menu.current.contains(event.target as Node)) {
        menu.current.open = false;
      }
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, []);
  return (
    <details ref={menu} className="group relative">
      <summary
        aria-label="Sprache wählen"
        className="flex cursor-pointer list-none items-center gap-1 px-1 py-1 text-small font-medium text-ink-secondary hover:text-ink sm:px-2 [&::-webkit-details-marker]:hidden"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          className="size-4"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
        >
          <circle cx="10" cy="10" r="7.5" />
          <path d="M2.5 10h15M10 2.5c2.2 2.3 2.2 12.7 0 15M10 2.5c-2.2 2.3-2.2 12.7 0 15" />
        </svg>
        <span className="max-sm:hidden">DE</span>
      </summary>
      <div className="absolute right-0 z-30 mt-2 w-72 border max-sm:fixed max-sm:inset-x-4 max-sm:top-(--site-header-height) max-sm:w-auto border-line-strong bg-canvas p-2 shadow-[6px_6px_0_var(--accent-subtle)]">
        <p className="px-2 pt-1 pb-2 text-hint text-ink-tertiary">Automatisch übersetzen mit Google</p>
        <ul className="grid grid-cols-2 gap-1">
          {LANGUAGES.map((language) => (
            <li key={language.code}>
              <a
                href={translateUrl(PUBLIC_HOST, pathname, language.code)}
                hrefLang={language.code}
                lang={language.code}
                rel="nofollow noopener"
                onClick={(event) => {
                  // The live host and query (e.g. catalogue filters) are only known in the browser.
                  const { hostname, search } = window.location;
                  if (hostname.includes(".")) {
                    event.currentTarget.href = translateUrl(hostname, pathname + search, language.code);
                  }
                }}
                className="flex items-baseline gap-2 border border-transparent px-2 py-1.5 text-small text-ink-secondary hover:border-line-strong hover:bg-stage hover:text-ink"
              >
                <span className="font-mono text-hint font-medium text-accent">{language.short}</span>
                <span>{language.name}</span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </details>
  );
}
