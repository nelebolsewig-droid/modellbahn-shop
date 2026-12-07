"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { FormError } from "@/components/forms/form-error";
import { Panel } from "@/components/admin/panel";
import { Button } from "@/components/ui/button";
import { startKiosk } from "@/lib/api/generated/admin-kiosk/admin-kiosk";
import { staffLogout } from "@/lib/api/generated/admin-auth/admin-auth";
import type { ApiProblem } from "@/lib/api/problem";
import { errorMessage } from "@/lib/i18n/problems";

/**
 * Turns this device into the fair's iPad (ADR 0057): the kiosk cookie is set, then the staff
 * member is logged out here, so the customer holding it reaches the order form only.
 */
export function KioskStart() {
  const router = useRouter();
  const start = useMutation<unknown, ApiProblem>({
    mutationFn: async () => {
      await startKiosk();
      await staffLogout();
    },
    onSuccess() {
      router.replace("/messe-bestellung");
    },
  });
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)]">
      <Panel title="So geht’s">
        <ol className="list-decimal space-y-3 pl-5 text-small text-ink-secondary">
          <li>Dieses Stellwerk auf dem iPad öffnen, das am Stand ausliegt, und hier auf „Messe-iPad starten“ tippen.</li>
          <li>Das iPad zeigt nur noch die Messe-Bestellung: Kunden wählen Modelle, tragen Name, E-Mail und Adresse ein und bestellen.</li>
          <li>Bezahlt wird am Stand (SumUp-Kartenleser oder bar) oder per Überweisung. Die Bestellung erscheint sofort unter „Bestellungen“ mit dem Zeichen „Messe“.</li>
          <li>Nach dem Kassieren in der Bestellung auf „Am Stand bezahlt“ tippen; dann geht sie wie gewohnt in die Fertigung.</li>
          <li>Gibt es ein Modell nicht im Shop, tippt der Kunde auf „Sonderwunsch“. Die Wünsche stehen unten auf dieser Seite.</li>
          <li>Abends „Beenden“ oben rechts auf dem iPad, spätestens nach 16 Stunden sperrt es sich selbst.</li>
        </ol>
        <p className="mt-5 text-small text-ink-tertiary">
          Tipp: Mit „Geführter Zugriff“ (iPad-Einstellungen › Bedienungshilfen) bleibt Safari vorne und Kunden können die App nicht wechseln.
        </p>
      </Panel>
      <Panel title="Dieses Gerät">
        <p className="text-small text-ink-secondary">
          Du wirst auf diesem Gerät abgemeldet. Zum Zurückholen meldest du dich einfach wieder an.
        </p>
        <FormError message={start.isError ? errorMessage(start.error) : undefined} className="mt-4" />
        <Button
          type="button"
          className="mt-5 w-full"
          onClick={() => start.mutate()}
          disabled={start.isPending}
          aria-busy={start.isPending || undefined}
        >
          {start.isPending ? "Wird gestartet …" : "Messe-iPad starten"}
        </Button>
      </Panel>
    </div>
  );
}
