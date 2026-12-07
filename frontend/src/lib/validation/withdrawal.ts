import { z } from "zod";
import { m } from "@/lib/i18n/locale";

/*
 * Client-side mirror of the withdrawal function's input rules (backend: sales/domain/
 * withdrawals.py and api/schemas.py). The backend stays authoritative.
 */

const codePoints = (value: string): number => Array.from(value).length;

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export const withdrawalSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, m("Bitte gib deinen Namen ein."))
    .refine((value) => codePoints(value) <= 200, { error: m("Der Name darf höchstens 200 Zeichen lang sein.") }),
  order_number: z
    .string()
    .trim()
    .min(1, m("Bitte gib die Bestellnummer ein, z. B. MB-2026-00042."))
    .refine((value) => codePoints(value) <= 40, { error: m("Die Bestellnummer darf höchstens 40 Zeichen lang sein.") }),
  email: z.string().trim().regex(EMAIL, m("Bitte gib eine gültige E-Mail-Adresse ein.")),
  scope: z
    .string()
    .refine((value) => codePoints(value.trim()) <= 1000, {
      error: m("Bitte fasse dich kürzer (höchstens 1000 Zeichen)."),
    }),
});

export type WithdrawalValues = z.infer<typeof withdrawalSchema>;
