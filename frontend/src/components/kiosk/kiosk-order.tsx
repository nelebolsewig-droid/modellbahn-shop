"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, type ReactNode } from "react";

import { Wordmark } from "@/components/site/wordmark";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { Select } from "@/components/ui/select";
import { endKiosk, getKiosk, placeKioskOrder, placeKioskWish, quoteKiosk } from "@/lib/api/generated/kiosk/kiosk";
import type { CartOut, KioskOrderInPayment, KioskOrderOut, StoreProductCardOut } from "@/lib/api/generated/model";
import { getStoreProduct, listStoreProducts } from "@/lib/api/generated/store-catalog/store-catalog";
import type { ApiProblem } from "@/lib/api/problem";
import { formatPrice, finishLabel } from "@/lib/catalog/format";
import { SHOP_NAME } from "@/lib/config";
import { errorMessage } from "@/lib/i18n/problems";
import { IDEMPOTENCY_HEADER, useIdempotencyKeys } from "@/lib/sales/idempotency";
import { cn } from "@/lib/utils";

/** After the thank-you page, the iPad starts over by itself for the next customer. */
const RESET_AFTER_MS = 60_000;

type Step = "pick" | "details" | "pay" | "done" | "wish" | "wished";
type Picked = { variantId: string; quantity: number };
type Details = { recipient: string; email: string; street: string; postal_code: string; city: string; country_code: string };

const EMPTY_DETAILS: Details = { recipient: "", email: "", street: "", postal_code: "", city: "", country_code: "DE" };
const STEPS: readonly { key: Exclude<Step, "done" | "wish" | "wished">; label: string }[] = [
  { key: "pick", label: "Modelle wählen" },
  { key: "details", label: "Deine Daten" },
  { key: "pay", label: "Bezahlen" },
];

/** A raised surface: the cards stand off the canvas a little, as on a workbench. */
export const RAISED = "rounded-lg border border-line bg-surface shadow-[0_1px_0_rgba(38,33,30,0.06),0_18px_36px_-22px_rgba(38,33,30,0.45)]";
export const PRESS = "transition-transform duration-150 ease-out active:translate-y-0.5 active:shadow-none";

/**
 * The fair's iPad (ADR 0058): the customer picks models, types name and address, chooses
 * to pay at the stand or by transfer, and orders. Nothing else of the shop or the
 * Stellwerk is reachable from here; the staff lock the device again with "Beenden".
 */
export function KioskOrder() {
  const kiosk = useQuery({ queryKey: ["kiosk"], queryFn: () => getKiosk(), retry: false, refetchInterval: 5 * 60_000 });
  if (kiosk.isPending) {
    return <Screen><p className="p-12 text-body-lg text-ink-secondary">Einen Moment …</p></Screen>;
  }
  if (kiosk.isError) {
    return <Locked />;
  }
  return <OrderFlow fairName={kiosk.data.fair_name ?? null} bankTransfer={kiosk.data.bank_transfer} />;
}

function Screen({ children, header }: { children: ReactNode; header?: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-ink select-none">
      <header className="flex items-center justify-between gap-6 border-b border-line bg-surface px-8 py-5">
        <Wordmark name={SHOP_NAME} className="text-[1.75rem]" />
        {header}
      </header>
      <main className="flex flex-1 flex-col">{children}</main>
    </div>
  );
}

function Locked() {
  return (
    <Screen>
      <div className="mx-auto flex max-w-xl flex-1 flex-col justify-center px-8 py-16">
        <p className="label-caps text-ink-tertiary">Messe-Bestellung</p>
        <h1 className="mt-4 text-title">Dieses Gerät ist gesperrt.</h1>
        <p className="mt-4 text-body-lg text-ink-secondary">
          Bitte sprich uns am Stand an. Zum Freischalten meldet sich jemand vom Team im Stellwerk an und tippt unter „Messe-iPad“ auf „Starten“.
        </p>
        <Button asChild variant="secondary" className="mt-8 self-start">
          <a href="/admin/messe-ipad">Zum Stellwerk</a>
        </Button>
      </div>
    </Screen>
  );
}

