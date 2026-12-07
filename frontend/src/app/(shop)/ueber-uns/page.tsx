import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { TextLink } from "@/components/ui/text-link";
import { SHOP_NAME } from "@/lib/config";
import { loadImprint, phoneHref } from "@/lib/site/imprint";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";
import { rich } from "@/lib/i18n/rich";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Über uns"),
    description: t("Fahrzeugmodelle in Handarbeit und Kleinserie, seit 1992."),
  };
}

const MILESTONES = [
  { year: "1992", text: m("Die ersten Modelle entstehen, vom Flugzeug bis zur Lok.") },
  { year: "1998", text: m("Wir bauen aus Polystyrol, Polyurethan und Weißmetall.") },
  { year: m("Heute"), text: m("Heute drucken wir in Resin und schneiden mit dem Laser, gern auch nach deinen Wünschen.") },
] as const;

const FACTS = [
  { term: m("Fertigung"), details: m("Handarbeit, limitierte Auflagen") },
  { term: m("Werkstoffe"), details: m("Resin · Polystyrol · Polyurethan · Weißmetall") },
  { term: m("Schiene"), details: m("Maßstab 0 · H0 · TT · N") },
  { term: m("Straße"), details: m("1:87 · 1:43, Vorbilder der 1930er bis 1980er") },
  { term: m("Herkunft"), details: m("Hergestellt in Deutschland") },
] as const;

export default async function AboutPage() {
  const t = await getT();
  await connection();
  const imprint = await loadImprint();

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Werkstatt")} title={t("Über uns")}>
        <p>
          {t("Seit 1992 baut {sHOP_NAME} Fahrzeugmodelle für alle, die gern genau hinschauen. Immer in kleiner Auflage und mit mehr Liebe zum Detail, als in jedes Massenprodukt passt.", { sHOP_NAME: SHOP_NAME })}
        </p>
      </PageHeading>

      {/* The workshop's history as a line with three stations. */}
      <ol aria-label={t("Stationen")} className="mt-14 grid gap-8 sm:grid-cols-3 sm:gap-0 lg:mt-20">
        {MILESTONES.map((milestone, index) => (
          <li key={milestone.year} className="group relative pl-10 sm:pt-10 sm:pr-8 sm:pl-0">
            <span
              aria-hidden="true"
              className="absolute top-2 -bottom-8 left-[7.5px] w-px bg-line-strong group-last:hidden sm:top-[7.5px] sm:right-0 sm:bottom-auto sm:left-0 sm:h-px sm:w-auto sm:group-last:block"
            />
            <span
              aria-hidden="true"
              className={
                index === MILESTONES.length - 1
                  ? "absolute top-0 left-0 size-4 rounded-full border-2 border-accent bg-accent shadow-[0_0_0_5px_var(--accent-subtle)]"
                  : "absolute top-0 left-0 size-4 rounded-full border-2 border-ink bg-canvas"
              }
            />
            <p className="text-title font-display font-extrabold tabular-nums">{milestone.year}</p>
            <p className="mt-2 max-w-xs text-ink-secondary">{t(milestone.text)}</p>
          </li>
        ))}
      </ol>

      <div className="mt-16 grid gap-12 lg:mt-24 lg:grid-cols-[minmax(0,1fr)_24rem] lg:gap-20">
        <div className="max-w-2xl space-y-10 text-body-lg leading-8 text-ink-secondary">
          <section aria-labelledby="handarbeit">
            <h2 id="handarbeit" className="text-heading text-ink">
              {t("Sorgfalt statt Fließband")}
            </h2>
            <p className="mt-4">
              {t("Jedes Modell geht bei uns durch viele Hände, bevor es zu dir kommt: drucken, säubern, prüfen, einpacken. Manches bauen wir erst, wenn du bestellst. Wie lange das dauert, siehst du vorher am Artikel.")}
            </p>
          </section>
          <section aria-labelledby="sortiment">
            <h2 id="sortiment" className="text-heading text-ink">
              {t("Vom Autokran bis zur Straßenbahn")}
            </h2>
            <p className="mt-4">
              {rich(t("Bei uns findest du Autos, Lkw und Krane der 1930er bis 1980er in 1:87 und 1:43, Schienenfahrzeuge in 0, H0, TT und N, dazu Bausätze, Decals und Zubehör. Und fehlt dein Wunschmodell, bauen wir es dir als {custom}."), {
                custom: <TextLink href="/sonderanfertigung">{t("Sonderanfertigung")}</TextLink>,
              })}
            </p>
          </section>
          <section aria-labelledby="antrieb">
            <h2 id="antrieb" className="text-heading text-ink">
              {t("Was uns antreibt")}
            </h2>
            <p className="mt-4">
              {t("Wahrscheinlich dasselbe wie dich: Freude an kleinen Details, an Fahrzeugen mit Geschichte und an Dingen, die man gern in die Hand nimmt. Ob du seit Jahren sammelst oder gerade anfängst: Schön, dass du da bist.")}
            </p>
          </section>
        </div>

        <aside className="space-y-6 self-start">
          <section aria-labelledby="steckbrief" className="rounded-lg bg-surface p-6 sm:p-8">
            <h2 id="steckbrief" className="label-caps text-ink-tertiary">
              {t("Steckbrief")}
            </h2>
            <dl className="mt-5 divide-y divide-line">
              {FACTS.map((fact) => (
                <div key={t(fact.term)} className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-4 py-3 first:pt-0 last:pb-0">
                  <dt className="text-small text-ink-tertiary">{t(fact.term)}</dt>
                  <dd className="text-small text-ink">{t(fact.details)}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section aria-labelledby="kontakt" className="rounded-lg border border-line p-6 sm:p-8">
            <h2 id="kontakt" className="text-body font-medium">
              {t("Sprich uns an")}
            </h2>
            <p className="mt-2 text-small text-ink-secondary">
              {t("Per E-Mail, am Telefon oder persönlich am Messestand.")}
            </p>
            {imprint?.email ? (
              <p className="mt-4 text-small">
                <a href={`mailto:${imprint.email}`} className="break-all text-accent hover:underline">
                  {imprint.email}
                </a>
                {imprint.phone ? (
                  <>
                    <br />
                    <a href={phoneHref(imprint.phone)} className="text-accent hover:underline">
                      {imprint.phone}
                    </a>
                  </>
                ) : null}
              </p>
            ) : null}
            <Button asChild variant="secondary" size="sm" className="mt-5">
              <Link href="/termine">{t("Zu den Messeterminen")}</Link>
            </Button>
          </section>
        </aside>
      </div>
    </div>
  );
}
