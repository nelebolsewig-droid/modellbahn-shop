import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { KioskStart } from "@/components/admin/sales/kiosk-start";
import { KioskWishes } from "@/components/admin/sales/kiosk-wishes";

export const metadata: Metadata = { title: "Messe-iPad" };

export default function AdminKioskPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Messe</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Messe-iPad</h1>
        <KioskStart />
        <div className="mt-6">
          <KioskWishes />
        </div>
      </>
    </AdminShell>
  );
}