function OrderFlow({ fairName, bankTransfer }: { fairName: string | null; bankTransfer: boolean }) {
  const router = useRouter();
  const [step, setStep] = useState<Step>("pick");
  const [picked, setPicked] = useState<Picked[]>([]);
  const [details, setDetails] = useState<Details>(EMPTY_DETAILS);
  const [payment, setPayment] = useState<KioskOrderInPayment | null>(null);
  const [placed, setPlaced] = useState<KioskOrderOut | null>(null);
  const [ending, setEnding] = useState(false);
  const { keyFor, settle } = useIdempotencyKeys();

  const lines = useMemo(() => picked.map((p) => ({ variant_id: p.variantId, quantity: p.quantity })), [picked]);
  const quote = useQuery<CartOut, ApiProblem>({
    queryKey: ["kiosk-quote", lines, details.country_code],
    queryFn: () => quoteKiosk({ lines, country_code: details.country_code }),
    placeholderData: (previous) => previous,
  });

  const order = useMutation<KioskOrderOut, ApiProblem>({
    mutationFn: () => {
      const body = {
        lines,
        email: details.email.trim(),
        address: {
          recipient: details.recipient.trim(),
          street: details.street.trim(),
          postal_code: details.postal_code.trim(),
          city: details.city.trim(),
          country_code: details.country_code,
        },
        payment: payment ?? "stand",
        expected_total_cents: quote.data?.totals.total_cents ?? 0,
      };
      return placeKioskOrder(body, { headers: { [IDEMPOTENCY_HEADER]: keyFor(body) } });
    },
    onSuccess(result) {
      settle();
      setPlaced(result);
      setStep("done");
    },
  });

  const startOver = () => {
    setPicked([]);
    setDetails(EMPTY_DETAILS);
    setPayment(null);
    setPlaced(null);
    order.reset();
    setStep("pick");
  };

  useEffect(() => {
    if (step !== "done" && step !== "wished") {
      return;
    }
    const timer = window.setTimeout(startOver, RESET_AFTER_MS);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- restart only when the step changes
  }, [step]);

  const end = useMutation({
    mutationFn: () => endKiosk(),
    onSettled() {
      router.replace("/admin/anmelden");
    },
  });

  const count = picked.reduce((sum, p) => sum + p.quantity, 0);

  return (
    <Screen
      header={
        <div className="flex items-center gap-6">
          <p className="hidden text-right sm:block">
            <span className="label-caps block text-ink-tertiary">Messe-Bestellung</span>
            {fairName ? <span className="font-medium">{fairName}</span> : null}
          </p>
          <Button type="button" variant="ghost" size="sm" onClick={() => setEnding(true)}>
            Beenden
          </Button>
        </div>
      }
    >
      {step === "pick" || step === "details" || step === "pay" ? <StepRail step={step} /> : null}

      {step === "pick" ? (
        <div className="grid flex-1 gap-8 px-8 pb-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <Catalogue onPick={(variantId) => setPicked((current) => add(current, variantId))} />
          <div className="space-y-6">
            <Basket
              quote={quote.data}
              onQuantity={(variantId, quantity) => setPicked((current) => setQuantity(current, variantId, quantity))}
              action={
                <Button type="button" className="h-16 w-full text-lg" disabled={count === 0 || !quote.data?.ready_for_checkout} onClick={() => setStep("details")}>
                  Weiter zu deinen Daten
                </Button>
              }
            />
            <button type="button" onClick={() => setStep("wish")} className={cn(RAISED, PRESS, "block w-full p-6 text-left hover:border-action")}>
              <span className="label-caps block text-ink-tertiary">Nicht dabei?</span>
              <span className="mt-2 block text-body-lg font-semibold">Sonderwunsch äußern</span>
              <span className="mt-1 block text-body text-ink-secondary">Beschreib uns dein Wunschmodell. Wir prüfen es und melden uns bei dir.</span>
            </button>
          </div>
        </div>
      ) : null}

      {step === "details" ? (
        <DetailsForm
          details={details}
          countries={quote.data?.countries ?? []}
          onChange={setDetails}
          onBack={() => setStep("pick")}
          onNext={() => setStep("pay")}
        />
      ) : null}

      {step === "pay" ? (
        <div className="grid flex-1 gap-8 px-8 pb-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <section>
            <h2 className="text-heading">Wie möchtest du bezahlen?</h2>
            <div className="mt-6 grid gap-5 md:grid-cols-2">
              <PayChoice
                selected={payment === "stand"}
                onSelect={() => setPayment("stand")}
                title="Gleich hier am Stand"
                text="Mit Karte oder bar. Wir kassieren direkt bei uns am Tisch."
              />
              {bankTransfer ? (
                <PayChoice
                  selected={payment === "bank_transfer"}
                  onSelect={() => setPayment("bank_transfer")}
                  title="Per Überweisung"
                  text="Die Bankdaten kommen per E-Mail. Du hast zehn Tage Zeit."
                />
              ) : null}
            </div>
            <div className={cn(RAISED, "mt-8 p-6 text-body text-ink-secondary")}>
              <p className="label-caps text-ink-tertiary">Lieferung an</p>
              <p className="mt-2 text-ink">
                {details.recipient}, {details.street}, {details.postal_code} {details.city}
              </p>
              <p>{details.email}</p>
            </div>
            {order.isError ? (
              <p role="alert" className="mt-6 rounded-md border border-danger bg-danger-subtle px-5 py-4 text-body text-ink">
                {errorMessage(order.error)}
              </p>
            ) : null}
            <div className="mt-8 flex flex-wrap gap-4">
              <Button type="button" variant="secondary" className="h-16 px-8 text-lg" onClick={() => setStep("details")}>
                Zurück
              </Button>
              <Button
                type="button"
                className="h-16 flex-1 px-8 text-lg"
                disabled={payment === null || order.isPending || !quote.data}
                aria-busy={order.isPending || undefined}
                onClick={() => order.mutate()}
              >
                {order.isPending ? "Wird bestellt …" : "Zahlungspflichtig bestellen"}
              </Button>
            </div>
          </section>
          <Basket quote={quote.data} />
        </div>
      ) : null}

      {step === "done" && placed ? <ThankYou placed={placed} onNext={startOver} /> : null}

      {step === "wish" ? <WishForm onBack={() => setStep("pick")} onSent={() => setStep("wished")} /> : null}

      {step === "wished" ? <WishThanks onNext={startOver} /> : null}

      <Dialog open={ending} onOpenChange={setEnding}>
        <DialogContent>
          <DialogTitle>Messe-iPad beenden?</DialogTitle>
          <DialogDescription>
            Danach ist das Gerät gesperrt. Zum Weitermachen meldet sich jemand vom Team wieder im Stellwerk an.
          </DialogDescription>
          <div className="mt-6 flex flex-wrap justify-end gap-3">
            <DialogClose asChild>
              <Button type="button" variant="secondary">Abbrechen</Button>
            </DialogClose>
            <Button type="button" onClick={() => end.mutate()} disabled={end.isPending}>
              Beenden
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </Screen>
  );
}

