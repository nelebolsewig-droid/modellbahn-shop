"use client";

import type { Route } from "next";
import { useState } from "react";

import { CredentialsForm } from "@/components/forms/credentials-form";
import { PendingNotice } from "@/components/ui/pending-notice";
import { useStaffLogin } from "@/lib/api/generated/admin-auth/admin-auth";
import { isApiProblem } from "@/lib/api/problem";
import { useStaffSession, useStaffSessionCache } from "@/lib/session/staff";
import { useRedirectWhenAuthenticated } from "@/lib/session/use-session-redirects";
import type { LoginValues } from "@/lib/validation/account";

import { TotpCodeForm } from "./totp-code-form";

/**
 * Staff login; afterwards (or if already logged in) on to `returnTo`. An account with
 * a second factor answers `totp_required` to the password; the code follows in a
 * second step, sent together with the address and password.
 */
export function StaffLogin({ returnTo }: { returnTo: Route }) {
  const session = useStaffSession();
  const cache = useStaffSessionCache();
  const login = useStaffLogin();
  const [credentials, setCredentials] = useState<LoginValues | null>(null);
  useRedirectWhenAuthenticated(session, returnTo);

  if (session.status === "authenticated") {
    return <PendingNotice>Angemeldet. Das Stellwerk wird geöffnet …</PendingNotice>;
  }
  if (credentials !== null) {
    return (
      <TotpCodeForm
        onBack={() => setCredentials(null)}
        submit={async ({ code }) => {
          cache.store(await login.mutateAsync({ data: { ...credentials, code } }));
        }}
      />
    );
  }
  return (
    <CredentialsForm
      submitLabel="Anmelden"
      submit={async (values) => {
        try {
          // Storing the account switches the session to "authenticated", which redirects.
          cache.store(await login.mutateAsync({ data: values }));
        } catch (error) {
          if (isApiProblem(error) && error.code === "totp_required") {
            setCredentials(values);
            return;
          }
          throw error;
        }
      }}
    />
  );
}
