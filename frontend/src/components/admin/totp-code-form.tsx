"use client";

import { FormError } from "@/components/forms/form-error";
import { SubmitButton } from "@/components/forms/submit-button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useApiForm } from "@/lib/forms/use-api-form";
import { totpCodeSchema, type TotpCodeValues } from "@/lib/validation/account";

type TotpCodeFormProps = {
  submit: (values: TotpCodeValues) => Promise<void>;
  onBack: () => void;
};

/** The second step of the staff login: the current code of the authenticator app. */
export function TotpCodeForm({ submit, onBack }: TotpCodeFormProps) {
  const { form, onSubmit, formError } = useApiForm({
    schema: totpCodeSchema,
    defaultValues: { code: "" },
    codeFields: { invalid_totp_code: "code" },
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
        <FormField
          label="Code aus der Authenticator-App"
          hint="Sechs Ziffern, sie wechseln alle 30 Sekunden."
          error={errors.code?.message}
        >
          {(control) => (
            <Input
              {...control}
              {...register("code")}
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={7}
            />
          )}
        </FormField>
        <SubmitButton pending={isSubmitting} pendingLabel="Prüfe …" className="w-full">
          Bestätigen
        </SubmitButton>
        <button
          type="button"
          onClick={onBack}
          className="w-full rounded-xs text-sm text-ink-secondary underline-offset-4 hover:text-ink hover:underline"
        >
          Zurück
        </button>
      </div>
    </form>
  );
}
