import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { KioskWishes } from "@/components/admin/sales/kiosk-wishes";
import { WishNote } from "@/components/admin/sales/wish-note";

export const metadata: Metadata = { title: "Sonderwünsche" };

export default function AdminWishesPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Messe · Shop · Telefon</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Sonderwünsche</h1>
        <KioskWishes />
        <div className="mt-6">
          <WishNote />
        </div>
      </>
    </AdminShell>
  );
}
