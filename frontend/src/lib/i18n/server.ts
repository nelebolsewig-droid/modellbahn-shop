import { cookies } from "next/headers";

import { LOCALE_COOKIE, toLocale, translator, type Locale, type Translate } from "./locale";
import { messagesFor } from "./messages";

/** The visitor's language (server components and route handlers). */
export async function getLocale(): Promise<Locale> {
  return toLocale((await cookies()).get(LOCALE_COOKIE)?.value);
}

/** ``t`` for a server component in the visitor's language. */
export async function getT(): Promise<Translate> {
  return translator(messagesFor(await getLocale()));
}
