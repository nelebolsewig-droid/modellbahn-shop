"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import type { Route } from "next";
import Link from "next/link";
import { useMemo, useState, type ReactNode } from "react";

import { Basket, Catalogue, EMAIL_PATTERN, PayChoice, PRESS, RAISED, add, setQuantity } from "@/components/kiosk/kiosk-order";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { getPhoneOrderOptions, placePhoneOrder, quotePhoneOrder } from "@/lib/api/generated/admin-phone-orders/admin-phone-orders";
import type { CartOut, PhoneOrderInPayment, PhoneOrderInVia, PhoneOrderOut } from "@/lib/api/generated/model";
import type { ApiProblem } from "@/lib/api/problem";
import { formatPrice } from "@/lib/catalog/format";
import { errorMessage } from "@/lib/i18n/problems";
import { IDEMPOTENCY_HEADER, useIdempotencyKeys } from "@/lib/sales/idempotency";
import { cn } from "@/lib/utils";

type Picked = { variantId: string; quantity: number };
type Customer = { recipient: string; email: string; phone: string; street: string; postal_code: string; city: string; country_code: string };

const EMPTY: Customer = { recipient: "", email: "", phone: "", street: "", postal_code: "", city: "", country_code: "DE" };

const CHANNELS: readonly { via: PhoneOrderInVia; title: string; text: string; icon: ReactNode }[] = [
  { via: "phone", title: "Telefon", text: "Kunde ruft an", icon: <PhoneIcon /> },
  { via: "whatsapp", title: "WhatsApp", text: "Bestellung im Chat", icon: <ChatIcon /> },
];

/**
 * Takes an order on the phone or from a WhatsApp chat (ADR 0060): the same picking as the
 * fair's iPad, typed by the staff on one page. The order lands under „Bestellungen“ with
 * its channel; the customer gets the confirmation and the way to pay by e-mail.
 */
