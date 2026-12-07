/**
 * The shop's languages (ADR 0056). German is the original: every text in the code is
 * German and is its own key; the other languages map it to their translation. A text
 * without one stays German, so nothing is ever missing on the page.
 */
export const LOCALES = ["de", "en", "fr", "nl", "cs", "uk", "ru"] as const;
export type Locale = (typeof LOCALES)[number];
export type ForeignLocale = Exclude<Locale, "de">;

/** The visitor's choice, kept for a year; without it the shop is German. */
export const LOCALE_COOKIE = "mb_lang";

/** Each language named in itself, as the menu shows it. */
export const LOCALE_NAMES: Readonly<Record<Locale, string>> = {
  de: "Deutsch",
  en: "English",
  fr: "Français",
  nl: "Nederlands",
  cs: "Čeština",
  uk: "Українська",
  ru: "Русский",
};

export function toLocale(value: string | null | undefined): Locale {
  return (LOCALES as readonly string[]).includes(value ?? "") ? (value as Locale) : "de";
}

export type Messages = Readonly<Record<string, string>>;
export type Vars = Readonly<Record<string, string | number>>;

/** Translate a German text; ``{name}`` placeholders take ``vars``. */
export type Translate = (german: string, vars?: Vars) => string;

export function translator(messages: Messages): Translate {
  return (german, vars) => {
    const text = messages[german] ?? german;
    return vars ? text.replace(/\{(\w+)\}/g, (match, name: string) => String(vars[name] ?? match)) : text;
  };
}

/** Intl locale for numbers and dates (Ukrainian is "uk-UA", the rest their own region). */
export const INTL_LOCALES: Readonly<Record<Locale, string>> = {
  de: "de-DE",
  en: "en-GB",
  fr: "fr-FR",
  nl: "nl-NL",
  cs: "cs-CZ",
  uk: "uk-UA",
  ru: "ru-RU",
};

/**
 * Marks a German text in a constant outside a component for translation; the component
 * that shows it passes it through ``t``. Returns the text unchanged.
 */
export function m<T extends string>(german: T): T {
  return german;
}
