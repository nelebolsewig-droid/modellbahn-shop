import type { Metadata } from "next";

import { WithdrawalForm } from "@/components/shop/withdrawal-form";
import { FormPage } from "@/components/site/form-page";
import { TextLink } from "@/components/ui/text-link";
import { getT } from "@/lib/i18n/server";
import { rich } from "@/lib/i18n/rich";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Vertrag widerrufen"),
    robots: { index: false, follow: true },
  };
}

/** The withdrawal function (§ 356a BGB); `?bestellung=` fills in the order number. */
export default async function WithdrawalFunctionPage({ searchParams }: PageProps<"/widerruf/erklaeren">) {
  const t = await getT();
  const { bestellung } = await searchParams;
  const orderNumber = typeof bestellung === "string" ? bestellung.slice(0, 40) : "";
  return (
    <FormPage
      caption={t("Widerrufsrecht")}
      title={t("Vertrag widerrufen")}
      intro={
        <>
          <p>
            {t("Du kannst deine Bestellung innerhalb von 14 Tagen nach Erhalt der Ware ohne Angabe von Gründen widerrufen. Hier geht das in einem Schritt; eine Bestätigung bekommst du sofort per E-Mail.")}
          </p>
          <p className="mt-4">
            {rich(t("Alles Weitere steht in der {withdrawal}."), {
              withdrawal: <TextLink href="/widerruf">{t("Widerrufsbelehrung")}</TextLink>,
            })}
          </p>
        </>
      }
    >
      <WithdrawalForm orderNumber={orderNumber} />
    </FormPage>
  );
}
