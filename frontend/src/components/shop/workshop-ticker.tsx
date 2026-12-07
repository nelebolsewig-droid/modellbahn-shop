"use client";

import type { OrderOut } from "@/lib/api/generated/model";
import { formatClock } from "@/lib/format";
import { cn } from "@/lib/utils";
import { useLongDate, useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";

const PAINTED_STEPS = [m("Eingeplant"), m("Im Drucker"), m("Lackieren und Montage"), m("Verpacken")] as const;
/** Kits and decals get no paint: their pieces go from the printer straight to packing. */
const KIT_STEPS = [m("Eingeplant"), m("Im Drucker"), m("Verpacken")] as const;

/**
 * Werkstatt-Ticker (ADR 0034): for a paid order whose pieces are made for the customer,
 * where they stand in the workshop. The plates are planned as soon as the money is in;
 * when the first one is on the printer, the ticker says since when.
 */
export function WorkshopTicker({ order, className }: { order: OrderOut; className?: string }) {
  const t = useT();
  const longDate = useLongDate();
  const madeToOrder = order.lead_time_min_weeks !== null && order.lead_time_min_weeks !== undefined;
  const started = order.making_started_at ? new Date(order.making_started_at) : null;
  if (order.status !== "paid" || (!madeToOrder && started === null)) {
    return null;
  }
  const painted = order.lines.some((line) => line.finish_code === "painted");
  const steps = painted ? PAINTED_STEPS : KIT_STEPS;
  const finishing = painted && order.finishing_started_at ? new Date(order.finishing_started_at) : null;
  const current = finishing !== null ? 2 : started === null ? 0 : 1;
  return (
    <section aria-labelledby="werkstatt" className={cn("border border-line bg-surface", className)}>
      <div className="flex items-center gap-3 border-b border-line px-5 py-3">
        <span aria-hidden="true" className="relative flex size-2.5">
          <span className="absolute inset-0 animate-lamp-pulse rounded-full bg-accent" />
        </span>
        <h2 id="werkstatt" className="label-caps whitespace-nowrap text-ink-secondary">
          {t("Werkstatt-Ticker")}
        </h2>
        <span className="ml-auto font-mono text-hint text-ink-tertiary max-sm:hidden">{t("live aus der Werkstatt")}</span>
      </div>
      <div className="px-5 py-5">
        <p className="text-body-lg" aria-live="polite">
          {finishing ? (
            <>
              {t("Seit {longDate}, {clock} Uhr wird dein Modell lackiert und montiert.", { longDate: longDate(finishing), clock: formatClock(finishing) })}
            </>
          ) : started ? (
            <>
              {t("Seit {longDate}, {clock} Uhr läuft der Drucker für dich.", { longDate: longDate(started), clock: formatClock(started) })}
            </>
          ) : (
            <>{t("Deine Teile stehen auf dem Druckplan. Der Drucker legt bald los.")}</>
          )}
        </p>
        <ol className={cn("mt-5 grid gap-1.5", painted ? "grid-cols-4" : "grid-cols-3")} aria-label={t("Fortschritt in der Werkstatt")}>
          {steps.map((step, index) => (
            <li key={step} aria-current={index === current ? "step" : undefined} className="min-w-0">
              <span
                aria-hidden="true"
                className={cn(
                  "block h-1.5",
                  index < current ? "bg-ink" : index === current ? "animate-lamp-pulse bg-accent" : "bg-line",
                )}
              />
              <span className={cn("mt-2 block text-hint", index <= current ? "text-ink" : "text-ink-tertiary")}>{t(step)}</span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
