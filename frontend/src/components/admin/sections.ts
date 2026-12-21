import type { Route } from "next";

import type { StaffRole } from "@/lib/api/generated/model";
import { CATALOG_ROLES, OFFICE_ROLES, OWNER_ROLES } from "@/lib/staff";

const EVERYONE: ReadonlySet<StaffRole> = new Set(["owner", "staff", "packer"]);

/** The places of the Stellwerk that the navigation leads to. */
export type SectionKey =
  | "models"
  | "decals"
  | "orders"
  | "sales"
  | "profitShare"
  | "scan"
  | "stock"
  | "overview"
  | "manufacturing"
  | "fairs"
  | "kiosk"
  | "phoneOrder"
  | "wishes"
  | "projects"
  | "help"
  | "newsletter"
  | "ebay"
  | "settings";

export type Section = { key: SectionKey; href: Route; label: string };

const SECTIONS = {
  models: { href: "/admin/modelle", label: "Modelle", roles: CATALOG_ROLES },
  decals: { href: "/admin/decals", label: "Decals", roles: OFFICE_ROLES },
  orders: {
    href: "/admin/bestellungen",
    label: "Bestellungen",
    roles: EVERYONE,
  },
  sales: { href: "/admin/verkaeufe", label: "Verkäufe", roles: OFFICE_ROLES },
  profitShare: { href: "/admin/gewinnanteil", label: "Gewinnanteil", roles: OWNER_ROLES },
  scan: { href: "/admin/scanner", label: "Scannen", roles: EVERYONE },
  stock: { href: "/admin/lager", label: "Lager", roles: EVERYONE },
  overview: { href: "/admin", label: "Heute", roles: EVERYONE },
  manufacturing: {
    href: "/admin/fertigung",
    label: "Fertigung",
    roles: EVERYONE,
  },
  fairs: { href: "/admin/messen", label: "Messen", roles: OFFICE_ROLES },
  kiosk: {
    href: "/admin/messe-ipad",
    label: "Messe-iPad",
    roles: OFFICE_ROLES,
  },
  phoneOrder: {
    href: "/admin/bestellung-aufnehmen",
    label: "Bestellung aufnehmen",
    roles: OFFICE_ROLES,
  },
  wishes: {
    href: "/admin/sonderwuensche",
    label: "Sonderwünsche",
    roles: OFFICE_ROLES,
  },
  projects: { href: "/admin/projekte", label: "Projekte", roles: OFFICE_ROLES },
  help: {
    href: "/admin/hilfestellung",
    label: "Hilfestellung",
    roles: OFFICE_ROLES,
  },
  newsletter: {
    href: "/admin/newsletter",
    label: "Newsletter",
    roles: OFFICE_ROLES,
  },
  ebay: { href: "/admin/ebay", label: "eBay", roles: OFFICE_ROLES },
  settings: {
    href: "/admin/einstellungen",
    label: "Einstellungen",
    roles: OFFICE_ROLES,
  },
} as const satisfies Record<
  SectionKey,
  { href: Route; label: string; roles: ReadonlySet<StaffRole> }
>;

/**
 * The rail on a desk (ADR 0030): Heute first, then the day's work, the rest after it.
 * Scannen is the large button at the rail's foot.
 */
const RAIL_KEYS: readonly SectionKey[] = [
  "overview",
  "orders",
  "phoneOrder",
  "wishes",
  "sales",
  "profitShare",
  "models",
  "decals",
  "stock",
  "manufacturing",
  "fairs",
  "kiosk",
  "projects",
  "help",
  "newsletter",
  "ebay",
  "settings",
];

/** The phone's bottom bar: the day's work, Scannen in the middle; the rest is behind "Mehr". */
const BAR_KEYS: readonly SectionKey[] = ["models", "orders", "scan", "stock"];
const MORE_KEYS: readonly SectionKey[] = [
  "overview",
  "phoneOrder",
  "wishes",
  "decals",
  "sales",
  "profitShare",
  "manufacturing",
  "fairs",
  "kiosk",
  "projects",
  "help",
  "newsletter",
  "ebay",
  "settings",
];

/** Pages that live under another entry's address but belong to the settings. */
const SETTINGS_PATHS = ["/admin/einstellungen"];

export function mayOpen(role: StaffRole, key: SectionKey): boolean {
  return SECTIONS[key].roles.has(role);
}

export function section(key: SectionKey): Section {
  const { href, label } = SECTIONS[key];
  return { key, href, label };
}

function sectionsFor(role: StaffRole, keys: readonly SectionKey[]): Section[] {
  return keys.filter((key) => mayOpen(role, key)).map(section);
}

export function railSections(role: StaffRole): Section[] {
  return sectionsFor(role, RAIL_KEYS);
}

export function barSections(role: StaffRole): Section[] {
  return sectionsFor(role, BAR_KEYS);
}

export function moreSections(role: StaffRole): Section[] {
  return sectionsFor(role, MORE_KEYS);
}

function within(pathname: string, prefix: string): boolean {
  return pathname === prefix || pathname.startsWith(`${prefix}/`);
}

/** The entry a page belongs to, for highlighting it; null for pages outside the navigation. */
export function activeSection(pathname: string): SectionKey | null {
  if (pathname === "/admin") {
    return "overview";
  }
  if (SETTINGS_PATHS.some((prefix) => within(pathname, prefix))) {
    return "settings";
  }
  const match = (Object.keys(SECTIONS) as SectionKey[]).find(
    (key) => key !== "overview" && within(pathname, SECTIONS[key].href),
  );
  return match ?? null;
}
