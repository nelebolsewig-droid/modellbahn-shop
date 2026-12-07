import type { Locale, Messages } from "../locale";
import cs from "./cs.json";
import en from "./en.json";
import fr from "./fr.json";
import nl from "./nl.json";
import ru from "./ru.json";
import uk from "./uk.json";

/** German text -> translation, per language (ADR 0056). German needs none. */
export const MESSAGES: Readonly<Record<Exclude<Locale, "de">, Messages>> = { en, fr, nl, cs, uk, ru };

export function messagesFor(locale: Locale): Messages {
  return locale === "de" ? {} : MESSAGES[locale];
}
