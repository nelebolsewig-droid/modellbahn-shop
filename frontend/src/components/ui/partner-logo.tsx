import { labelName } from "@/lib/catalog/filters";
import { cn } from "@/lib/utils";
import { m } from "@/lib/i18n/locale";

/** The partner labels with their own logo under public/partner/ (cut out, transparent). */
const LOGOS: Record<string, { src: string; ratio: number; name: string }> = {
  "vehicle-world": { src: "/partner/vehicle-world.webp", ratio: 387 / 192, name: m("Vehicle World") },
  milmod: { src: "/partner/milmod.webp", ratio: 342 / 192, name: "MilMod" },
};

/** Is ``label`` a partner's (not adp's own)? */
export function isPartnerLabel(label: string | null | undefined): label is string {
  return !!label && label !== "adp";
}

/**
 * A partner label's logo in place of adp's wordmark. The height is set by the caller
 * (e.g. "h-5"); a label without a logo file shows its name.
 */
export function PartnerLogo({ label, className }: { label: string; className?: string }) {
  const logo = LOGOS[label];
  if (!logo) {
    return <span className={cn("font-bold text-ink", className)}>{labelName(label)}</span>;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- a small logo, nothing to optimise
    <img src={logo.src} alt={logo.name} className={cn("block w-auto", className)} style={{ aspectRatio: logo.ratio }} />
  );
}
