import type { Metadata } from "next";

import { AccountNav } from "@/components/account/account-nav";
import { AddressBook } from "@/components/account/address-book";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Adressbuch"),
  };
}

export default async function AddressBookPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20">
      <PageHeading caption={t("Mein Konto")} title={t("Adressbuch")} />
      <AccountNav className="mt-10" />
      <AddressBook />
    </div>
  );
}
