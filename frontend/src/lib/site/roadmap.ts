/*
 * "Projekte": models the workshop is working on, as the shop shows them on /projekte.
 * The staff keep them in the Stellwerk (/admin/projekte); the stations are fixed here.
 */

import type { ProjectStage } from "@/lib/api/generated/model";

export type RoadmapStage = ProjectStage;

export const ROADMAP_STAGES: readonly {
  code: RoadmapStage;
  label: string;
  text: string;
}[] = [
  {
    code: "idee",
    label: "Idee",
    text: "Vorbild gewählt, Unterlagen werden gesammelt",
  },
  {
    code: "konstruktion",
    label: "In Konstruktion",
    text: "Das Modell entsteht am Rechner",
  },
  {
    code: "probedruck",
    label: "Probedruck",
    text: "Erste Teile aus dem Drucker, Feinschliff",
  },
  { code: "bald", label: "Bald im Shop", text: "Fotos und Preise folgen" },
];
