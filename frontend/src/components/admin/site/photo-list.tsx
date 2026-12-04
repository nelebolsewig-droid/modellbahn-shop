"use client";

import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";

import { ResponsivePicture } from "@/components/ui/responsive-picture";
import type { FairImageOut } from "@/lib/api/generated/model";
import { errorMessage } from "@/lib/i18n/problems";
import { IMAGE_PICKER_ACCEPT, UnsuitableFileError, uploadImage } from "@/lib/media/upload";
import { fairPicture } from "@/lib/site/fair-image";
import { cn } from "@/lib/utils";

/** At most this many photos per project or help topic (the API's limit). */
export const PHOTOS_MAX = 12;

/** A photo in the list: one already saved (with its sizes), or one just uploaded. */
export type PhotoItem = { id: string; image?: FairImageOut; preview?: string };

export function photoItems(photos: readonly FairImageOut[]): PhotoItem[] {
  return photos.map((image) => ({ id: image.asset_id, image }));
}

const PHOTO_ERRORS = {
  type: "Das ist kein Foto, das wir lesen können (JPEG, PNG, HEIC, WebP).",
  size: "Das Foto ist größer als 50 MB.",
} as const;

type PhotoListProps = {
  value: readonly PhotoItem[];
  onChange: Dispatch<SetStateAction<PhotoItem[]>>;
  /** Tells the form that an upload is still running (no saving meanwhile). */
  onBusy?: (busy: boolean) => void;
  label?: string;
};

/**
 * The photos of a project or help topic, in order: add several at once (or take them
 * with the phone), put one first, take one away. They stay as taken, without the
 * photo studio; the first leads in the shop. Saving the form keeps the order.
 */
export function PhotoList({ value, onChange, onBusy, label = "Fotos" }: PhotoListProps) {
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => onBusy?.(uploading > 0), [uploading, onBusy]);

  async function add(files: File[]) {
    setError(null);
    const room = PHOTOS_MAX - value.length;
    if (files.length > room) {
      setError(`Höchstens ${PHOTOS_MAX} Fotos.`);
    }
    for (const file of files.slice(0, Math.max(room, 0))) {
      setUploading((count) => count + 1);
      try {
        const asset = await uploadImage(file, { studio: false });
        const preview = URL.createObjectURL(file);
        onChange((items) =>
          items.some((item) => item.id === asset.id) ? items : [...items, { id: asset.id, preview }],
        );
      } catch (problem) {
        setError(problem instanceof UnsuitableFileError ? PHOTO_ERRORS[problem.reason] : errorMessage(problem));
      } finally {
        setUploading((count) => count - 1);
      }
    }
  }

  function remove(id: string) {
    onChange(value.filter((item) => item.id !== id));
  }

  function lead(id: string) {
    const chosen = value.find((item) => item.id === id);
    if (chosen) {
      onChange([chosen, ...value.filter((item) => item.id !== id)]);
    }
  }

  return (
    <fieldset>
      <legend className="text-small font-medium">{label}</legend>
      <p className="mt-0.5 text-hint text-ink-tertiary">Das erste Foto steht vorne. Mehrere auf einmal gehen auch.</p>
      <ul className="mt-2 grid list-none grid-cols-3 gap-2 p-0 sm:grid-cols-4">
        {value.map((item, position) => {
          const picture = item.image ? fairPicture(item.image) : null;
          return (
            <li key={item.id} className="group relative">
              <div
                className={cn(
                  "relative aspect-square overflow-hidden rounded-sm border bg-sunken",
                  position === 0 ? "border-accent" : "border-line",
                )}
              >
                {picture ? (
                  <ResponsivePicture image={picture} alt="" sizes="6rem" variant="thumb" fit="cover" />
                ) : item.preview ? (
                  // eslint-disable-next-line @next/next/no-img-element -- a local preview of the upload
                  <img src={item.preview} alt="" className="size-full object-cover" />
                ) : (
                  <span className="flex size-full items-center justify-center text-hint text-ink-tertiary">
                    Wird vorbereitet …
                  </span>
                )}
                {position === 0 ? (
                  <span className="absolute top-0 left-0 bg-accent px-1.5 py-0.5 text-[0.625rem] font-semibold text-on-accent uppercase">
                    Vorne
                  </span>
                ) : null}
              </div>
              <div className="mt-1 flex justify-between gap-1 text-hint whitespace-nowrap">
                {position > 0 ? (
                  <button
                    type="button"
                    onClick={() => lead(item.id)}
                    aria-label={`Foto ${position + 1} nach vorne`}
                    className="text-ink-secondary hover:text-accent"
                  >
                    ← Vorne
                  </button>
                ) : (
                  <span />
                )}
                <button
                  type="button"
                  onClick={() => remove(item.id)}
                  aria-label={`Foto ${position + 1} entfernen`}
                  title="Entfernen"
                  className="text-ink-tertiary hover:text-danger"
                >
                  ✕
                </button>
              </div>
            </li>
          );
        })}
        {value.length < PHOTOS_MAX ? (
          <li>
            <button
              type="button"
              onClick={() => input.current?.click()}
              disabled={uploading > 0}
              className="flex aspect-square w-full flex-col items-center justify-center gap-1 rounded-sm border border-dashed border-line-strong bg-surface text-ink-tertiary transition-transform duration-200 hover:-translate-y-0.5 hover:border-accent hover:text-accent disabled:cursor-wait"
            >
              <svg
                viewBox="0 0 24 24"
                className="size-6"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
                aria-hidden="true"
              >
                <path d="M4 8h3l1.5-2h7L17 8h3v11H4z" />
                <circle cx="12" cy="13" r="3.5" />
              </svg>
              <span className="text-hint">{uploading > 0 ? "Lädt hoch …" : "Foto hinzufügen"}</span>
            </button>
          </li>
        ) : null}
      </ul>
      <input
        ref={input}
        type="file"
        multiple
        accept={IMAGE_PICKER_ACCEPT}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={(event) => {
          const files = Array.from(event.target.files ?? []);
          event.target.value = "";
          if (files.length > 0) {
            void add(files);
          }
        }}
      />
      {error ? (
        <p role="alert" className="mt-2 text-hint text-danger">
          {error}
        </p>
      ) : null}
    </fieldset>
  );
}
