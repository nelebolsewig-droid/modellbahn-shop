"use client";

import { Button } from "@/components/ui/button";
import { useLogoutCustomer } from "@/lib/api/generated/store-account/store-account";
import { errorMessage } from "@/lib/i18n/problems";
import { useT } from "@/lib/i18n/client";

export function LogoutButton({ onLoggedOut }: { onLoggedOut: () => void }) {
  const t = useT();
  const logout = useLogoutCustomer();
  return (
    <div>
      <Button
        type="button"
        variant="secondary"
        disabled={logout.isPending}
        aria-busy={logout.isPending || undefined}
        onClick={() => logout.mutate(undefined, { onSuccess: onLoggedOut })}
      >
        {logout.isPending ? t("Abmelden …") : t("Abmelden")}
      </Button>
      <p role="alert" className="text-small font-medium text-danger not-empty:mt-2">
        {logout.isError ? t(errorMessage(logout.error)) : null}
      </p>
    </div>
  );
}