export function add(current: Picked[], variantId: string): Picked[] {
  const line = current.find((p) => p.variantId === variantId);
  if (line) {
    return current.map((p) => (p.variantId === variantId ? { ...p, quantity: Math.min(99, p.quantity + 1) } : p));
  }
  return [...current, { variantId, quantity: 1 }];
}

export function setQuantity(current: Picked[], variantId: string, quantity: number): Picked[] {
  if (quantity <= 0) {
    return current.filter((p) => p.variantId !== variantId);
  }
  return current.map((p) => (p.variantId === variantId ? { ...p, quantity } : p));
}

function StepRail({ step }: { step: Step }) {
  const index = STEPS.findIndex((s) => s.key === step);
  return (
    <ol className="flex gap-3 px-8 py-6" aria-label="Schritte">
      {STEPS.map((s, i) => (
        <li
          key={s.key}
          aria-current={i === index ? "step" : undefined}
          className={cn(
            "flex flex-1 items-center gap-3 rounded-md border px-5 py-3 text-body",
            i === index ? "border-action bg-surface font-semibold text-ink shadow-[0_10px_24px_-16px_rgba(232,99,43,0.9)]" : "border-line text-ink-tertiary",
          )}
        >
          <span className={cn("grid size-8 place-items-center rounded-full font-mono text-small", i <= index ? "bg-action text-on-action" : "bg-sunken")}>{i + 1}</span>
          {s.label}
        </li>
      ))}
    </ol>
  );
}

