"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { FormError } from "@/components/forms/form-error";
import {
  CarrierReason,
  carrierReasonOf,
  groupDigits,
  parseWeight,
} from "@/components/admin/sales/shipping-label";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import {
  bookReplacement,
  getGetReplacementLabelDocumentUrl,
  getGetReplacementLabelImageUrl,
  getListReplacementsQueryKey,
  useListReplacements,
} from "@/lib/api/generated/admin-sales/admin-sales";
import {
  ReplacementReason,
  type AdminOrderOut,
  type ReplacementIn,
  type ReplacementOut,
  type ShippingSetupOut,
} from "@/lib/api/generated/model";
import type { ApiProblem } from "@/lib/api/problem";
import { formatClock, formatLongDate } from "@/lib/format";
import { errorMessage } from "@/lib/i18n/problems";

export const REASON_NAMES: Readonly<Record<ReplacementReason, string>> = {
  [ReplacementReason.transport_damage]: "Transportschaden",
  [ReplacementReason.lost]: "Paket verloren",
  [ReplacementReason.wrong_item]: "Falsch geliefert",
  [ReplacementReason.other]: "Sonstiges",
};

/**
 * Replacement parcels for a shipped order (ADR 0061): after transport damage or a lost
 * parcel the same pieces go out once more, free of charge. A new DHL label to the
 * order's address; each one stays listed here as the order's note.
 */
export function ReplacementLabels({
  order,
  setup,
}: {
  order: AdminOrderOut;
  setup: ShippingSetupOut;
}) {
  const queryClient = useQueryClient();
  const replacements = useListReplacements(order.id);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState<ReplacementReason>(ReplacementReason.transport_damage);
  const [note, setNote] = useState("");
  const [fromStock, setFromStock] = useState(true);
  const [weight, setWeight] = useState(String(setup.default_weight_g));
  const [problem, setProblem] = useState<string | undefined>(undefined);
  const book = useMutation<ReplacementOut, ApiProblem, ReplacementIn>({
    mutationFn: (body) => bookReplacement(order.id, body),
    onSuccess() {
      setOpen(false);
      setNote("");
      void queryClient.invalidateQueries({ queryKey: getListReplacementsQueryKey(order.id) });
    },
  });
  const carrierReason = carrierReasonOf(book.error);
  const items = replacements.data?.items ?? [];

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = parseWeight(weight);
    if ("problem" in parsed) {
      setProblem(parsed.problem);
      return;
    }
    setProblem(undefined);
    book.mutate({ reason, note, weight_g: parsed.grams, from_stock: fromStock });
  }

  return (
    <div className="space-y-4">
      {items.length > 0 ? (
        <ul className="space-y-2" aria-label="Ersatzlieferungen">
          {items.map((item) => (
            <li
              key={item.id}
              className="space-y-2 rounded-md border border-line bg-surface px-4 py-3"
            >
              <div>
                <p className="text-small font-medium">
                  Ersatzlieferung · {REASON_NAMES[item.reason]}
                </p>
                <p className="font-mono text-small">{groupDigits(item.shipment_number)}</p>
                <p className="text-hint text-ink-tertiary">
                  {formatLongDate(new Date(item.created_at))}, {formatClock(new Date(item.created_at))} Uhr
                  {item.from_stock ? " · aus dem Lager ausgebucht" : " · Lager unverändert"}
                </p>
                {item.note ? <p className="mt-1 text-small text-ink-secondary">{item.note}</p> : null}
              </div>
              <span className="flex flex-wrap items-center gap-2">
                <Button asChild size="sm">
                  <a href={getGetReplacementLabelDocumentUrl(order.id, item.id)} target="_blank" rel="noopener">
                    Label öffnen
                  </a>
                </Button>
                <Button asChild size="sm" variant="secondary">
                  <a
                    href={getGetReplacementLabelImageUrl(order.id, item.id)}
                    download={`${item.carrier}-${item.shipment_number}.png`}
                  >
                    Als Bild
                  </a>
                </Button>
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      {book.isSuccess ? (
        <p className="text-small text-ink-secondary" role="status">
          Neues Versandlabel {groupDigits(book.data.shipment_number)} ist gebucht. Oben öffnen und drucken.
        </p>
      ) : null}
      {!setup.books_labels ? (
        <p className="text-small text-ink-secondary">
          Ersatzlieferungen gehen, sobald {setup.carrier} auf dem Server eingerichtet ist.
        </p>
      ) : !open ? (
        <Button type="button" size="sm" variant="secondary" className="w-full" onClick={() => setOpen(true)}>
          Ersatzlieferung / neues Label
        </Button>
      ) : (
        <form noValidate onSubmit={submit} aria-label="Ersatzlieferung buchen" className="space-y-3">
          <p className="text-small text-ink-secondary">
            Kostenlos für den Kunden: dieselben Modelle noch einmal an die Lieferadresse. Rechnung und
            Bestellung bleiben, wie sie sind.
          </p>
          <label className="block">
            <span className="text-small font-medium">Grund</span>
            <Select
              value={reason}
              onChange={(event) => setReason(event.target.value as ReplacementReason)}
              className="mt-1.5"
            >
              {Object.values(ReplacementReason).map((value) => (
                <option key={value} value={value}>
                  {REASON_NAMES[value]}
                </option>
              ))}
            </Select>
          </label>
          <FormField label="Vermerk" hint="Freiwillig, z. B. was kaputt war.">
            {(control) => (
              <Input
                {...control}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                maxLength={500}
                autoComplete="off"
              />
            )}
          </FormField>
          <FormField label="Gewicht in Gramm" hint="Ungefähr reicht." error={problem}>
            {(control) => (
              <div className="flex items-center gap-3">
                <Input
                  {...control}
                  value={weight}
                  onChange={(event) => setWeight(event.target.value)}
                  inputMode="numeric"
                  autoComplete="off"
                  maxLength={6}
                  className="max-w-36 font-mono tabular-nums"
                />
                <span className="text-small text-ink-secondary">g</span>
              </div>
            )}
          </FormField>
          <label className="flex items-start gap-3 text-small">
            <input
              type="checkbox"
              checked={fromStock}
              onChange={(event) => setFromStock(event.target.checked)}
              className="mt-1 size-4 shrink-0 accent-[var(--selected)]"
            />
            <span>Modelle aus dem Lager ausbuchen (als beschädigt)</span>
          </label>
          <FormError message={book.isError ? errorMessage(book.error) : undefined} />
          {carrierReason ? <CarrierReason carrier={setup.carrier} reason={carrierReason} /> : null}
          <div className="flex gap-2">
            <Button
              type="submit"
              size="sm"
              className="flex-1"
              disabled={book.isPending}
              aria-busy={book.isPending || undefined}
            >
              {book.isPending ? `${setup.carrier} bucht …` : "Neues Versandlabel buchen"}
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => setOpen(false)}>
              Abbrechen
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
