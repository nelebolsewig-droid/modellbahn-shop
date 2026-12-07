"use client";

import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";

import { formatLongDate } from "@/lib/format";

import { INTL_LOCALES, translator, type Locale, type Messages, type Translate } from "./locale";

const I18nContext = createContext<{ locale: Locale; t: Translate }>({
  locale: "de",
  t: translator({}),
});

/** Hands the visitor's language and its texts (only that one language) to client components. */
export function I18nProvider({
  locale,
  messages,
  children,
}: {
  locale: Locale;
  messages: Messages;
  children: ReactNode;
}) {
  const value = useMemo(() => ({ locale, t: translator(messages) }), [locale, messages]);
  return <I18nContext value={value}>{children}</I18nContext>;
}

export function useT(): Translate {
  return useContext(I18nContext).t;
}

export function useLocale(): Locale {
  return useContext(I18nContext).locale;
}

/** ``formatLongDate`` in the visitor's language: "22. Oktober 2026", "22 October 2026". */
export function useLongDate(): (date: Date) => string {
  const locale = useLocale();
  return useCallback((date: Date) => formatLongDate(date, INTL_LOCALES[locale]), [locale]);
}

/**
 * A country's name in the visitor's language, from its ISO code ("CZ" → "Czechia");
 * in German the shop's own name stays.
 */
export function useCountryName(): (code: string, german: string) => string {
  const locale = useLocale();
  if (locale === "de") {
    return (_code, german) => german;
  }
  const names = regionNames(INTL_LOCALES[locale]);
  return (code, german) => names.of(code) ?? german;
}

const regionNamesCache = new Map<string, Intl.DisplayNames>();

function regionNames(intlLocale: string): Intl.DisplayNames {
  let names = regionNamesCache.get(intlLocale);
  if (!names) {
    names = new Intl.DisplayNames([intlLocale], { type: "region" });
    regionNamesCache.set(intlLocale, names);
  }
  return names;
}
