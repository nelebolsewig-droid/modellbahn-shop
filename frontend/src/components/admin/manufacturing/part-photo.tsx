"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRef } from "react";

import { getGetMediaAssetQueryKey, getMediaAsset } from "@/lib/api/generated/admin-media/admin-media";
import { setPartPhoto } from "@/lib/api/generated/admin-manufacturing/admin-manufacturing";
import type { PartOut } from "@/lib/api/generated/model";
import { STL_ACCEPT, stlPhoto } from "@/lib/manufacturing/stl-photo";
import { uploadImage } from "@/lib/media/upload";
import { cn } from "@/lib/utils";

import { useManufacturingRefresh } from "./use-manufacturing";

/** The smallest rendition of an asset that is still sharp at 56 px, or none while it renders. */
function thumbnailUrl(renditions: readonly { width: number; url: string; format: string }[]): string | null {
  const fitting = renditions.filter((r) => r.format === "webp" || r.format === "jpeg" || r.format === "png");
  return [...fitting].sort((a, b) => a.width - b.width).find((r) => r.width >= 112)?.url ?? fitting[0]?.url ?? null;
}

/**
 * The part's photo in the list, and "STL" to make it: the STL is rendered here in the
 * browser into a grey resin photo, uploaded as an image and set on the part. The shop
 * shows it in the contents of every kit whose bill of materials names the part.
 */
export function PartPhoto({ part, mayPlan }: { part: PartOut; mayPlan: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const refresh = useManufacturingRefresh();
  const assetId = part.photo_asset_id;
  const asset = useQuery({
    queryKey: getGetMediaAssetQueryKey(assetId ?? ""),
    queryFn: ({ signal }) => getMediaAsset(assetId ?? "", { signal }),
    enabled: assetId !== null,
    // Renditions appear once the worker is through; look again until they are there.
    refetchInterval: (query) => (query.state.data && query.state.data.renditions.length === 0 ? 3000 : false),
  });
  const upload = useMutation<void, Error, File>({
    mutationFn: async (stl) => {
      const photo = await stlPhoto(stl, part.part_number || part.name);
      const uploaded = await uploadImage(photo, { studio: false });
      await setPartPhoto(part.id, { asset_id: uploaded.id });
    },
    onSuccess: refresh,
  });
  const url = asset.data ? thumbnailUrl(asset.data.renditions) : null;

  return (
    <div className="flex shrink-0 flex-col items-center gap-1">
      <div
        className={cn(
          "flex size-14 items-center justify-center overflow-hidden rounded-sm border border-line bg-stage",
          upload.isPending && "animate-pulse",
        )}
      >
        {url ? (
          // eslint-disable-next-line @next/next/no-img-element -- a small thumbnail from the media storage
          <img src={url} alt={`Foto von ${part.name}`} className="size-full object-contain" />
        ) : (
          <span className="text-[0.625rem] text-ink-tertiary">{assetId ? "…" : "kein Foto"}</span>
        )}
      </div>
      {mayPlan ? (
        <>
          <input
            ref={input}
            type="file"
            accept={STL_ACCEPT}
            className="sr-only"
            aria-label={`STL für ${part.name} wählen`}
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (file) {
                upload.mutate(file);
              }
            }}
          />
          <button
            type="button"
            onClick={() => input.current?.click()}
            disabled={upload.isPending}
            title="STL hochladen: daraus entsteht das Teilefoto für den Lieferumfang im Shop"
            className="text-[0.6875rem] font-medium text-accent hover:underline disabled:text-ink-tertiary"
          >
            {upload.isPending ? "rendert …" : assetId ? "neue STL" : "STL"}
          </button>
          {upload.isError ? (
            <span role="alert" className="max-w-20 text-center text-[0.625rem] text-danger">
              STL nicht lesbar
            </span>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
