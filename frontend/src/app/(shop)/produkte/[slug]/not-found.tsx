import Link from "next/link";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { getT } from "@/lib/i18n/server";

export default async function ProductNotFound() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 lg:py-24">
      <PageHeading caption={t("Modelle · Ausgemustert")} title={t("Dieses Modell gibt es nicht (mehr)")}>
        <p>{t("Vielleicht ist der Link veraltet, oder das Modell ist nicht mehr im Programm.")}</p>
      </PageHeading>
      <Button asChild className="mt-8">
        <Link href="/katalog">{t("Zu den Modellen")}</Link>
      </Button>
    </div>
  );
}
