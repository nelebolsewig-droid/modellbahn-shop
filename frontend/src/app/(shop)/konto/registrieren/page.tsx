import type { Metadata } from "next";

import { RegistrationForm } from "@/components/account/registration-form";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { getT } from "@/lib/i18n/server";
import { rich } from "@/lib/i18n/rich";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Registrieren"),
  };
}

export default async function RegistrationPage() {
  const t = await getT();
  return (
    <FormPage
      caption={t("Kundenkonto")}
      title={t("Registrieren")}
      intro={
        <>
          <p>
            {t("Mit einem Kundenkonto behältst du später deine Bestellungen im Blick. Nach dem Absenden schicken wir dir eine E-Mail; mit dem Link darin bestätigst du deine Adresse.")}
          </p>
          <p>
            {rich(t("Was wir speichern, steht unter {privacy}."), {
              privacy: <TextLink href="/datenschutz">{t("Datenschutz")}</TextLink>,
            })}
          </p>
        </>
      }
      footer={
        <p>
          {t("Schon registriert?")}{" "}<TextLink href="/konto/anmelden">{t("Anmelden")}</TextLink>
        </p>
      }
    >
      <RegistrationForm />
    </FormPage>
  );
}
