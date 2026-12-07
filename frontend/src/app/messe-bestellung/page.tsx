import type { Metadata } from "next";

import { KioskOrder } from "@/components/kiosk/kiosk-order";

export const metadata: Metadata = {
  title: "Messe-Bestellung",
  robots: { index: false, follow: false },
};

/** The fair's iPad (ADR 0058): customers order here themselves; nothing else is reachable. */
export default function FairOrderPage() {
  return <KioskOrder />;
}
