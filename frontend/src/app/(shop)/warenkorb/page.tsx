import type { Metadata } from "next";

import { CartView } from "@/components/shop/cart-view";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Warenkorb"),
    robots: { index: false, follow: true },
  };
}

export default async function CartPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Bestellung")} title={t("Warenkorb")} />
      <CartView />
    </div>
  );
}
