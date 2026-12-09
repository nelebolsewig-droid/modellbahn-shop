/** How the staff took an order by hand (ADR 0060). */
export const TAKEN_VIA_LABELS = { phone: "Telefon", whatsapp: "WhatsApp" } as const;

/** The order came from eBay (it arrived paid, its buyer hears from eBay), or from the fair's iPad. */
export function ChannelBadge({ label = "eBay" }: { label?: string }) {
  return (
    <span className="inline-flex shrink-0 items-center rounded-none border border-line px-2 font-mono text-hint text-ink-secondary">
      {label}
    </span>
  );
}
