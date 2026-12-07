"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { useCustomerSession } from "@/lib/session/customer";
import { useT } from "@/lib/i18n/client";

/** "Anmelden" or "Mein Konto", depending on what the API says about the session. */
export function AccountLink() {
  const t = useT();
  const session = useCustomerSession();

  if (session.status === "loading") {
    // Keeps the header from jumping when the answer arrives.
    return <span className="inline-block h-9 w-24 sm:w-32" aria-hidden="true" />;
  }
  if (session.status === "authenticated") {
    return (
      <Button asChild variant="secondary" size="sm" className="max-sm:px-3">
        <Link href="/konto">{t("Mein Konto")}</Link>
      </Button>
    );
  }
  return (
    <Button asChild variant="secondary" size="sm" className="max-sm:px-3">
      <Link href="/konto/anmelden">{t("Anmelden")}</Link>
    </Button>
  );
}
