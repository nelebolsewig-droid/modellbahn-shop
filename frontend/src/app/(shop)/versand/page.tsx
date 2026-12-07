import type { Metadata } from "next";

import { ShippingRates } from "@/components/shop/shipping-rates";
import { WarrantyNotice } from "@/components/shop/warranty-notice";
import { PageHeading } from "@/components/site/page-heading";
import { getT } from "@/lib/i18n/server";
import { m } from "@/lib/i18n/locale";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Versand und Lieferung"),
  };
}

const TIMES = [
  {
    term: m("Vorrätige Modelle"),
    details: m("Wir verschicken sie in der Regel 1–3 Werktage, nachdem deine Zahlung eingegangen ist."),
  },
  {
    term: m("Auf Wunsch gefertigt"),
    details:
      m("Ist ein Modell nicht in der gewünschten Menge vorrätig, fertigen wir die fehlenden Stücke für dich. Wie viele sofort lieferbar sind und wie lange die übrigen dauern, steht am Artikel und vor dem Kauf im Warenkorb. Wir schicken alles zusammen in einem Paket."),
  },
  {
    term: m("Vorbestellung"),
    details:
      m("Neuheiten, die noch in Druck gehen oder lange im Zusammenbau sind, kannst du vorbestellen. Am Artikel steht, ab wann sie voraussichtlich lieferbar sind. Du bezahlst wie gewohnt bei der Bestellung, wir schicken sie, sobald sie fertig sind."),
  },
  {
    term: m("Unterwegs"),
    details: m("Innerhalb Deutschlands ist dein Paket meist 2–5 Werktage unterwegs, in die übrigen EU-Länder etwas länger."),
  },
] as const;

export default async function ShippingPage() {
  const t = await getT();
  return (
    <div className="mx-auto max-w-6xl px-5 py-12 sm:px-8 lg:py-20">
      <PageHeading caption={t("Service")} title={t("Versand und Lieferung")}>
        <p>
          {t("Wir liefern innerhalb Deutschlands und in alle Länder der Europäischen Union. Die Versandkosten kommen einmal pro Bestellung dazu; alle Preise enthalten die gesetzliche Mehrwertsteuer.")}
        </p>
      </PageHeading>
      <div className="mt-10">
        <ShippingRates />
      </div>
      <section aria-labelledby="lieferzeit" className="mt-16 max-w-3xl">
        <h2 id="lieferzeit" className="text-heading">
          {t("Wann dein Paket kommt")}
        </h2>
        <dl className="mt-6 divide-y divide-line border-y border-line">
          {TIMES.map((time) => (
            <div key={t(time.term)} className="grid gap-2 py-5 sm:grid-cols-[14rem_minmax(0,1fr)] sm:gap-8">
              <dt className="font-medium">{t(time.term)}</dt>
              <dd className="text-ink-secondary">{t(time.details)}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section aria-labelledby="gewaehrleistung" className="mt-16 max-w-3xl">
        <h2 id="gewaehrleistung" className="text-heading">
          {t("Gesetzliche Gewährleistung")}
        </h2>
        <p className="mt-4 text-ink-secondary">
          {t("Für alle unsere Modelle gilt die gesetzliche Gewährleistung von mindestens zwei Jahren. Was das heißt, erklärt der Hinweis der Europäischen Union:")}
        </p>
        <WarrantyNotice className="mt-6 max-w-xl" />
      </section>
    </div>
  );
}
