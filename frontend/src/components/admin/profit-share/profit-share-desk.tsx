"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Panel } from "@/components/admin/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  getGetProfitShareQueryKey,
  useAddExpense,
  useGetProfitShare,
  useRemoveExpense,
} from "@/lib/api/generated/admin-profit-share/admin-profit-share";
import type { ExpenseCategory, MonthShareOut, ProfitShareOut } from "@/lib/api/generated/model";
import { formatPrice, parseEuroToCents } from "@/lib/catalog/format";
import { errorMessage } from "@/lib/i18n/problems";
import { monthLabel, shopDay } from "@/lib/sales/report";
import { cn } from "@/lib/utils";

/** The contract's first month (§ 1: from 18.11.2026). */
const FIRST_MONTH = "2026-11";

const CATEGORY_LABELS = {
  material: "Material (Resin, Zubehör)",
  shipping: "Versand (DHL, Verpackung)",
  fees: "Gebühren (SumUp, eBay, Bank)",
  software: "Server und Software",
  fair: "Messe (Standmiete, Fahrt)",
  equipment: "Drucker und Werkzeug",
  other: "Sonstiges",
} as const satisfies Record<ExpenseCategory, string>;

const VAT_CHOICES = [19, 7, 0] as const;

const dayFormat = new Intl.DateTimeFormat("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" });

function dayLabel(day: string): string {
  return dayFormat.format(new Date(`${day}T12:00:00Z`));
}

function shiftMonth(month: string, by: number): string {
  const [year = 2026, mon = 1] = month.split("-").map(Number);
  const date = new Date(Date.UTC(year, mon - 1 + by, 15));
  return date.toISOString().slice(0, 7);
}

function signed(cents: number): string {
  return cents < 0 ? `− ${formatPrice(-cents)}` : formatPrice(cents);
}

export function ProfitShareDesk() {
  const thisMonth = shopDay(new Date()).slice(0, 7);
  const [month, setMonth] = useState(thisMonth);
  const params = { month: `${month}-01` };
  const query = useGetProfitShare(params);

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" size="sm" disabled={month <= FIRST_MONTH} onClick={() => setMonth(shiftMonth(month, -1))} aria-label="Monat davor">
          ‹
        </Button>
        <p className="min-w-44 text-center text-body font-medium tabular-nums">{monthLabel(month)}</p>
        <Button variant="secondary" size="sm" disabled={month >= thisMonth} onClick={() => setMonth(shiftMonth(month, 1))} aria-label="Monat danach">
          ›
        </Button>
        {month !== thisMonth ? (
          <Button variant="ghost" size="sm" onClick={() => setMonth(thisMonth)}>
            Aktueller Monat
          </Button>
        ) : null}
      </div>

      {query.isPending ? <p className="text-ink-secondary">Wird berechnet …</p> : null}
      {query.isError ? <p className="text-danger">{errorMessage(query.error)}</p> : null}
      {query.data ? <Statement data={query.data} params={params} /> : null}
    </div>
  );
}

