import type { Metadata } from "next";

import { ResendVerification } from "@/components/account/resend-verification";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Bestätigungslink anfordern"),
  };
}

export default async function ResendVerificationPage() {
  const t = await getT();
  return (
    <FormPage
      caption={t("Kundenkonto")}
      title={t("Neuer Bestätigungslink")}
      intro={
        <p>
          {t("Der Link aus der E-Mail ist abgelaufen oder nicht angekommen? Gib deine E-Mail-Adresse ein, dann schicken wir dir einen neuen.")}
        </p>
      }
      footer={
        <p>
          {t("Schon bestätigt?")}{" "}<TextLink href="/konto/anmelden">{t("Anmelden")}</TextLink>
        </p>
      }
    >
      <ResendVerification />
    </FormPage>
  );
}
