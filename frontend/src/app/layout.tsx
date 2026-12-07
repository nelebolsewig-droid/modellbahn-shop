import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { SHOP_NAME } from "@/lib/config";
import { I18nProvider } from "@/lib/i18n/client";
import { messagesFor } from "@/lib/i18n/messages";
import { getLocale } from "@/lib/i18n/server";
import { cn } from "@/lib/utils";

import { displayFont, monoFont, sansFont, wordmarkSansFont, wordmarkSerifFont } from "./fonts";
import { Providers } from "./providers";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: SHOP_NAME, template: `%s · ${SHOP_NAME}` },
  description: "Fahrzeugmodelle in Handarbeit und Kleinserie: Lkw, Autokrane und Schienenfahrzeuge für Sammler und Modellbahner.",
  applicationName: SHOP_NAME,
};

// One light theme (docs/KONZEPT.md §11); the browser chrome takes the canvas colour.
export const viewport: Viewport = {
  colorScheme: "light",
  themeColor: "#faf6f0",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  // The shop speaks the visitor's language (ADR 0056); the Stellwerk stays German.
  const locale = await getLocale();
  return (
    <html lang={locale} className={cn(sansFont.variable, monoFont.variable, displayFont.variable, wordmarkSerifFont.variable, wordmarkSansFont.variable)}>
      <body className="min-h-dvh">
        <I18nProvider locale={locale} messages={messagesFor(locale)}>
          <Providers>{children}</Providers>
        </I18nProvider>
      </body>
    </html>
  );
}
