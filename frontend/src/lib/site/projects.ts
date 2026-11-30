import type { ProjectListOut, ProjectOut } from "@/lib/api/generated/model";
import { fetchStore } from "@/lib/api/server";

/** The projects, the most advanced first; empty while the API is unreachable. Server only. */
export async function loadProjects(): Promise<ProjectOut[]> {
  try {
    return (await fetchStore<ProjectListOut>("/projects"))?.items ?? [];
  } catch {
    return [];
  }
}
