"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { EMAIL_PATTERN } from "@/components/kiosk/kiosk-order";
import { Panel } from "@/components/admin/panel";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  getListKioskWishesQueryKey,
  noteWish,
} from "@/lib/api/generated/admin-kiosk/admin-kiosk";
import type { ApiProblem } from "@/lib/api/problem";
import { errorMessage } from "@/lib/i18n/problems";

const EMPTY = { text: "", name: "", email: "", phone: "" };

/** A Sonderwunsch told on the phone or on WhatsApp: noted here, the customer gets the confirmation. */
export function WishNote() {
  const client = useQueryClient();
  const [wish, setWish] = useState(EMPTY);
  const [checked, setChecked] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const send = useMutation<unknown, ApiProblem>({
    mutationFn: () =>
      noteWish({
        text: wish.text.trim(),
        name: wish.name.trim(),
        email: wish.email.trim(),
        phone: wish.phone.trim(),
      }),
    onSuccess: () => {
      setSentTo(wish.email.trim());
      setWish(EMPTY);
      setChecked(false);
      void client.invalidateQueries({ queryKey: getListKioskWishesQueryKey() });
    },
  });
  const problems = {
    text: wish.text.trim() ? null : "Bitte den Wunsch beschreiben.",
    name: wish.name.trim() ? null : "Bitte den Namen eintragen.",
    email: EMAIL_PATTERN.test(wish.email.trim())
      ? null
      : "Bitte eine gültige E-Mail-Adresse eintragen; dorthin geht die Bestätigung.",
  };
  const valid = Object.values(problems).every((p) => p === null);
  const field = (
    key: "name" | "email" | "phone",
    label: string,
    type = "text",
  ) => (
    <label className="block">
      <span className="text-small font-medium">{label}</span>
      <Input
        type={type}
        autoComplete="off"
        value={wish[key]}
        onChange={(event) => setWish({ ...wish, [key]: event.target.value })}
        aria-invalid={
          checked && key !== "phone" && problems[key] !== null
            ? true
            : undefined
        }
        className="mt-1"
      />
      {checked && key !== "phone" && problems[key] ? (
        <span className="mt-1 block text-hint text-danger">
          {problems[key]}
        </span>
      ) : null}
    </label>
  );
  return (
    <Panel title="Sonderwunsch notieren">
      <form
        noValidate
        className="grid gap-4 sm:grid-cols-3"
        onSubmit={(event) => {
          event.preventDefault();
          setChecked(true);
          setSentTo(null);
          if (valid) {
            send.mutate();
          }
        }}
      >
        <p className="text-small text-ink-secondary sm:col-span-3">
          Ein Kunde wünscht sich am Telefon oder per WhatsApp ein Modell, das es
          im Shop nicht gibt? Hier eintragen. Er bekommt sofort eine
          Eingangsbestätigung per E-Mail.
        </p>
        <label className="block sm:col-span-3">
          <span className="text-small font-medium">Wunsch</span>
          <textarea
            value={wish.text}
            onChange={(event) => setWish({ ...wish, text: event.target.value })}
            rows={3}
            maxLength={2000}
            placeholder="z. B. Tatra 813 in H0, als Bausatz"
            aria-invalid={checked && problems.text !== null ? true : undefined}
            className="mt-1 block w-full rounded-md border border-line-control bg-surface px-3 py-2 text-body text-ink placeholder:text-ink-tertiary aria-invalid:border-danger"
          />
          {checked && problems.text ? (
            <span className="mt-1 block text-hint text-danger">
              {problems.text}
            </span>
          ) : null}
        </label>
        {field("name", "Name")}
        {field("email", "E-Mail-Adresse", "email")}
        {field("phone", "Telefon (freiwillig)", "tel")}
        <div className="flex flex-wrap items-center gap-4 sm:col-span-3">
          <Button
            type="submit"
            disabled={send.isPending}
            aria-busy={send.isPending || undefined}
          >
            Notieren und Bestätigung senden
          </Button>
          {sentTo ? (
            <p role="status" className="text-small text-ink-secondary">
              Notiert. Die Bestätigung geht an {sentTo}.
            </p>
          ) : null}
          {send.isError ? (
            <p role="alert" className="text-small text-danger">
              {errorMessage(send.error)}
            </p>
          ) : null}
        </div>
      </form>
    </Panel>
  );
}
