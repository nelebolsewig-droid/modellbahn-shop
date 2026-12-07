import type { Metadata } from "next";

import { AccountNav } from "@/components/account/account-nav";
import { OrderHistory } from "@/components/account/order-history";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Meine Bestellungen"),
  };
}

export default async function MyOrdersPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20">
      <PageHeading caption={t("Mein Konto")} title={t("Bestellungen")} />
      <AccountNav className="mt-10" />
      <OrderHistory />
    </div>
  );
}
