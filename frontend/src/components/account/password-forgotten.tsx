"use client";

import { EmailRequestForm } from "@/components/forms/email-request-form";
import { ResultPanel } from "@/components/forms/result-panel";
import { useRequestPasswordReset } from "@/lib/api/generated/store-account/store-account";
import { useT } from "@/lib/i18n/client";
import { rich } from "@/lib/i18n/rich";

export function PasswordForgotten() {
  const t = useT();
  const reset = useRequestPasswordReset();
  return (
    <EmailRequestForm
      submitLabel={t("Link zum Zurücksetzen senden")}
      submit={async (values) => {
        await reset.mutateAsync({ data: values });
      }}
      renderResult={(email) => (
        // Same answer for every address: whether it has an account stays private.
        <ResultPanel tone="success" title={t("Anfrage angekommen")}>
          <p>
            {rich(t("Wenn zu {email} ein Konto gehört, schicken wir dir einen Link, mit dem du ein neues Passwort festlegst. Er ist eine Stunde gültig."), { email: <strong className="break-all">{email}</strong> })}
          </p>
        </ResultPanel>
      )}
    />
  );
}
