"use client";

import { useEffect } from "react";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { useT } from "@/lib/i18n/client";

export default function ShopError({ error, retry }: { error: unknown; retry: () => void }) {
  const t = useT();
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
      <PageHeading caption={t("Störung")} title={t("Etwas ist schiefgegangen")}>
        <p>{t("Diese Seite konnte nicht angezeigt werden. Bitte versuche es gleich noch einmal.")}</p>
      </PageHeading>
      <Button type="button" onClick={retry} className="mt-8">
        {t("Erneut versuchen")}
      </Button>
    </div>
  );
}
