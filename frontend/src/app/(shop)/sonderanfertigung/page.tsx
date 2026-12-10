import type { Metadata } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { PageHeading } from "@/components/site/page-heading";
import { LaserScene, PrintScene } from "@/components/site/technique-scenes";
import { WishForm } from "@/components/site/wish-form";
import { Button } from "@/components/ui/button";
import { loadImprint, phoneHref } from "@/lib/site/imprint";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Sonderanfertigung"),
    description: t(
      "Einzelstücke und Kleinserien im 3D-Druck und Lasercutting, nach deinen Vorstellungen.",
    ),
  };
}

type TechniqueProps = {
  title: string;
  drawing: ReactNode;
  items: readonly [string, string][];
};

async function Technique({ title, drawing, items }: TechniqueProps) {
  const t = await getT();
  return (
    <section
      aria-labelledby={`verfahren-${title}`}
      className="overflow-hidden rounded-lg bg-surface"
    >
      <div className="border-b border-line bg-[linear-gradient(var(--canvas),var(--stage))] px-8 pt-8 pb-6">
        <div className="mx-auto max-w-md">{drawing}</div>
      </div>
      <div className="p-6 sm:p-8">
        <h2 id={`verfahren-${title}`} className="text-heading">
          {title}
        </h2>
        <ul className="mt-5 space-y-4">
          {items.map(([head, text]) => (
            <li key={head} className="border-t border-line pt-4">
              <p className="font-medium">{t(head)}</p>
              <p className="mt-1 text-small text-ink-secondary">{t(text)}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

const STEPS = [
  {
    title: m("Schreib uns"),
    text: m(
      "Schick uns Maßstab, Stückzahl und Fotos oder eine Zeichnung vom Vorbild. Je mehr wir wissen, desto besser.",
    ),
  },
  {
    title: m("Dein Angebot"),
    text: m(
      "Wir sagen dir, was sich umsetzen lässt, in welchem Material und was es kostet.",
    ),
  },
  {
    title: m("Fertigung"),
    text: m(
      "Wir drucken, schneiden und prüfen dein Teil und schicken es dir zu.",
    ),
  },
] as const;

export default async function CustomWorkPage() {
  const t = await getT();
  await connection();
  const imprint = await loadImprint();
  const mail = imprint?.email
    ? `mailto:${imprint.email}?subject=${encodeURIComponent(t("Sonderanfertigung"))}`
    : null;

  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Service")} title={t("Sonderanfertigung")}>
        <p>
          {t(
            "Ein Modell, das es nirgends gibt? Ein Bauteil, das fehlt? Wir drucken oder lasern es dir, als Einzelstück oder kleine Serie.",
          )}
        </p>
      </PageHeading>

      <div className="mt-12 grid gap-6 lg:mt-16 lg:grid-cols-2">
        <Technique
          title={t("3D-Druck")}
          drawing={<PrintScene />}
          items={[
            [
              t("Prototypen und Einzelstücke"),
              t(
                "Vom ersten Probedruck bis zum Teil, das genau auf deine Anlage passt.",
              ),
            ],
            [
              t("Kleinserien"),
              t(
                "Ob ein Teil oder zwanzig: Wir drucken genau so viele, wie du brauchst.",
              ),
            ],
            [
              t("Das passende Material"),
              t("Wir überlegen mit dir, welches Material am besten passt."),
            ],
          ]}
        />
        <Technique
          title={t("Lasercutting")}
          drawing={<LaserScene />}
          items={[
            [
              t("Präzisionsschnitt"),
              t("Holz, Acryl und mehr, auf den Zehntelmillimeter genau."),
            ],
            [
              t("Gravuren"),
              t("Schilder, Geschenke und Dekorationen mit deinem Motiv."),
            ],
            [t("Gemischt"), t("Holz, Acryl und Druckteile in einem Stück.")],
          ]}
        />
      </div>

      <section aria-labelledby="ablauf" className="mt-16 lg:mt-24">
        <h2 id="ablauf" className="text-heading">
          {t("So kommst du zu deinem Teil")}
        </h2>
        <ol className="mt-8 grid gap-8 sm:grid-cols-3">
          {STEPS.map((step, index) => (
            <li
              key={t(step.title)}
              className="border-t border-line-strong pt-5"
            >
              <p className="font-mono text-hint text-ink-tertiary">
                0{index + 1}
              </p>
              <p className="mt-2 text-[1.25rem] leading-7 tracking-[-0.01em]">
                {t(step.title)}
              </p>
              <p className="mt-2 text-ink-secondary">{t(step.text)}</p>
            </li>
          ))}
        </ol>
      </section>

      <section
        aria-labelledby="anfrage"
        id="anfrage-formular"
        className="mt-16 grid gap-8 lg:mt-24 lg:grid-cols-[2fr_3fr] lg:items-start"
      >
        <div className="rounded-lg bg-selected p-8 text-on-selected sm:p-10">
          <h2 id="anfrage" className="text-heading">
            {t("Erzähl uns von deinem Projekt")}
          </h2>
          <p className="mt-2 text-on-selected/80">
            {t(
              "Wir schauen es uns an und schicken dir ein unverbindliches Angebot.",
            )}
          </p>
          {mail || imprint?.phone ? (
            <>
              <p className="mt-6 text-small text-on-selected/80">
                {t("Lieber direkt? Fotos und Zeichnungen gern per E-Mail.")}
              </p>
              <div className="mt-3 flex flex-wrap gap-3">
                {mail ? (
                  <Button asChild className="bg-canvas text-ink hover:bg-stage">
                    <a href={mail}>{t("E-Mail schreiben")}</a>
                  </Button>
                ) : null}
                {imprint?.phone ? (
                  <Button
                    asChild
                    variant="secondary"
                    className="border-on-selected/50 text-on-selected hover:border-on-selected"
                  >
                    <a href={phoneHref(imprint.phone)}>{imprint.phone}</a>
                  </Button>
                ) : null}
              </div>
            </>
          ) : null}
        </div>
        <WishForm />
      </section>
    </div>
  );
}
