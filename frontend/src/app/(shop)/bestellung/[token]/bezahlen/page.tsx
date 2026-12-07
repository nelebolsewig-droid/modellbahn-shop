import type { Metadata } from "next";

import { PaymentView } from "@/components/shop/payment-view";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Bezahlen"),
    robots: { index: false, follow: false },
    referrer: "no-referrer",
  };
}

export default async function PaymentPage({ params }: PageProps<"/bestellung/[token]/bezahlen">) {
  const { token } = await params;
  return (
    <div className="mx-auto max-w-3xl px-5 py-12 sm:px-8 lg:py-20">
      <PaymentView token={token} />
    </div>
  );
}
