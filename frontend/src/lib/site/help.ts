import type { HelpTopicListOut, HelpTopicOut } from "@/lib/api/generated/model";
import { fetchStore } from "@/lib/api/server";

/** The published help topics, the oldest first; empty while the API is unreachable. Server only. */
export async function loadHelpTopics(): Promise<HelpTopicOut[]> {
  try {
    return (await fetchStore<HelpTopicListOut>("/help-topics"))?.items ?? [];
  } catch {
    return [];
  }
}

/** One published help topic; null if there is none (or the address is no id). Server only. */
export async function loadHelpTopic(id: string): Promise<HelpTopicOut | null> {
  if (!/^[0-9a-f-]{36}$/i.test(id)) {
    return null;
  }
  return fetchStore<HelpTopicOut>(`/help-topics/${id}`);
}

/** The text as paragraphs: a blank line starts a new one. */
export function paragraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
}