export function PhoneOrder() {
  const options = useQuery({ queryKey: ["phone-order-options"], queryFn: () => getPhoneOrderOptions() });
  const [via, setVia] = useState<PhoneOrderInVia>("phone");
  const [picked, setPicked] = useState<Picked[]>([]);
  const [customer, setCustomer] = useState<Customer>(EMPTY);
  const [payment, setPayment] = useState<PhoneOrderInPayment | null>(null);
  const [checked, setChecked] = useState(false);
  const [placed, setPlaced] = useState<PhoneOrderOut | null>(null);
  const { keyFor, settle } = useIdempotencyKeys();

  const lines = useMemo(() => picked.map((p) => ({ variant_id: p.variantId, quantity: p.quantity })), [picked]);
  const quote = useQuery<CartOut, ApiProblem>({
    queryKey: ["phone-order-quote", lines, customer.country_code],
    queryFn: () => quotePhoneOrder({ lines, country_code: customer.country_code }),
    placeholderData: (previous) => previous,
  });

  const problems = {
    recipient: customer.recipient.trim() ? null : "Bitte den Namen eintragen.",
    email: EMAIL_PATTERN.test(customer.email.trim()) ? null : "Bitte eine gültige E-Mail-Adresse eintragen; dorthin geht die Bestätigung.",
    street: customer.street.trim() ? null : "Bitte Straße und Hausnummer eintragen.",
    postal_code: customer.postal_code.trim() ? null : "Bitte die Postleitzahl eintragen.",
    city: customer.city.trim() ? null : "Bitte den Ort eintragen.",
  };
  const valid = Object.values(problems).every((p) => p === null);
  const count = picked.reduce((sum, p) => sum + p.quantity, 0);

  const order = useMutation<PhoneOrderOut, ApiProblem>({
    mutationFn: () => {
      const body = {
        via,
        lines,
        email: customer.email.trim(),
        phone: customer.phone.trim(),
        address: {
          recipient: customer.recipient.trim(),
          street: customer.street.trim(),
          postal_code: customer.postal_code.trim(),
          city: customer.city.trim(),
          country_code: customer.country_code,
        },
        payment: payment ?? "bank_transfer",
        expected_total_cents: quote.data?.totals.total_cents ?? 0,
      };
      return placePhoneOrder(body, { headers: { [IDEMPOTENCY_HEADER]: keyFor(body) } });
    },
    onSuccess(result) {
      settle();
      setPlaced(result);
    },
  });

  const startOver = () => {
    setPicked([]);
    setCustomer(EMPTY);
    setPayment(null);
    setChecked(false);
    setPlaced(null);
    order.reset();
  };

  if (placed) {
    return <Placed placed={placed} via={via} onNext={startOver} />;
  }

  const field = (key: keyof Customer, label: string, props: { type?: string; inputMode?: "email" | "numeric" | "tel"; hint?: string } = {}) => {
    const problem = key in problems ? problems[key as keyof typeof problems] : null;
    return (
      <label className="block">
        <span className="text-small font-medium">
          {label}
          {props.hint ? <span className="font-normal text-ink-tertiary"> · {props.hint}</span> : null}
        </span>
        <Input
          type={props.type}
          inputMode={props.inputMode}
          autoComplete="off"
          value={customer[key]}
          onChange={(event) => setCustomer({ ...customer, [key]: event.target.value })}
          aria-invalid={checked && problem ? true : undefined}
          className="mt-1.5 h-12"
        />
        {checked && problem ? <span className="mt-1 block text-hint text-danger">{problem}</span> : null}
      </label>
    );
  };

  return (
    <div className="space-y-8">
      <section aria-labelledby="phone-order-channel">
        <h2 id="phone-order-channel" className="label-caps text-ink-tertiary">
          1 · Wie kam die Bestellung?
        </h2>
        <div role="radiogroup" className="mt-3 grid max-w-xl grid-cols-2 gap-4">
          {CHANNELS.map((channel) => (
            <button
              key={channel.via}
              type="button"
              role="radio"
              aria-checked={via === channel.via}
              onClick={() => setVia(channel.via)}
              className={cn(
                RAISED,
                PRESS,
                "flex min-w-0 items-center gap-3 p-3 text-left sm:gap-4 sm:p-4",
                via === channel.via ? "border-2 border-action shadow-[0_18px_36px_-18px_rgba(232,99,43,0.7)]" : "hover:border-ink-secondary",
              )}
            >
              <span className={cn("hidden size-11 shrink-0 sm:grid place-items-center rounded-full", via === channel.via ? "bg-action text-on-action" : "bg-sunken text-ink-secondary")}>{channel.icon}</span>
              <span className="min-w-0">
                <span className="block text-body-lg font-semibold">{channel.title}</span>
                <span className="block text-small text-ink-secondary">{channel.text}</span>
              </span>
            </button>
          ))}
        </div>
      </section>

      <section aria-labelledby="phone-order-models">
        <h2 id="phone-order-models" className="label-caps text-ink-tertiary">
          2 · Modelle
        </h2>
        <div className="mt-3 grid gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <Catalogue onPick={(variantId) => setPicked((current) => add(current, variantId))} emptyText="Dazu gibt es nichts im Shop. Für Sonderwünsche lieber ein Projekt anlegen." />
          <Basket
            title="Bestellung"
            emptyText="Noch leer. Modell antippen, Maßstab und Ausführung wählen."
            quote={quote.data}
            onQuantity={(variantId, quantity) => setPicked((current) => setQuantity(current, variantId, quantity))}
          />
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <section aria-labelledby="phone-order-customer" className={cn(RAISED, "p-6")}>
          <h2 id="phone-order-customer" className="label-caps text-ink-tertiary">
            3 · Kunde und Versand
          </h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-6">
            <div className="sm:col-span-6">{field("recipient", "Vor- und Nachname")}</div>
            <div className="sm:col-span-3">{field("email", "E-Mail-Adresse", { type: "email", inputMode: "email", hint: "für die Bestätigung" })}</div>
            <div className="sm:col-span-3">{field("phone", via === "whatsapp" ? "WhatsApp-Nummer" : "Telefonnummer", { type: "tel", inputMode: "tel", hint: "freiwillig" })}</div>
            <div className="sm:col-span-6">{field("street", "Straße und Hausnummer")}</div>
            <div className="sm:col-span-2">{field("postal_code", "PLZ", { inputMode: "numeric" })}</div>
            <div className="sm:col-span-4">{field("city", "Ort")}</div>
            <label className="block sm:col-span-6">
              <span className="text-small font-medium">Land</span>
              <Select value={customer.country_code} onChange={(event) => setCustomer({ ...customer, country_code: event.target.value })} className="mt-1.5 h-12">
                {(quote.data?.countries ?? [{ code: "DE", name: "Deutschland" }]).map((country) => (
                  <option key={country.code} value={country.code}>
                    {country.name}
                  </option>
                ))}
              </Select>
            </label>
          </div>
        </section>

        <section aria-labelledby="phone-order-payment" className={cn(RAISED, "flex flex-col p-6")}>
          <h2 id="phone-order-payment" className="label-caps text-ink-tertiary">
            4 · Bezahlung
          </h2>
          <div role="radiogroup" className="mt-4 grid gap-4 sm:grid-cols-2">
            {options.data?.bank_transfer ? (
              <PayChoice selected={payment === "bank_transfer"} onSelect={() => setPayment("bank_transfer")} title="Vorkasse" text="Bankdaten kommen per E-Mail, zehn Tage Zeit. Erinnerung an Tag 7." />
            ) : null}
            {options.data?.pay_by_link ? (
              <PayChoice selected={payment === "link"} onSelect={() => setPayment("link")} title="Online per Link" text="Bezahllink in der Bestätigung (Karte, PayPal …), 24 Stunden gültig." />
            ) : null}
          </div>
          {quote.data && count > 0 ? (
            <p className="mt-6 flex items-baseline justify-between border-t border-line pt-4">
              <span className="text-ink-secondary">Gesamt inkl. Versand</span>
              <span className="text-heading tabular-nums">{formatPrice(quote.data.totals.total_cents)}</span>
            </p>
          ) : null}
          {order.isError ? (
            <p role="alert" className="mt-4 rounded-md border border-danger bg-danger-subtle px-4 py-3 text-small text-ink">
              {errorMessage(order.error)}
            </p>
          ) : null}
          <Button
            type="button"
            className="mt-6 h-14 w-full text-lg"
            disabled={count === 0 || payment === null || order.isPending || !quote.data?.ready_for_checkout}
            aria-busy={order.isPending || undefined}
            onClick={() => {
              setChecked(true);
              if (valid) {
                order.mutate();
              }
            }}
          >
            {order.isPending ? "Wird angelegt …" : "Bestellung anlegen"}
          </Button>
          <p className="mt-3 text-hint text-ink-tertiary">Der Kunde bekommt sofort eine Bestätigung per E-Mail.</p>
        </section>
      </div>
    </div>
  );
}

