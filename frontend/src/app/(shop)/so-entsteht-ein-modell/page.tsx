import type { Metadata } from "next";
import Link from "next/link";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { ExplosionView } from "@/components/workshop/explosion-view";
import { EDK6_MODEL } from "@/lib/workshop/edk6-model";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("So entsteht ein Modell"),
    description: t("Ein Fahrzeugmodell in seine Teile zerlegt: wie viele Teile, Druckstunden und Handarbeit darin stecken."),
  };
}

export default async function MakingOfPage() {
  const t = await getT();
  return (
    <>
      <div className="mx-auto max-w-6xl px-5 pt-12 pb-6 sm:px-8 lg:pt-20 lg:pb-10">
        <PageHeading caption={t("Werkstatt")} title={t("So entsteht ein Modell")}>
          <p>
            {t("Scroll weiter: Das Modell fährt in seine Teile auseinander, zeigt jedes mit seiner Nummer und setzt sich am Ende wieder zusammen. So siehst du, wie viel Konstruktion, Druckzeit und Handarbeit in einem einzigen Modell stecken.")}
          </p>
        </PageHeading>
      </div>

      <ExplosionView model={EDK6_MODEL} />

      <section aria-labelledby="eigenes-modell" className="mt-16 border-t border-line lg:mt-24">
        <div className="mx-auto grid max-w-6xl gap-8 px-5 py-16 sm:px-8 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:py-20">
          <div className="max-w-xl">
            <h2 id="eigenes-modell" className="text-heading">
              {t("Dein Vorbild fehlt noch?")}
            </h2>
            <p className="mt-4 text-body-lg text-ink-secondary">
              {t("Auf demselben Weg entstehen Sonderanfertigungen: vom Einzelstück bis zur Kleinserie.")}
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Button asChild>
              <Link href="/sonderanfertigung">{t("Zur Sonderanfertigung")}</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/katalog">{t("Zu den Modellen")}</Link>
            </Button>
          </div>
        </div>
      </section>
    </>
  );
}
