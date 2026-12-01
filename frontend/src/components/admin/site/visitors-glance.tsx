"use client";

import { useListVisits } from "@/lib/api/generated/admin-site/admin-site";
import type { VisitDayOut } from "@/lib/api/generated/model";
import { errorMessage } from "@/lib/i18n/problems";
import { cn } from "@/lib/utils";

const DAYS = 30;

/**
 * Besucher, one quiet line: today, yesterday and the 30-day average, beside it the
 * last 30 days as tiny bars (today's in orange). Counted without cookies (ADR 0043).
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
    <section className="flex items-center gap-4 bg-sunken/60 px-4 py-2.5 text-small">
      <p className="shrink-0">
        <span className="label-caps mr-2">Besucher</span>
        {visits.isError ? (
          <span role="alert" className="text-danger">
            {errorMessage(visits.error)}
          </span>
        ) : (
          <span className="tabular-nums" title={today ? `${today.page_views} Seitenaufrufe heute` : undefined}>
            <b className="font-semibold text-ink">{today ? today.visitors : "–"}</b> heute · {yesterday?.visitors ?? "–"} gestern · Ø{" "}
            {visits.data ? average : "–"}
          </span>
        )}
      </p>
      {visits.isError ? null : (
        <ol aria-label="Besucher der letzten 30 Tage" className="flex h-5 min-w-16 flex-1 items-end gap-px">
          {days.map((day, index) => (
            <Bar key={day.day} day={day} height={day.visitors / peak} current={index === days.length - 1} />
          ))}
        </ol>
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
          current ? "bg-action" : "bg-line",
        )}
        style={{ height: `${Math.max(4, Math.round(height * 100))}%` }}
      />
    </li>
  );
}
