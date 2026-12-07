import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { fairPicture } from "@/lib/site/fair-image";
import { loadHelpTopic, paragraphs } from "@/lib/site/help";
import { cn } from "@/lib/utils";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata({ params }: PageProps<"/hilfestellung/[id]">): Promise<Metadata> {
  const t = await getT();
  const topic = await loadHelpTopic((await params).id);
  if (!topic) {
    return { title: t("Hilfestellung") };
  }
  return {
    title: `${topic.title} · ${t("Hilfestellung")}`,
    description: topic.summary || undefined,
  };
}

/**
 * One help topic. On wide screens the staff choose where the photos stand: below the text,
 * which then takes the full width (two photos side by side), or to the right of it. Phones
 * always show them below.
 */
export default async function HelpTopicPage({ params }: PageProps<"/hilfestellung/[id]">) {
  const t = await getT();
  const topic = await loadHelpTopic((await params).id);
  if (!topic) {
    notFound();
  }
  const pictures = topic.photos.flatMap((photo) => {
    const picture = fairPicture(photo);
    return picture ? [{ key: photo.asset_id, picture }] : [];
  });
  const beside = topic.photo_layout === "beside" && pictures.length > 0;
  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 pb-20 sm:px-8 lg:pt-16">
      <nav aria-label={t("Brotkrümel")} className="text-small text-ink-tertiary">
        <Link href="/hilfestellung" className="hover:text-ink">
          {t("Hilfestellung")}
        </Link>
        <span aria-hidden="true"> / </span>
        <span className="text-ink-secondary">{topic.title}</span>
      </nav>
      <div
        className={cn("mt-8 grid items-start gap-12 lg:gap-16", beside && "lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]")}
      >
        <div className={cn(beside && "lg:sticky lg:top-8")}>
          <p className="label-caps text-accent">{t("Hilfestellung")}</p>
          <h1 className="mt-4 text-title hyphens-auto break-words sm:text-display">{topic.title}</h1>
          {topic.summary ? <p className="mt-5 text-body-lg text-ink-secondary">{topic.summary}</p> : null}
          <div className={cn("mt-8 space-y-4 border-t border-line pt-8 text-ink-secondary", !beside && "text-body-lg")}>
            {paragraphs(topic.text).map((paragraph, index) => (
              <p key={index} className="whitespace-pre-line">
                {paragraph}
              </p>
            ))}
          </div>
          <Link
            href="/hilfestellung"
            className="mt-8 inline-block text-small font-medium text-accent hover:underline hover:underline-offset-4"
          >
            {t("Alle Themen")}
          </Link>
        </div>
        {pictures.length > 0 ? (
          <ol aria-label={t("Fotos")} className={cn("grid list-none gap-6 p-0", !beside && "md:grid-cols-2")}>
            {pictures.map(({ key, picture }, index) => (
              <li
                key={key}
                className="scroll-rise relative overflow-hidden border border-line-strong bg-stage shadow-[6px_6px_0_var(--accent-subtle)]"
              >
                <div
                  style={{
                    aspectRatio: `${picture.width} / ${picture.height}`,
                  }}
                >
                  <ResponsivePicture
                    image={picture}
                    alt={`${topic.title}, Foto ${index + 1}`}
                    sizes={
                      beside
                        ? "(min-width: 1024px) 58vw, 100vw"
                        : "(min-width: 1152px) 552px, (min-width: 768px) 50vw, 100vw"
                    }
                    priority={index === 0}
                  />
                </div>
                <span className="absolute top-0 left-0 bg-ink px-2 py-1 font-mono text-hint text-canvas">
                  {String(index + 1).padStart(2, "0")}
                </span>
              </li>
            ))}
          </ol>
        ) : null}
      </div>
    </div>
  );
}
