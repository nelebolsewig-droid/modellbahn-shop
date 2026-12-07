import type { Metadata } from "next";

import { FairNewsLink } from "@/components/site/fair-news-link";
import { FormPage } from "@/components/site/form-page";
import { firstParam } from "@/lib/search-params";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Messe-Post abbestellen"),
    referrer: "no-referrer",
    robots: { index: false },
  };
}

export default async function UnsubscribeFairNewsPage({ searchParams }: PageProps<"/termine/abmelden">) {
  const t = await getT();
  const token = firstParam((await searchParams).token) || null;
  return (
    <FormPage caption={t("Messe-Post")} title={t("Abmelden")}>
      <FairNewsLink action="unsubscribe" token={token} />
    </FormPage>
  );
}
