import type { ReactNode } from "react";

import { CartAddedPanel } from "@/components/shop/cart-added-panel";

import { SiteFooter } from "./site-footer";
import { SiteHeader } from "./site-header";
import { VisitBeacon } from "./visit-beacon";
import { getT } from "@/lib/i18n/server";

const MAIN_ID = "inhalt";

/** Header, main content and footer of every shop page. */
export async function ShopFrame({ children }: { children: ReactNode }) {
  const t = await getT();
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href={`#${MAIN_ID}`}
        className="sr-only z-50 rounded-none bg-selected px-5 py-3 text-small font-medium text-on-selected focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        {t("Zum Inhalt springen")}
      </a>
      <SiteHeader />
      <main id={MAIN_ID} tabIndex={-1} className="flex-1 outline-none">
        {children}
      </main>
      <SiteFooter />
      <CartAddedPanel />
      <VisitBeacon />
    </div>
  );
}
