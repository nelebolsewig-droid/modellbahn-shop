"use client";

import { useState } from "react";

import { ResultPanel } from "@/components/forms/result-panel";
import { Button } from "@/components/ui/button";
import { TextLink } from "@/components/ui/text-link";
import {
  useConfirmNewsletter,
  useUnsubscribeNewsletter,
} from "@/lib/api/generated/store-newsletter/store-newsletter";
import { errorMessage } from "@/lib/i18n/problems";
import { useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";

type Action = "confirm" | "unsubscribe";

const TEXT = {
  confirm: {
    explanation: m("Ein Klick noch, dann bekommst du einmal im Monat die neuen Modelle aus der Werkstatt."),
    button: m("Newsletter bestätigen"),
    pending: m("Wird bestätigt …"),
    doneTitle: m("Du bist dabei"),
    done: m("Ab jetzt erfährst du als Erste:r, was neu vom Drucker kommt, und was zu deiner Sammlung passt."),
  },
  unsubscribe: {
    explanation: m("Nach dem Klick schicken wir dir keinen Newsletter mehr. Dein Kundenkonto bleibt, wie es ist."),
    button: m("Newsletter abbestellen"),
    pending: m("Wird abbestellt …"),
    doneTitle: m("Abbestellt"),
    done: m("Du bekommst keinen Newsletter mehr. Im Kundenkonto kannst du ihn jederzeit wieder bestellen."),
  },
} as const satisfies Record<Action, Record<string, string>>;

/**
 * The page behind the link in a newsletter mail. It acts only on a click: mail scanners
 * that open links on their own must not confirm or end the newsletter.
 */
export function NewsletterLink({ action, token }: { action: Action; token: string | null }) {
  const t = useT();
  const confirm = useConfirmNewsletter();
  const unsubscribe = useUnsubscribeNewsletter();
  const mutation = action === "confirm" ? confirm : unsubscribe;
  const [done, setDone] = useState(false);
  const text = TEXT[action];

  if (token === null) {
    return (
      <ResultPanel tone="danger" title={t("Der Link ist unvollständig")}>
        <p>{t("Bitte öffne den Link direkt aus der E-Mail.")}</p>
      </ResultPanel>
    );
  }
  if (done) {
    return (
      <ResultPanel tone="success" title={t(text.doneTitle)}>
        <p>{t(text.done)}</p>
        <p className="mt-2">
          <TextLink href="/katalog">{t("Zu den Modellen")}</TextLink>
        </p>
      </ResultPanel>
    );
  }
  return (
    <div className="space-y-5">
      <p className="text-ink-secondary">{t(text.explanation)}</p>
      {mutation.isError ? (
        <ResultPanel tone="danger" title={t("Das hat nicht geklappt")}>
          <p>{t(errorMessage(mutation.error))}</p>
        </ResultPanel>
      ) : null}
      <Button
        type="button"
        className="w-full"
        variant={action === "confirm" ? "primary" : "secondary"}
        disabled={mutation.isPending}
        aria-busy={mutation.isPending || undefined}
        onClick={() => mutation.mutate({ data: { token } }, { onSuccess: () => setDone(true) })}
      >
        {t(mutation.isPending ? text.pending : text.button)}
      </Button>
    </div>
  );
}
