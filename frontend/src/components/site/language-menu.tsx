"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useTransition } from "react";

import { useLocale, useT } from "@/lib/i18n/client";
import { LOCALE_COOKIE, LOCALE_NAMES, LOCALES, type Locale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/** Keep the choice for a year; German is the default and needs no cookie. */
export function rememberLocale(locale: Locale): void {
  document.cookie =
    locale === "de"
      ? `${LOCALE_COOKIE}=; path=/; max-age=0; samesite=lax`
      : `${LOCALE_COOKIE}=${locale}; path=/; max-age=31536000; samesite=lax`;
}

/**
 * The shop's own translation (ADR 0056): a choice reloads the page in that language.
 * Nothing goes to a third party; the texts come from our own server.
 */
export function LanguageMenu() {
  const locale = useLocale();
  const t = useT();
  const router = useRouter();
  const [pending, startTransition] = useTransition();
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

  function choose(next: Locale) {
    if (menu.current) {
      menu.current.open = false;
    }
    if (next === locale) {
      return;
    }
    rememberLocale(next);
    startTransition(() => router.refresh());
  }

  return (
    <details ref={menu} className="group relative">
      <summary
        aria-label={t("Sprache wählen")}
        className={cn(
          "flex cursor-pointer list-none items-center gap-1 px-1 py-1 text-small font-medium text-ink-secondary hover:text-ink sm:px-2 [&::-webkit-details-marker]:hidden",
          pending && "opacity-60",
        )}
      >
        <svg aria-hidden="true" viewBox="0 0 20 20" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.5">
          <circle cx="10" cy="10" r="7.5" />
          <path d="M2.5 10h15M10 2.5c2.2 2.3 2.2 12.7 0 15M10 2.5c-2.2 2.3-2.2 12.7 0 15" />
        </svg>
        <span className="uppercase max-sm:hidden">{locale}</span>
      </summary>
      <div className="absolute right-0 z-30 mt-2 w-72 border border-line-strong bg-canvas p-2 shadow-[6px_6px_0_var(--accent-subtle)] max-sm:fixed max-sm:inset-x-4 max-sm:top-(--site-header-height) max-sm:w-auto">
        <ul className="grid grid-cols-2 gap-1">
          {LOCALES.map((code) => (
            <li key={code}>
              <button
                type="button"
                lang={code}
                aria-current={code === locale ? "true" : undefined}
                onClick={() => choose(code)}
                className={cn(
                  "flex w-full items-baseline gap-2 border px-2 py-1.5 text-left text-small hover:border-line-strong hover:bg-stage hover:text-ink",
                  code === locale ? "border-accent bg-accent-subtle text-ink" : "border-transparent text-ink-secondary",
                )}
              >
                <span className="font-mono text-hint font-medium text-accent uppercase">{code}</span>
                <span>{LOCALE_NAMES[code]}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </details>
  );
}
