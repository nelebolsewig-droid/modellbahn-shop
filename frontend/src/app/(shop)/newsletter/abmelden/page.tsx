import type { Metadata } from "next";

import { NewsletterLink } from "@/components/account/newsletter-link";
import { FormPage } from "@/components/site/form-page";
import { firstParam } from "@/lib/search-params";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Newsletter abbestellen"),
    referrer: "no-referrer",
    robots: { index: false },
  };
}

export default async function UnsubscribeNewsletterPage({ searchParams }: PageProps<"/newsletter/abmelden">) {
  const t = await getT();
  const token = firstParam((await searchParams).token) || null;
  return (
    <FormPage caption={t("Newsletter")} title={t("Abbestellen")}>
      <NewsletterLink action="unsubscribe" token={token} />
    </FormPage>
  );
}