function Statement({ data, params }: { data: ProfitShareOut; params: { month: string } }) {
  const share = data.share;
  return (
    <>
      <section aria-label="Anteile" className="grid gap-4 sm:grid-cols-2">
        {share.shares.map((partner) => (
          <ShareCard key={partner.name} name={partner.name} percent={partner.percent} cents={partner.cents} />
        ))}
      </section>
      <p className="-mt-2 text-sm text-ink-secondary">
        {data.running
          ? `Der Monat läuft noch: Stand ${dayLabel(data.end)}. Ausgezahlt wird nach Monatsende, bis ${dayLabel(data.due_on)}.`
          : `Zu überweisen bis ${dayLabel(data.due_on)} (Vertrag § 5).`}{" "}
        <CopyButton data={data} />
      </p>

      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="So wird gerechnet">
          <dl className="grid gap-2 text-sm">
            <Row label="Einnahmen (Shop, eBay, Messe, brutto)" value={formatPrice(data.income_gross_cents)} />
            <Row label="darin 19 % Umsatzsteuer" value={signed(-data.income_vat_cents)} muted />
            <Row label="Einnahmen netto" value={formatPrice(data.income_net_cents)} strong />
            <Row label="Ausgaben netto" value={signed(-data.expenses_net_cents)} />
            <Row label="Gewinn des Monats" value={signed(share.profit_cents)} strong />
            {share.loss_carried_in_cents < 0 ? (
              <Row label="Verlust aus Vormonaten (§ 6)" value={signed(share.loss_carried_in_cents)} />
            ) : null}
            <Row label="Grundlage für die Anteile" value={formatPrice(share.base_cents)} strong />
            {share.shares.map((partner) => (
              <Row key={partner.name} label={`${partner.percent} % für ${partner.name}`} value={formatPrice(partner.cents)} />
            ))}
            <Row label="Bleibt bei adp-Modelle" value={formatPrice(share.company_cents)} muted />
            {share.loss_carried_out_cents < 0 ? (
              <Row label="Verlust, der in den nächsten Monat geht" value={signed(share.loss_carried_out_cents)} muted />
            ) : null}
          </dl>
          <p className="mt-4 text-xs text-ink-tertiary">
            Abschläge laut Vertrag. Die Jahresabrechnung des Steuerberaters (bis 30.06.) stellt den endgültigen Anteil fest.
            Erstattungen nach einem Widerruf und Gewerbesteuer sind hier noch nicht abgezogen.
          </p>
        </Panel>

        <ExpensePanel data={data} params={params} />
      </div>

      <History rows={data.history} />
    </>
  );
}

function ShareCard({ name, percent, cents }: { name: string; percent: number; cents: number }) {
  return (
    <div className="relative overflow-hidden rounded-md border border-line bg-surface p-6 shadow-[0_1px_0_rgba(38,33,30,0.06),0_12px_24px_-12px_rgba(38,33,30,0.25)] transition-transform duration-300 hover:-translate-y-0.5">
      <div aria-hidden className="absolute inset-x-0 top-0 h-1 bg-action" />
      <p className="label-caps text-ink-tertiary">
        {name} · {percent} %
      </p>
      <p className="mt-3 text-title font-medium tabular-nums">{formatPrice(cents)}</p>
    </div>
  );
}

function Row({ label, value, strong, muted }: { label: string; value: string; strong?: boolean; muted?: boolean }) {
  return (
    <div className={cn("flex items-baseline justify-between gap-4", strong && "border-t border-line pt-2 font-medium", muted && "text-ink-secondary")}>
      <dt>{label}</dt>
      <dd className="tabular-nums">{value}</dd>
    </div>
  );
}

function CopyButton({ data }: { data: ProfitShareOut }) {
  const [copied, setCopied] = useState(false);
  const text = [
    `Gewinnanteil ${monthLabel(data.month.slice(0, 7))}${data.running ? ` (Stand ${dayLabel(data.end)})` : ""}`,
    ...data.share.shares.map((p) => `${p.name}: ${formatPrice(p.cents)}`),
    `Grundlage: ${formatPrice(data.share.base_cents)}`,
  ].join("\n");
  return (
    <button
      type="button"
      className="font-medium text-accent underline underline-offset-2 hover:no-underline"
      onClick={() => {
        void navigator.clipboard.writeText(text).then(() => setCopied(true));
      }}
    >
      {copied ? "Kopiert" : "Beträge kopieren"}
    </button>
  );
}

