import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { ModelWizard } from "@/components/admin/catalog/model-wizard";

export const metadata: Metadata = { title: "Neues Decal" };

/** A new decal: the model wizard with category "Decals" and finish "Decal" chosen. */
export default function AdminNewDecalPage() {
  return (
    <AdminShell>
      <ModelWizard decal />
    </AdminShell>
  );
}
