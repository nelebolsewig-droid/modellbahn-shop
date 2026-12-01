"use client";

import { useListVisits } from "@/lib/api/generated/admin-site/admin-site";
import type { VisitDayOut } from "@/lib/api/generated/model";
import { errorMessage } from "@/lib/i18n/problems";
import { cn } from "@/lib/utils";

const DAYS = 30;

/**
 * Besucher, a small panel for the narrow side: today, yesterday and the 30-day average,
 * below it the last 30 days as bars (today's in orange). Counted without cookies (ADR 0043).
 */
export function VisitorsGlance() {
  const visits = useListVisits(
    { days: DAYS },
    { query: { refetchInterval: 60_000 } },
  );
  const days = visits.data?.days ?? [];
  const today = days.at(-1);
  const yesterday = days.at(-2);
  const average =
    days.length > 0
      ? Math.round(
          days.reduce((sum, day) => sum + day.visitors, 0) / days.length,
        )
      : 0;
  const peak = Math.max(1, ...days.map((day) => day.visitors));

  return (
    <section className="bg-surface px-5 py-5 sm:px-6">
      <div className="flex items-baseline justify-between gap-4">
        <h2 className="text-heading">Besucher</h2>
        <span className="label-caps text-ink-secondary">ohne Cookies</span>
      </div>
      {visits.isError ? (
        <p role="alert" className="mt-4 text-small text-danger">
          {errorMessage(visits.error)}
        </p>
      ) : (
        <>
          <p className="mt-3 text-small text-ink-secondary tabular-nums">
            <b className="mr-1.5 font-display text-[2rem] leading-none font-extrabold tracking-[-0.04em] text-ink">
              {today ? today.visitors : "–"}
            </b>
            heute · {yesterday?.visitors ?? "–"} gestern · Ø {visits.data ? average : "–"}
            {today ? ` · ${today.page_views} Seitenaufrufe` : null}
          </p>
          <ol aria-label="Besucher der letzten 30 Tage" className="mt-4 flex h-14 items-end gap-[3px]">
            {days.map((day, index) => (
              <Bar key={day.day} day={day} height={day.visitors / peak} current={index === days.length - 1} />
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

function Bar({
  day,
  height,
  current,
}: {
  day: VisitDayOut;
  height: number;
  current: boolean;
}) {
  const label = `${new Date(`${day.day}T12:00:00`).toLocaleDateString("de-DE", { day: "numeric", month: "short" })}: ${day.visitors} Besucher`;
  return (
    <li title={label} className="flex h-full flex-1 items-end">
      <span className="sr-only">{label}</span>
      <span
        aria-hidden="true"
        className={cn(
          "block w-full",
          current ? "bg-action" : "bg-sunken",
        )}
        style={{ height: `${Math.max(4, Math.round(height * 100))}%` }}
      />
    </li>
  );
}