function Placed({ placed, via, onNext }: { placed: PhoneOrderOut; via: PhoneOrderInVia; onNext: () => void }) {
  return (
    <div className={cn(RAISED, "max-w-2xl p-8")}>
      <p className="label-caps text-ink-tertiary">{via === "phone" ? "Telefon-Bestellung" : "WhatsApp-Bestellung"} angelegt</p>
      <p className="mt-3 font-mono text-display tracking-tight">{placed.number}</p>
      <p className="mt-4 text-body-lg">
        {placed.payment === "bank_transfer"
          ? `Bankdaten für ${formatPrice(placed.totals.total_cents)} gehen an ${placed.email}.`
          : `Der Bezahllink für ${formatPrice(placed.totals.total_cents)} geht an ${placed.email}.`}
      </p>
      <p className="mt-1 text-small text-ink-secondary">
        {via === "whatsapp" ? "Tipp: die Bestellnummer auch kurz im Chat schicken." : "Tipp: die Bestellnummer am Telefon nennen."}
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <Button type="button" onClick={onNext}>
          Nächste Bestellung
        </Button>
        <Button asChild variant="secondary">
          <Link href={`/admin/bestellungen/${placed.id}` as Route}>Bestellung öffnen</Link>
        </Button>
      </div>
    </div>
  );
}

function PhoneIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2" strokeLinejoin="round" />
    </svg>
  );
}

function ChatIcon() {
  return (
    <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M4 20l1.3-3.9A8 8 0 1 1 8 19.2L4 20Z" strokeLinejoin="round" />
    </svg>
  );
}
