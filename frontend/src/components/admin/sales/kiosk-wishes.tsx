"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { Panel } from "@/components/admin/panel";
import { Button } from "@/components/ui/button";
import {
  getListKioskWishesQueryKey,
  listKioskWishes,
  markKioskWishDone,
} from "@/lib/api/generated/admin-kiosk/admin-kiosk";
import type { FairWishOut } from "@/lib/api/generated/model";
import { formatClock, formatLongDate } from "@/lib/format";

/** Models customers wished for on the fair's iPad (ADR 0058): open ones first. */
export function KioskWishes() {
  const client = useQueryClient();
  const wishes = useQuery({ queryKey: getListKioskWishesQueryKey(), queryFn: () => listKioskWishes() });
  const done = useMutation({
    mutationFn: (id: string) => markKioskWishDone(id),
    onSuccess: () => client.invalidateQueries({ queryKey: getListKioskWishesQueryKey() }),
  });
  const items = wishes.data?.items ?? [];
  const open = items.filter((w) => w.done_at === null).length;
  return (
    <Panel title={open > 0 ? `Sonderwünsche (${open} offen)` : "Sonderwünsche"}>
      {items.length === 0 ? (
        <p className="text-small text-ink-secondary">
          Noch keine. Am iPad können Kunden unter „Nicht dabei?“ ein Modell beschreiben, das es im Shop nicht gibt.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {items.map((wish) => (
            <Wish key={wish.id} wish={wish} onDone={() => done.mutate(wish.id)} busy={done.isPending && done.variables === wish.id} />
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Wish({ wish, onDone, busy }: { wish: FairWishOut; onDone: () => void; busy: boolean }) {
  const created = new Date(wish.created_at);
  return (
    <li className={wish.done_at ? "py-4 opacity-60" : "py-4"}>
      <p className="whitespace-pre-line text-body">{wish.text}</p>
      <p className="mt-2 text-small text-ink-secondary">
        {wish.name} ·{" "}
        <a className="text-accent underline-offset-2 hover:underline" href={`mailto:${wish.email}`}>
          {wish.email}
        </a>
        {wish.phone ? ` · ${wish.phone}` : ""}
      </p>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3 text-hint text-ink-tertiary">
        <span className="tabular-nums">
          {formatLongDate(created)}, {formatClock(created)} Uhr
        </span>
        {wish.done_at ? (
          <span>Erledigt</span>
        ) : (
          <Button type="button" size="sm" variant="secondary" onClick={onDone} disabled={busy} aria-busy={busy || undefined}>
            Erledigt
          </Button>
        )}
      </div>
    </li>
  );
}