export function Catalogue({ onPick, emptyText = "Dazu haben wir nichts gefunden. Frag uns gern direkt am Stand." }: { onPick: (variantId: string) => void; emptyText?: string }) {
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<StoreProductCardOut | null>(null);
  const q = search.trim();
  const products = useQuery({
    queryKey: ["kiosk-products", q],
    queryFn: () => listStoreProducts({ q: q || null, limit: 48 }),
    placeholderData: (previous) => previous,
  });
  return (
    <section aria-label="Modelle">
      <Input
        type="search"
        value={search}
        onChange={(event) => setSearch(event.target.value)}
        placeholder="Modell suchen, z. B. EDK 6 oder Wartburg"
        className="h-16 rounded-md px-6 text-lg"
        aria-label="Modell suchen"
      />
      <ul className="mt-6 grid grid-cols-2 gap-5 md:grid-cols-3">
        {products.data?.items.map((product) => (
          <li key={product.slug}>
            <button type="button" onClick={() => setOpen(product)} className={cn(RAISED, PRESS, "group flex h-full w-full flex-col overflow-hidden text-left")}>
              <span className="relative block aspect-square bg-stage [perspective:600px]">
                {product.image ? (
                  <span className="absolute inset-3 block transition-transform duration-300 group-active:[transform:rotateX(6deg)_scale(0.98)]">
                    <ResponsivePicture image={product.image} alt="" sizes="(min-width: 768px) 20vw, 40vw" />
                  </span>
                ) : null}
              </span>
              <span className="flex flex-1 flex-col gap-1 p-4">
                <span className="text-body-lg font-semibold leading-snug hyphens-auto [overflow-wrap:anywhere]" lang="de">{product.name}</span>
                <span className="mt-auto text-body text-ink-secondary tabular-nums">
                  {product.price_from_cents !== null ? `${product.price_varies ? "ab " : ""}${formatPrice(product.price_from_cents)}` : ""}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {products.data && products.data.items.length === 0 ? (
        <p className="mt-10 text-body-lg text-ink-secondary">{emptyText}</p>
      ) : null}
      <VariantPicker
        product={open}
        onClose={() => setOpen(null)}
        onPick={(variantId) => {
          onPick(variantId);
          setOpen(null);
        }}
      />
    </section>
  );
}

function VariantPicker({ product, onClose, onPick }: { product: StoreProductCardOut | null; onClose: () => void; onPick: (variantId: string) => void }) {
  const productQuery = useQuery({
    queryKey: ["kiosk-product", product?.slug],
    queryFn: () => getStoreProduct(product?.slug ?? ""),
    enabled: product !== null,
  });
  const finishes = new Map((productQuery.data?.finishes ?? []).map((f) => [f.code, f.name]));
  return (
    <Dialog open={product !== null} onOpenChange={(next) => (next ? null : onClose())}>
      <DialogContent className="max-w-2xl">
        <DialogTitle className="text-heading">{product?.name}</DialogTitle>
        <DialogDescription>Wähle Maßstab und Ausführung. Du kannst danach noch die Menge ändern.</DialogDescription>
        <div className="mt-6 max-h-[60dvh] space-y-6 overflow-y-auto">
          {productQuery.isPending ? <p className="text-ink-secondary">Einen Moment …</p> : null}
          {productQuery.data?.scales.map((scale) => (
            <div key={scale.code}>
              <p className="label-caps text-ink-tertiary">
                {scale.name} · {scale.ratio}
              </p>
              <ul className="mt-3 grid gap-3 sm:grid-cols-2">
                {scale.variants.map((variant) => (
                  <li key={variant.id}>
                    <button
                      type="button"
                      onClick={() => onPick(variant.id)}
                      className={cn(RAISED, PRESS, "flex min-h-16 w-full items-center justify-between gap-4 px-5 py-4 text-left hover:border-action")}
                    >
                      <span className="font-medium">{finishLabel(finishes.get(variant.finish_code) ?? variant.finish_code, variant.color)}</span>
                      <span className="tabular-nums">{formatPrice(variant.price_cents)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </DialogContent>
    </Dialog>
  );
}

export function Basket({
  quote,
  onQuantity,
  action,
  title = "Deine Auswahl",
  emptyText = "Noch leer. Tippe auf ein Modell, um es hinzuzufügen.",
}: {
  title?: string;
  emptyText?: string;
  quote: CartOut | undefined;
  onQuantity?: (variantId: string, quantity: number) => void;
  action?: ReactNode;
}) {
  const lines = quote?.lines ?? [];
  return (
    <aside className={cn(RAISED, "flex h-fit flex-col p-6 lg:sticky lg:top-6")} aria-label={title}>
      <h2 className="label-caps text-ink-tertiary">{title}</h2>
      {lines.length === 0 ? (
        <p className="mt-4 text-body text-ink-secondary">{emptyText}</p>
      ) : (
        <ul className="mt-4 divide-y divide-line">
          {lines.map((line) => (
            <li key={line.variant_id} className="py-4">
              <p className="font-medium leading-snug">{line.product_name}</p>
              <p className="text-small text-ink-secondary">
                {line.scale_name} · {finishLabel(line.finish_name, line.color)}
              </p>
              {line.availability === "made_to_order" && line.lead_time_min_weeks ? (
                <p className="text-small text-ink-tertiary">
                  Wird für dich gefertigt, {line.lead_time_min_weeks}–{line.lead_time_max_weeks} Wochen
                </p>
              ) : null}
              {!line.available ? <p className="text-small text-danger">Gerade nicht bestellbar</p> : null}
              <div className="mt-3 flex items-center justify-between gap-4">
                {onQuantity ? (
                  <span className="flex items-center gap-2">
                    <StepButton label={`Eins weniger: ${line.product_name}`} onClick={() => onQuantity(line.variant_id, line.quantity - 1)}>
                      −
                    </StepButton>
                    <span className="w-8 text-center text-body-lg tabular-nums" aria-live="polite">
                      {line.quantity}
                    </span>
                    <StepButton label={`Eins mehr: ${line.product_name}`} onClick={() => onQuantity(line.variant_id, Math.min(99, line.quantity + 1))}>
                      +
                    </StepButton>
                  </span>
                ) : (
                  <span className="text-ink-secondary tabular-nums">{line.quantity} ×</span>
                )}
                <span className="font-medium tabular-nums">{formatPrice(line.line_total_cents)}</span>
              </div>
            </li>
          ))}
        </ul>
      )}
      {quote && lines.length > 0 ? (
        <dl className="mt-2 space-y-1 border-t border-line pt-4 text-body">
          <div className="flex justify-between">
            <dt className="text-ink-secondary">Versand ({quote.shipping_country.name})</dt>
            <dd className="tabular-nums">{quote.totals.shipping_cents === 0 ? "kostenlos" : formatPrice(quote.totals.shipping_cents)}</dd>
          </div>
          <div className="flex justify-between text-body-lg font-semibold">
            <dt>Gesamt</dt>
            <dd className="tabular-nums">{formatPrice(quote.totals.total_cents)}</dd>
          </div>
          <p className="text-small text-ink-tertiary">inkl. {formatPrice(quote.totals.tax_cents)} MwSt.</p>
        </dl>
      ) : null}
      {action ? <div className="mt-6">{action}</div> : null}
    </aside>
  );
}

function StepButton({ label, onClick, children }: { label: string; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-label={label} onClick={onClick} className={cn(PRESS, "grid size-12 place-items-center rounded-full border border-line-control bg-surface text-heading leading-none hover:border-ink")}>
      {children}
    </button>
  );
}

export const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function DetailsForm({
  details,
  countries,
  onChange,
  onBack,
  onNext,
}: {
  details: Details;
  countries: CartOut["countries"];
  onChange: (details: Details) => void;
  onBack: () => void;
  onNext: () => void;
}) {
  const [checked, setChecked] = useState(false);
  const problems = {
    recipient: details.recipient.trim() ? null : "Bitte gib deinen Namen ein.",
    email: EMAIL_PATTERN.test(details.email.trim()) ? null : "Bitte gib eine gültige E-Mail-Adresse ein.",
    street: details.street.trim() ? null : "Bitte gib Straße und Hausnummer ein.",
    postal_code: details.postal_code.trim() ? null : "Bitte gib die Postleitzahl ein.",
    city: details.city.trim() ? null : "Bitte gib den Ort ein.",
  };
  const valid = Object.values(problems).every((p) => p === null);
  const field = (key: keyof typeof problems, label: string, props: { type?: string; autoComplete?: string; inputMode?: "email" | "numeric" | "text" } = {}) => (
    <label className="block">
      <span className="text-body font-medium">{label}</span>
      <Input
        {...props}
        value={details[key]}
        onChange={(event) => onChange({ ...details, [key]: event.target.value })}
        aria-invalid={checked && problems[key] !== null ? true : undefined}
        className="mt-2 h-16 rounded-md px-5 text-lg"
      />
      {checked && problems[key] ? <span className="mt-1 block text-small text-danger">{problems[key]}</span> : null}
    </label>
  );
  return (
    <form
      className="mx-auto w-full max-w-3xl flex-1 px-8 pb-10"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setChecked(true);
        if (valid) {
          onNext();
        }
      }}
    >
      <h2 className="text-heading">Wohin dürfen wir dein Paket schicken?</h2>
      <p className="mt-2 text-body-lg text-ink-secondary">Die Bestätigung und alle Nachrichten zur Bestellung bekommst du per E-Mail.</p>
      <div className={cn(RAISED, "mt-8 grid gap-6 p-8 sm:grid-cols-6")}>
        <div className="sm:col-span-6">{field("recipient", "Vor- und Nachname", { autoComplete: "off" })}</div>
        <div className="sm:col-span-6">{field("email", "E-Mail-Adresse", { type: "email", inputMode: "email", autoComplete: "off" })}</div>
        <div className="sm:col-span-6">{field("street", "Straße und Hausnummer", { autoComplete: "off" })}</div>
        <div className="sm:col-span-2">{field("postal_code", "PLZ", { inputMode: "numeric", autoComplete: "off" })}</div>
        <div className="sm:col-span-4">{field("city", "Ort", { autoComplete: "off" })}</div>
        <label className="block sm:col-span-6">
          <span className="text-body font-medium">Land</span>
          <Select
            value={details.country_code}
            onChange={(event) => onChange({ ...details, country_code: event.target.value })}
            className="mt-2 h-16 rounded-md px-5 text-lg"
          >
            {countries.map((country) => (
              <option key={country.code} value={country.code}>
                {country.name}
              </option>
            ))}
          </Select>
        </label>
      </div>
      <div className="mt-8 flex flex-wrap gap-4">
        <Button type="button" variant="secondary" className="h-16 px-8 text-lg" onClick={onBack}>
          Zurück
        </Button>
        <Button type="submit" className="h-16 flex-1 px-8 text-lg">
          Weiter zur Bezahlung
        </Button>
      </div>
    </form>
  );
}

export function PayChoice({ selected, onSelect, title, text }: { selected: boolean; onSelect: () => void; title: string; text: string }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      onClick={onSelect}
      className={cn(
        RAISED,
        PRESS,
        "flex min-h-36 flex-col gap-2 p-6 text-left",
        selected ? "border-2 border-action shadow-[0_18px_36px_-18px_rgba(232,99,43,0.7)]" : "hover:border-ink-secondary",
      )}
    >
      <span className="flex items-center gap-3 text-body-lg font-semibold">
        <span className={cn("grid size-6 place-items-center rounded-full border-2", selected ? "border-action" : "border-line-control")}>
          {selected ? <span className="size-3 rounded-full bg-action" /> : null}
        </span>
        {title}
      </span>
      <span className="text-body text-ink-secondary">{text}</span>
    </button>
  );
}

function ThankYou({ placed, onNext }: { placed: KioskOrderOut; onNext: () => void }) {
  const atStand = placed.payment === "stand";
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center px-8 py-12">
      <div className={cn(RAISED, "p-10")}>
        <p className="label-caps text-ink-tertiary">Vielen Dank!</p>
        <h1 className="mt-3 text-title">Deine Bestellung ist bei uns.</h1>
        <p className="mt-6 text-body-lg text-ink-secondary">Deine Bestellnummer</p>
        <p className="mt-1 font-mono text-display tracking-tight">{placed.number}</p>
        <p className="mt-6 text-body-lg">
          {atStand
            ? `Bitte bezahle jetzt ${formatPrice(placed.totals.total_cents)} bei uns am Stand und nenne die Bestellnummer.`
            : `Die Bankdaten für ${formatPrice(placed.totals.total_cents)} schicken wir dir an ${placed.email}.`}
        </p>
        <p className="mt-2 text-body text-ink-secondary">Eine Bestätigung kommt per E-Mail an {placed.email}.</p>
      </div>
      <Button type="button" className="mt-8 h-16 self-start px-10 text-lg" onClick={onNext}>
        Neue Bestellung
      </Button>
    </div>
  );
}

function WishForm({ onBack, onSent }: { onBack: () => void; onSent: () => void }) {
  const [wish, setWish] = useState({ text: "", name: "", email: "", phone: "" });
  const [checked, setChecked] = useState(false);
  const send = useMutation<unknown, ApiProblem>({
    mutationFn: () => placeKioskWish({ text: wish.text.trim(), name: wish.name.trim(), email: wish.email.trim(), phone: wish.phone.trim() }),
    onSuccess: onSent,
  });
  const problems = {
    text: wish.text.trim() ? null : "Bitte beschreib dein Wunschmodell.",
    name: wish.name.trim() ? null : "Bitte gib deinen Namen ein.",
    email: EMAIL_PATTERN.test(wish.email.trim()) ? null : "Bitte gib eine gültige E-Mail-Adresse ein.",
  };
  const valid = Object.values(problems).every((p) => p === null);
  const input = (key: "name" | "email" | "phone", label: string, props: { type?: string; inputMode?: "email" | "tel" } = {}) => (
    <label className="block">
      <span className="text-body font-medium">{label}</span>
      <Input
        {...props}
        autoComplete="off"
        value={wish[key]}
        onChange={(event) => setWish({ ...wish, [key]: event.target.value })}
        aria-invalid={checked && key !== "phone" && problems[key] !== null ? true : undefined}
        className="mt-2 h-16 rounded-md px-5 text-lg"
      />
      {checked && key !== "phone" && problems[key] ? <span className="mt-1 block text-small text-danger">{problems[key]}</span> : null}
    </label>
  );
  return (
    <form
      className="mx-auto w-full max-w-3xl flex-1 px-8 py-8"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        setChecked(true);
        if (valid) {
          send.mutate();
        }
      }}
    >
      <p className="label-caps text-ink-tertiary">Sonderwunsch</p>
      <h2 className="mt-3 text-heading">Welches Modell wünschst du dir?</h2>
      <p className="mt-2 text-body-lg text-ink-secondary">
        Fahrzeug, Maßstab, Farbe, Bausatz oder fertig: Je genauer, desto besser. Wir prüfen, ob wir es drucken können, und melden uns mit einem Angebot.
      </p>
      <div className={cn(RAISED, "mt-8 grid gap-6 p-8 sm:grid-cols-2")}>
        <label className="block sm:col-span-2">
          <span className="text-body font-medium">Dein Wunsch</span>
          <textarea
            value={wish.text}
            onChange={(event) => setWish({ ...wish, text: event.target.value })}
            rows={5}
            maxLength={2000}
            placeholder="z. B. Kraz 255 als Kipper in TT, fertig lackiert in Blau"
            aria-invalid={checked && problems.text !== null ? true : undefined}
            className="mt-2 block w-full rounded-md border border-line-control bg-surface px-5 py-4 text-lg text-ink placeholder:text-ink-tertiary aria-invalid:border-danger"
          />
          {checked && problems.text ? <span className="mt-1 block text-small text-danger">{problems.text}</span> : null}
        </label>
        <div className="sm:col-span-2">{input("name", "Vor- und Nachname")}</div>
        {input("email", "E-Mail-Adresse", { type: "email", inputMode: "email" })}
        {input("phone", "Telefon (freiwillig)", { type: "tel", inputMode: "tel" })}
      </div>
      {send.isError ? (
        <p role="alert" className="mt-6 rounded-md border border-danger bg-danger-subtle px-5 py-4 text-body text-ink">
          {errorMessage(send.error)}
        </p>
      ) : null}
      <div className="mt-8 flex flex-wrap gap-4">
        <Button type="button" variant="secondary" className="h-16 px-8 text-lg" onClick={onBack}>
          Zurück
        </Button>
        <Button type="submit" className="h-16 flex-1 px-8 text-lg" disabled={send.isPending} aria-busy={send.isPending || undefined}>
          {send.isPending ? "Wird gesendet …" : "Wunsch abschicken"}
        </Button>
      </div>
    </form>
  );
}

function WishThanks({ onNext }: { onNext: () => void }) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center px-8 py-12">
      <div className={cn(RAISED, "p-10")}>
        <p className="label-caps text-ink-tertiary">Vielen Dank!</p>
        <h1 className="mt-3 text-title">Dein Wunsch ist bei uns.</h1>
        <p className="mt-6 text-body-lg text-ink-secondary">
          Wir schauen ihn uns nach der Messe in Ruhe an und melden uns per E-Mail bei dir. Bestellt ist damit noch nichts.
        </p>
      </div>
      <Button type="button" className="mt-8 h-16 self-start px-10 text-lg" onClick={onNext}>
        Fertig
      </Button>
    </div>
  );
}
