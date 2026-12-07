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
import {
  bookReturnLabel,
  getGetReturnLabelDocumentUrl,
  getListReturnLabelsQueryKey,
  useListReturnLabels,
} from "@/lib/api/generated/admin-sales/admin-sales";
import type { AdminOrderOut, ReturnLabelOut, ShippingSetupOut } from "@/lib/api/generated/model";
import type { ApiProblem } from "@/lib/api/problem";
import { formatClock, formatLongDate } from "@/lib/format";
import { errorMessage } from "@/lib/i18n/problems";

/**
 * Return labels for a shipped order (ADR 0057): DHL Retoure from the customer's
 * address to the shop. The customer gets the PDF and the QR code by e-mail.
 */
export function ReturnLabels({
  order,
  setup,
  fromEbay,
}: {
  order: AdminOrderOut;
  setup: ShippingSetupOut;
  fromEbay: boolean;
}) {
  const queryClient = useQueryClient();
  const labels = useListReturnLabels(order.id, { query: { enabled: setup.books_returns === true } });
  const [weight, setWeight] = useState(String(setup.default_weight_g));
  const [problem, setProblem] = useState<string | undefined>(undefined);
  const book = useMutation<ReturnLabelOut, ApiProblem, number>({
    mutationFn: (grams) => bookReturnLabel(order.id, { weight_g: grams }),
    onSuccess() {
      void queryClient.invalidateQueries({ queryKey: getListReturnLabelsQueryKey(order.id) });
    },
  });
  const reason = carrierReasonOf(book.error);

  if (!setup.books_returns) {
    return (
      <p className="text-small text-ink-secondary">
        Retourenlabels gehen, sobald DHL Retoure im Vertrag ist und die Empfänger-ID auf dem Server
        eingetragen ist.
      </p>
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = parseWeight(weight);
    if ("problem" in parsed) {
      setProblem(parsed.problem);
      return;
    }
    setProblem(undefined);
    book.mutate(parsed.grams);
  }

  const items = labels.data?.items ?? [];
  return (
    <div className="space-y-4">
      {items.length > 0 ? (
        <ul className="space-y-2" aria-label="Retourenlabels">
          {items.map((label) => (
            <li
              key={label.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line bg-surface px-4 py-3"
            >
              <div>
                <p className="font-mono text-small">{groupDigits(label.shipment_number)}</p>
                <p className="text-hint text-ink-tertiary">
                  {formatLongDate(new Date(label.created_at))}, {formatClock(new Date(label.created_at))} Uhr
                  {fromEbay ? " · bitte selbst über eBay schicken" : " · per E-Mail an den Kunden"}
                </p>
              </div>
              <Button asChild size="sm" variant="secondary">
                <a href={getGetReturnLabelDocumentUrl(order.id, label.id)} target="_blank" rel="noopener">
                  Retourenlabel öffnen
                </a>
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      <form noValidate onSubmit={submit} aria-label="Retourenlabel erstellen">
        <p className="text-small text-ink-secondary">
          {fromEbay
            ? "Das Label öffnest du danach hier und schickst es dem Käufer über eBay."
            : `Der Kunde bekommt das Label als PDF und einen QR-Code für die Filiale an ${order.email}.`}
        </p>
        <FormField label="Gewicht in Gramm" hint="Ungefähr reicht." error={problem} className="mt-3">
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
        <FormError message={book.isError ? errorMessage(book.error) : undefined} className="mt-4" />
        {reason ? <CarrierReason carrier={setup.carrier} reason={reason} /> : null}
        {book.isSuccess ? (
          <p className="mt-3 text-small text-ink-secondary" role="status">
            Retourenlabel {groupDigits(book.data.shipment_number)} ist gebucht
            {fromEbay ? "." : " und geht gleich per E-Mail raus."}
          </p>
        ) : null}
        <Button
          type="submit"
          size="sm"
          className="mt-4 w-full"
          disabled={book.isPending}
          aria-busy={book.isPending || undefined}
        >
          {book.isPending ? `${setup.carrier} bucht …` : "Retourenlabel erstellen"}
        </Button>
      </form>
    </div>
  );
}
