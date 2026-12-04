import { labelName } from "@/lib/catalog/filters";
import { cn } from "@/lib/utils";

/** The partner labels with a logo of their own under public/partner/<label>.svg. */
const LOGOS: Record<string, { src: string; ratio: number }> = {
  "vehicle-world": { src: "/partner/vehicle-world.svg", ratio: 220 / 48 },
  milmod: { src: "/partner/milmod.svg", ratio: 170 / 48 },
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
  const name = labelName(label);
  if (!logo) {
    return <span className={cn("font-bold text-ink", className)}>{name}</span>;
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element -- a small SVG, nothing to optimise
    <img src={logo.src} alt={name} className={cn("block w-auto", className)} style={{ aspectRatio: logo.ratio }} />
  );
}
