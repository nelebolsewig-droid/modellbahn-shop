import type { Metadata } from "next";
import Link from "next/link";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Konto gelöscht"),
  };
}

export default async function AccountDeletedPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Kundenkonto")} title={t("Dein Konto ist gelöscht")}>
        <p>
          {t("Wir haben deinen Namen, deine E-Mail-Adresse und dein Passwort entfernt und dich auf allen Geräten abgemeldet. Wenn du wiederkommen möchtest, kannst du jederzeit ein neues Konto anlegen.")}
        </p>
      </PageHeading>
      <Button asChild className="mt-8">
        <Link href="/">{t("Zur Startseite")}</Link>
      </Button>
    </div>
  );
}
