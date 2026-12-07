import type { Metadata } from "next";

import { CustomerLogin } from "@/components/account/customer-login";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { CUSTOMER_AREA, RETURN_TO_PARAM, safeReturnPath } from "@/lib/navigation";
import { firstParam } from "@/lib/search-params";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Anmelden"),
  };
}

export default async function LoginPage({ searchParams }: PageProps<"/konto/anmelden">) {
  const t = await getT();
  const returnTo = safeReturnPath(firstParam((await searchParams)[RETURN_TO_PARAM]), CUSTOMER_AREA);
  return (
    <FormPage
      caption={t("Kundenkonto")}
      title={t("Anmelden")}
      intro={<p>{t("Melde dich mit deiner E-Mail-Adresse und deinem Passwort an.")}</p>}
      footer={
        <>
          <p>
            <TextLink href="/konto/passwort-vergessen">{t("Passwort vergessen?")}</TextLink>
          </p>
          <p>
            {t("Noch kein Konto?")}{" "}<TextLink href="/konto/registrieren">{t("Jetzt registrieren")}</TextLink>
          </p>
        </>
      }
    >
      <CustomerLogin returnTo={returnTo} />
    </FormPage>
  );
}
