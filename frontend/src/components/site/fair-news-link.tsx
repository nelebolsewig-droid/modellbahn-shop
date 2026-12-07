"use client";

import { useState } from "react";

import { ResultPanel } from "@/components/forms/result-panel";
import { Button } from "@/components/ui/button";
import { TextLink } from "@/components/ui/text-link";
import { useConfirmFairNews, useUnsubscribeFairNews } from "@/lib/api/generated/store-site/store-site";
import { errorMessage } from "@/lib/i18n/problems";
import { useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";

type Action = "confirm" | "unsubscribe";

const TEXT = {
  confirm: {
    explanation: m("Ein Klick noch, dann bekommst du eine E-Mail, sobald wir eine neue Messe ankündigen."),
    button: m("Messe-Post bestätigen"),
    pending: m("Wird bestätigt …"),
    doneTitle: m("Du bist dabei"),
    done: m("Ab jetzt sagen wir dir Bescheid, wenn wir auf einer Messe ausstellen. Bis bald am Stand!"),
  },
  unsubscribe: {
    explanation: m("Nach dem Klick schicken wir dir keine Messe-Post mehr und löschen deine Adresse."),
    button: m("Von der Messe-Post abmelden"),
    pending: m("Wird abgemeldet …"),
    doneTitle: m("Abgemeldet"),
    done: m("Deine Adresse ist gelöscht; du bekommst keine Messe-Post mehr."),
  },
} as const satisfies Record<Action, Record<string, string>>;

/**
 * The page behind the link in a fair news mail. It acts only on a click: mail
 * scanners that open links on their own must not confirm or end a subscription.
 */
export function FairNewsLink({ action, token }: { action: Action; token: string | null }) {
  const t = useT();
  const confirm = useConfirmFairNews();
  const unsubscribe = useUnsubscribeFairNews();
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
          <TextLink href="/termine">{t("Zu den Terminen")}</TextLink>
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
