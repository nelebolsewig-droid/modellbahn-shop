"use client";

import { EmailRequestForm } from "@/components/forms/email-request-form";
import { ResultPanel } from "@/components/forms/result-panel";
import { useResendVerificationEmail } from "@/lib/api/generated/store-account/store-account";
import { useT } from "@/lib/i18n/client";
import { rich } from "@/lib/i18n/rich";

export function ResendVerification() {
  const t = useT();
  const resend = useResendVerificationEmail();
  return (
    <EmailRequestForm
      submitLabel={t("Link senden")}
      submit={async (values) => {
        await resend.mutateAsync({ data: values });
      }}
      renderResult={(email) => (
        // Same answer for every address: whether it has an unverified account stays private.
        <ResultPanel tone="success" title={t("Anfrage angekommen")}>
          <p>
            {rich(t("Wenn zu {email} ein Konto gehört, das noch nicht bestätigt ist, ist ein neuer Link unterwegs. Er ist 24 Stunden gültig."), { email: <strong className="break-all">{email}</strong> })}
          </p>
        </ResultPanel>
      )}
    />
  );
}
