import type { StaffRole } from "@/lib/api/generated/model";

/** German names of the staff roles (see the role column of identity.accounts). */
export const STAFF_ROLE_LABELS = {
  owner: "Inhaber",
  staff: "Mitarbeiter",
  packer: "Packer",
  partner: "Partner",
} as const satisfies Record<StaffRole, string>;

/**
 * Owner and staff run the shop: catalogue, fairs, eBay and the settings. Packers scan,
 * pick and ship. The backend checks every request itself; this only keeps the Stellwerk
 * from offering what a role cannot use.
 */
/** The partners' profit share is for the owners alone (ADR 0063). */
export const OWNER_ROLES: ReadonlySet<StaffRole> = new Set(["owner"]);

export const OFFICE_ROLES: ReadonlySet<StaffRole> = new Set(["owner", "staff"]);

/**
 * A partner workshop keeps drafts of its own models in the Stellwerk; publishing,
 * archiving and everything else stays with the shop (ADR 0055).
 */
export const CATALOG_ROLES: ReadonlySet<StaffRole> = new Set(["owner", "staff", "partner"]);
