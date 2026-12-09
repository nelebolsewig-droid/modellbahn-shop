import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { PhoneOrder } from "@/components/admin/sales/phone-order";

export const metadata: Metadata = { title: "Bestellung aufnehmen" };

export default function AdminPhoneOrderPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Telefon · WhatsApp</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Bestellung aufnehmen</h1>
        <PhoneOrder />
      </>
    </AdminShell>
  );
}
