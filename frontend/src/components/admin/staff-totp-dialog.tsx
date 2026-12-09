"use client";

import { useState } from "react";

import { FormError } from "@/components/forms/form-error";
import { SubmitButton } from "@/components/forms/submit-button";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import {
  useDisableStaffTotp,
  useEnableStaffTotp,
  useStartStaffTotpSetup,
} from "@/lib/api/generated/admin-auth/admin-auth";
import type { TotpSetupOut } from "@/lib/api/generated/model";
import { useApiForm } from "@/lib/forms/use-api-form";
import { useStaffSession, useStaffSessionCache } from "@/lib/session/staff";
import { totpConfirmSchema, type TotpConfirmValues } from "@/lib/validation/account";

/**
 * Second login factor (ADR 0059): set up with an authenticator app, or switch off.
 * A lost phone is handled on the server: `make staff-2fa-reset EMAIL=…`.
 */
export function StaffTotpDialog() {
  const session = useStaffSession();
  const cache = useStaffSessionCache();
  const [open, setOpen] = useState(false);
  const [setup, setSetup] = useState<TotpSetupOut | null>(null);
  const start = useStartStaffTotpSetup();
  const enable = useEnableStaffTotp();
  const disable = useDisableStaffTotp();

  if (session.status !== "authenticated") {
    return null;
  }
  const account = session.account;
  const enabled = account.totp_enabled;

  const onOpenChange = (next: boolean) => {
    setOpen(next);
    setSetup(null);
    if (next && !enabled) {
      start.mutate(undefined, { onSuccess: setSetup });
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button type="button" variant="ghost" size="sm" className="max-sm:size-10 max-sm:px-0">
          {/* A shield on the phone; a dot marks a missing second factor. */}
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" className="size-5 sm:hidden">
            <path d="M10 2.5 4 5v4.5c0 3.6 2.5 6.6 6 8 3.5-1.4 6-4.4 6-8V5l-6-2.5Z" strokeLinejoin="round" />
            {enabled ? <path d="m7.5 10 1.75 1.75L12.75 8" strokeLinecap="round" /> : null}
          </svg>
          <span className="max-sm:sr-only">
            {enabled ? "Zwei-Faktor aktiv" : "Zwei-Faktor einrichten"}
          </span>
          {enabled ? null : <span aria-hidden="true" className="size-2 rounded-full bg-accent" />}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogTitle>Zwei-Faktor-Anmeldung</DialogTitle>
        {enabled ? (
          <>
            <DialogDescription>
              Aktiv. Beim Anmelden fragt das Stellwerk nach dem Passwort auch den Code aus deiner
              App. Zum Ausschalten brauchst du beides.
            </DialogDescription>
            <div className="mt-6">
              <TotpConfirmForm
                submitLabel="Ausschalten"
                submit={async (values) => {
                  await disable.mutateAsync({ data: values });
                  cache.store({ ...account, totp_enabled: false });
                  setOpen(false);
                }}
              />
            </div>
          </>
        ) : (
          <>
            <DialogDescription>
              Schützt deinen Zugang, auch wenn jemand dein Passwort kennt. Scanne den QR-Code mit
              einer Authenticator-App (z. B. Passwörter auf dem iPhone, Google oder Microsoft
              Authenticator) und gib dann den Code ein, den sie zeigt.
            </DialogDescription>
            <div className="mt-6 space-y-6">
              {setup === null ? (
                <p className="text-ink-secondary">{start.isError ? "QR-Code konnte nicht geladen werden." : "QR-Code wird erzeugt …"}</p>
              ) : (
                <>
                  {/* eslint-disable-next-line @next/next/no-img-element -- an inline SVG from the API, not an asset */}
                  <img
                    src={`data:image/svg+xml;utf8,${encodeURIComponent(setup.qr_svg)}`}
                    alt="QR-Code für die Authenticator-App"
                    className="mx-auto size-48 rounded-sm bg-white"
                  />
                  <p className="text-sm text-ink-secondary">
                    Kein Scan möglich? Schlüssel von Hand eingeben:{" "}
                    <code className="break-all font-mono text-ink">{setup.secret}</code>
                  </p>
                  <TotpConfirmForm
                    submitLabel="Einschalten"
                    submit={async (values) => {
                      await enable.mutateAsync({ data: { ...values, secret: setup.secret } });
                      cache.store({ ...account, totp_enabled: true });
                      setOpen(false);
                    }}
                  />
                </>
              )}
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}

function TotpConfirmForm({
  submitLabel,
  submit,
}: {
  submitLabel: string;
  submit: (values: TotpConfirmValues) => Promise<void>;
}) {
  const { form, onSubmit, formError } = useApiForm({
    schema: totpConfirmSchema,
    defaultValues: { code: "", current_password: "" },
    codeFields: { invalid_totp_code: "code", invalid_password: "current_password" },
    submit,
  });
  const {
    register,
    formState: { errors, isSubmitting },
  } = form;

  return (
    <form noValidate onSubmit={onSubmit}>
      <FormError message={formError?.message} />
      <div className="space-y-5">
        <FormField label="Code aus der App" error={errors.code?.message}>
          {(control) => (
            <Input {...control} {...register("code")} inputMode="numeric" autoComplete="one-time-code" maxLength={7} />
          )}
        </FormField>
        <FormField label="Dein Passwort" error={errors.current_password?.message}>
          {(control) => (
            <PasswordInput {...control} {...register("current_password")} autoComplete="current-password" />
          )}
        </FormField>
        <SubmitButton pending={isSubmitting} pendingLabel="Prüfe …" className="w-full">
          {submitLabel}
        </SubmitButton>
      </div>
    </form>
  );
}
