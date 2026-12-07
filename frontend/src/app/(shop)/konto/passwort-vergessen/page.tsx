import type { Metadata } from "next";

import { PasswordForgotten } from "@/components/account/password-forgotten";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Passwort vergessen"),
  };
}

export default async function PasswordForgottenPage() {
  const t = await getT();
  return (
    <FormPage
      caption={t("Kundenkonto")}
      title={t("Passwort vergessen")}
      intro={
        <p>
          {t("Gib die E-Mail-Adresse deines Kontos ein. Wir schicken dir einen Link, mit dem du ein neues Passwort festlegst.")}
        </p>
      }
      footer={
        <p>
          {t("Doch wieder eingefallen?")}{" "}<TextLink href="/konto/anmelden">{t("Anmelden")}</TextLink>
        </p>
      }
    >
      <PasswordForgotten />
    </FormPage>
  );
}
