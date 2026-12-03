import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { HelpTopicsManager } from "@/components/admin/site/help-topics-manager";

export const metadata: Metadata = { title: "Hilfestellung" };

export default function AdminHelpTopicsPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Auftritt</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Hilfestellung</h1>
        <HelpTopicsManager />
      </>
    </AdminShell>
  );
}