function ExpensePanel({ data, params }: { data: ProfitShareOut; params: { month: string } }) {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: getGetProfitShareQueryKey(params) });
  const add = useAddExpense({ mutation: { onSuccess: refresh } });
  const remove = useRemoveExpense({ mutation: { onSuccess: refresh } });
  const [day, setDay] = useState(data.end);
  const [category, setCategory] = useState<ExpenseCategory>("material");
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [vat, setVat] = useState<number>(19);
  const cents = parseEuroToCents(amount);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!cents) {
      return;
    }
    add.mutate(
      { data: { spent_on: day, category, description, gross_cents: cents, vat_percent: vat } },
      {
        onSuccess: () => {
          setDescription("");
          setAmount("");
        },
      },
    );
  }

  const field = "h-10 rounded-sm border border-line-control bg-surface px-3 text-sm";
  return (
    <Panel title="Ausgaben im Monat" actions={<span className="text-sm tabular-nums text-ink-secondary">{formatPrice(data.expenses_gross_cents)} brutto</span>}>
      <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1 text-sm">
          Datum
          <input type="date" className={field} value={day} min={data.start} max={data.end} onChange={(e) => setDay(e.target.value)} required />
        </label>
        <label className="grid gap-1 text-sm">
          Art
          <select className={field} value={category} onChange={(e) => setCategory(e.target.value as ExpenseCategory)}>
            {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm sm:col-span-2">
          Wofür (optional)
          <Input value={description} maxLength={200} onChange={(e) => setDescription(e.target.value)} placeholder="z. B. Resin 5 kg, Rechnung 4711" />
        </label>
        <label className="grid gap-1 text-sm">
          Betrag laut Beleg (brutto, €)
          <Input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="119,00" required />
        </label>
        <label className="grid gap-1 text-sm">
          Umsatzsteuer auf dem Beleg
          <select className={field} value={vat} onChange={(e) => setVat(Number(e.target.value))}>
            {VAT_CHOICES.map((rate) => (
              <option key={rate} value={rate}>
                {rate === 0 ? "keine (0 %)" : `${rate} %`}
              </option>
            ))}
          </select>
        </label>
        <div className="flex items-center gap-3 sm:col-span-2">
          <Button type="submit" size="sm" disabled={!cents || add.isPending}>
            Ausgabe eintragen
          </Button>
          {amount && !cents ? <span className="text-sm text-danger">Betrag nicht lesbar</span> : null}
          {add.isError ? <span className="text-sm text-danger">{errorMessage(add.error)}</span> : null}
        </div>
      </form>

      {data.expenses.length === 0 ? (
        <p className="mt-5 text-sm text-ink-secondary">Noch keine Ausgaben in diesem Monat.</p>
      ) : (
        <ul className="mt-5 divide-y divide-line border-t border-line text-sm">
          {data.expenses.map((expense) => (
            <li key={expense.id} className="flex items-center gap-3 py-2">
              <span className="w-24 shrink-0 tabular-nums text-ink-secondary">{dayLabel(expense.spent_on)}</span>
              <span className="min-w-0 flex-1 truncate">
                {CATEGORY_LABELS[expense.category]}
                {expense.description ? <span className="text-ink-secondary"> · {expense.description}</span> : null}
              </span>
              <span className="tabular-nums" title={`netto ${formatPrice(expense.net_cents)}, ${expense.vat_percent} % USt`}>
                {formatPrice(expense.gross_cents)}
              </span>
              <Button
                variant="ghost"
                size="sm"
                disabled={remove.isPending}
                onClick={() => remove.mutate({ expenseId: expense.id })}
                aria-label={`Ausgabe vom ${dayLabel(expense.spent_on)} löschen`}
              >
                ✕
              </Button>
            </li>
          ))}
        </ul>
      )}
      {remove.isError ? <p className="mt-2 text-sm text-danger">{errorMessage(remove.error)}</p> : null}
    </Panel>
  );
}

function History({ rows }: { rows: MonthShareOut[] }) {
  if (rows.length < 2) {
    return null;
  }
  const names = (rows[0]?.shares ?? []).map((s) => s.name);
  return (
    <Panel title="Alle Monate seit Vertragsbeginn">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-left text-ink-tertiary">
            <tr>
              <th className="py-2 pr-4 font-normal">Monat</th>
              <th className="py-2 pr-4 text-right font-normal">Gewinn</th>
              <th className="py-2 pr-4 text-right font-normal">Grundlage</th>
              {names.map((name) => (
                <th key={name} className="py-2 pr-4 text-right font-normal">
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {[...rows].reverse().map((row) => (
              <tr key={row.month}>
                <td className="py-2 pr-4">{monthLabel(row.month.slice(0, 7))}</td>
                <td className="py-2 pr-4 text-right tabular-nums">{signed(row.profit_cents)}</td>
                <td className="py-2 pr-4 text-right tabular-nums">{formatPrice(row.base_cents)}</td>
                {row.shares.map((s) => (
                  <td key={s.name} className="py-2 pr-4 text-right font-medium tabular-nums">
                    {formatPrice(s.cents)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
