import { labelName } from "@/lib/catalog/filters";
import { cn } from "@/lib/utils";

/**
 * The partner labels with a logo under public/partner/. MilMod products carry the Vehicle World
 * logo as well (Nele's wish, 6.12.2026).
 */
const VEHICLE_WORLD = { src: "/partner/vehicle-world.svg", ratio: 220 / 48, name: "Vehicle World" };
const LOGOS: Record<string, { src: string; ratio: number; name: string }> = {
  "vehicle-world": VEHICLE_WORLD,
  milmod: VEHICLE_WORLD,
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
    // eslint-disable-next-line @next/next/no-img-element -- a small SVG, nothing to optimise
    <img src={logo.src} alt={logo.name} className={cn("block w-auto", className)} style={{ aspectRatio: logo.ratio }} />
  );
}
