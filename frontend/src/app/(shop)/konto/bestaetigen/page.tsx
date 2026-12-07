import type { Metadata } from "next";

import { VerifyEmail } from "@/components/account/verify-email";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { firstParam } from "@/lib/search-params";
import { getT } from "@/lib/i18n/server";
import { rich } from "@/lib/i18n/rich";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("E-Mail-Adresse bestätigen"),
    // The one-time token is in the address; it must not travel on in a Referer header.
    referrer: "no-referrer",
  };
}

export default async function VerifyEmailPage({ searchParams }: PageProps<"/konto/bestaetigen">) {
  const t = await getT();
  const token = firstParam((await searchParams).token) || null;
  return (
    <FormPage
      caption={t("Kundenkonto")}
      title={t("E-Mail bestätigen")}
      intro={
        <p>
          {t("Gib zur Sicherheit das Passwort ein, das du bei der Registrierung gewählt hast. Der Link allein genügt so niemandem, um ein Konto zu übernehmen. Danach bist du gleich angemeldet.")}
        </p>
      }
      footer={
        <p>
          {t("Passwort vergessen?")}{" "}
          {rich(t("{reset} – der Link dafür bestätigt deine Adresse ebenfalls."), {
            reset: <TextLink href="/konto/passwort-vergessen">{t("Neues Passwort festlegen")}</TextLink>,
          })}
        </p>
      }
    >
      <VerifyEmail token={token} />
    </FormPage>
  );
}
