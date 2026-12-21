import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { ProfitShareDesk } from "@/components/admin/profit-share/profit-share-desk";

export const metadata: Metadata = { title: "Gewinnanteil" };

export default function AdminProfitSharePage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Nur für Inhaber</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Gewinnanteil</h1>
        <ProfitShareDesk />
      </>
    </AdminShell>
  );
}
