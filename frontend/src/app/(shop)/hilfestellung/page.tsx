import type { Metadata, Route } from "next";
import Link from "next/link";

import { PageHeading } from "@/components/site/page-heading";
import { Button } from "@/components/ui/button";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { fairPicture } from "@/lib/site/fair-image";
import { loadHelpTopics } from "@/lib/site/help";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Hilfestellung"),
    description: t("Tipps aus unserer Werkstatt für den Zusammenbau deiner Bausätze: mit Fotos Schritt für Schritt erklärt."),
  };
}

export default async function HelpPage() {
  const t = await getT();
  const topics = await loadHelpTopics();
  return (
    <>
      <div className="mx-auto max-w-6xl px-5 pt-12 pb-10 sm:px-8 lg:pt-20 lg:pb-16">
        <PageHeading caption={t("Hilfestellung")} title={t("Gut gebaut ist halb gewonnen")}>
          <p>
            {t("Hier zeigen wir dir, wie wir es in der Werkstatt machen: vom Lösen der Teile bis zum letzten Tropfen Kleber. Such dir ein Thema aus.")}
          </p>
        </PageHeading>
      </div>

      <section aria-label={t("Themen")} className="border-t border-line bg-stage">
        <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8 lg:py-20">
          {topics.length === 0 ? (
            <div className="scroll-rise border border-line-strong bg-surface p-8 shadow-[8px_8px_0_var(--accent-subtle)] sm:p-12">
              <p className="label-caps text-accent">{t("Gerade in Arbeit")}</p>
              <p className="mt-4 text-heading">{t("Die ersten Tipps schreiben wir gerade auf.")}</p>
              <p className="mt-3 max-w-xl text-ink-secondary">
                {t("Du hängst beim Zusammenbau fest? Schreib uns einfach, wir helfen dir gern weiter.")}
              </p>
            </div>
          ) : (
            <ul className="grid list-none gap-6 p-0 sm:grid-cols-2 lg:grid-cols-3">
              {topics.map((topic, index) => {
                const cover = topic.photos[0] ? fairPicture(topic.photos[0]) : null;
                return (
                  <li key={topic.id} className="scroll-rise">
                    <Link
                      href={`/hilfestellung/${topic.id}` as Route}
                      className="group flex h-full flex-col border border-line-strong bg-canvas shadow-[6px_6px_0_var(--accent-subtle)] transition-[transform,box-shadow] duration-200 hover:-translate-x-0.5 hover:-translate-y-0.5 hover:shadow-[9px_9px_0_var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-focus"
                    >
                      <div className="relative aspect-[4/3] overflow-hidden border-b border-line bg-sunken">
                        {cover ? (
                          <ResponsivePicture
                            image={cover}
                            alt=""
                            fit="cover"
                            sizes="(min-width: 1024px) 30vw, (min-width: 640px) 45vw, 90vw"
                            priority={index < 3}
                          />
                        ) : (
                          <span className="absolute inset-0 flex items-center justify-center font-mono text-display text-line-strong">
                            {String(index + 1).padStart(2, "0")}
                          </span>
                        )}
                        {topic.photos.length > 1 ? (
                          <span className="absolute right-3 bottom-3 bg-ink/80 px-2 py-0.5 text-hint text-canvas">
                            {t("{length} Fotos", { length: topic.photos.length })}
                          </span>
                        ) : null}
                      </div>
                      <div className="flex flex-1 flex-col p-5 sm:p-6">
                        <span className="font-mono text-hint text-ink-tertiary">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                        <h2 className="mt-1 text-[1.25rem] leading-7 font-bold hyphens-auto break-words">
                          {topic.title}
                        </h2>
                        {topic.summary ? <p className="mt-2 text-small text-ink-secondary">{topic.summary}</p> : null}
                        <span className="mt-auto pt-5 text-small font-medium text-accent group-hover:underline group-hover:underline-offset-4">
                          {t("Anschauen")}
                        </span>
                      </div>
                    </Link>
                  </li>
                );
              })}
            </ul>
          )}
          <div className="mt-12 flex flex-wrap gap-3">
            <Button asChild variant="secondary">
              <Link href="/der-weg-zum-perfekten-modell">{t("Zur Bauanleitung")}</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/katalog">{t("Zu den Produkten")}</Link>
            </Button>
          </div>
        </div>
      </section>
    </>
  );
}
