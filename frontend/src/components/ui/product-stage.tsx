"use client";

import { useState } from "react";

import { cn } from "@/lib/utils";

import { PhotoMark } from "./photo-mark";
import { ResponsivePicture, type PictureImage } from "./responsive-picture";
import { useT } from "@/lib/i18n/client";

export type StageItem = { key: string; image: PictureImage; alt: string };

const ASPECTS = {
  "4/5": "aspect-[4/5]",
  "1/1": "aspect-square",
  "16/10": "aspect-[16/10]",
} as const;

type ProductStageProps = {
  items: readonly StageItem[];
  /** The stage's format (§11.3: 4:5, 1:1 or 16:10); the photo is never cropped. */
  aspect?: keyof typeof ASPECTS;
  /** Layout width of the stage, for the browser's choice of size. */
  sizes?: string;
  /** What the model is sold as, by name; with it, the photo carries the tag of the house. */
  finishes?: readonly string[];
  /**
   * Photos as they come, without tags and with little room around them: decals and the
   * partners' products bring pictures with their own lettering, ours would only clash.
   */
  plain?: boolean;
  className?: string;
};

/**
 * The frameless photo stage of a product page: the photo on the light stage with a
 * lot of room around it, so the details of the print show. Thumbnails below switch
 * the photo, which cross-fades in 320 ms.
 */
export function ProductStage({
  items,
  aspect = "4/5",
  sizes = "(min-width: 1024px) 50vw, 100vw",
  finishes,
  plain = false,
  className,
}: ProductStageProps) {
  const t = useT();
  const [index, setIndex] = useState(0);
  const current = items[Math.min(index, items.length - 1)];

  return (
    <div className={className}>
      <div className={cn("relative rounded-lg bg-stage", ASPECTS[aspect])}>
        {current ? (
          <div
            key={current.key}
            className={cn("absolute animate-stage-in", plain ? "inset-2 sm:inset-4" : "inset-6 sm:inset-12")}
          >
            <ResponsivePicture image={current.image} alt={current.alt} sizes={sizes} priority />
          </div>
        ) : (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-center">
            <p className="label-caps text-ink-tertiary">{t("Foto folgt")}</p>
            <p className="max-w-56 text-small text-ink-tertiary">
              {t("Das Modell wird gerade fotografiert.")}
            </p>
          </div>
        )}
        {current && finishes && !plain ? <PhotoMark finishes={finishes} /> : null}
      </div>
      {items.length > 1 ? (
        <ul aria-label={t("Fotos")} className="mt-4 flex flex-wrap gap-3">
          {items.map((item, position) => (
            <li key={item.key}>
              <button
                type="button"
                aria-label={`${t("Foto {n} von {count}", { n: position + 1, count: items.length })}: ${item.alt}`}
                aria-pressed={position === index}
                onClick={() => setIndex(position)}
                className={cn(
                  "block size-18 cursor-pointer overflow-hidden rounded-sm bg-stage p-1.5",
                  "border transition-[border-color] duration-150",
                  position === index ? "border-selected" : "border-transparent hover:border-line-strong",
                )}
              >
                <ResponsivePicture image={item.image} alt="" sizes="72px" variant="thumb" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
