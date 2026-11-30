import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { ProjectsManager } from "@/components/admin/site/projects-manager";

export const metadata: Metadata = { title: "Projekte" };

export default function AdminProjectsPage() {
  return (
    <AdminShell>
      <>
        <p className="label-caps text-ink-tertiary">Auftritt</p>
        <h1 className="mt-4 mb-8 text-heading sm:text-title">Projekte</h1>
        <ProjectsManager />
      </>
    </AdminShell>
  );
}
