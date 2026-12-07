import type { Metadata } from "next";

import { CheckoutView } from "@/components/shop/checkout-view";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Kasse"),
    robots: { index: false, follow: false },
  };
}

export default async function CheckoutPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Bestellung")} title={t("Kasse")} />
      <CheckoutView />
    </div>
  );
}
