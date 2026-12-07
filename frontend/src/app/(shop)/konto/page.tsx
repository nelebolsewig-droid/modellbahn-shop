import type { Metadata } from "next";

import { AccountNav } from "@/components/account/account-nav";
import { AccountOverview } from "@/components/account/account-overview";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Mein Konto"),
  };
}

export default async function AccountPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20">
      <PageHeading caption={t("Kundenkonto")} title={t("Mein Konto")} />
      <AccountNav className="mt-10" />
      <AccountOverview />
    </div>
  );
}
