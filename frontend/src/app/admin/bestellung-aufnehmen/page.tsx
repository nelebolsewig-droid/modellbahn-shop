import type { Metadata } from "next";
import Link from "next/link";

import { AdminShell } from "@/components/admin/admin-shell";
import { PhoneOrder } from "@/components/admin/sales/phone-order";

export const metadata: Metadata = { title: "Bestellung aufnehmen" };

export default function AdminPhoneOrderPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Telefon · WhatsApp</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">
          Bestellung aufnehmen
        </h1>
        <PhoneOrder />
        <p className="mt-6 text-small text-ink-secondary">
          Modell nicht im Shop?{" "}
          <Link
            href="/admin/sonderwuensche"
            className="text-accent underline-offset-2 hover:underline"
          >
            Sonderwunsch notieren
          </Link>
        </p>
      </>
    </AdminShell>
  );
}
