"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { TextLink } from "@/components/ui/text-link";
import { placeShopWish } from "@/lib/api/generated/kiosk/kiosk";
import type { ApiProblem } from "@/lib/api/problem";
import { useT } from "@/lib/i18n/client";
import { rich } from "@/lib/i18n/rich";
import { errorMessage } from "@/lib/i18n/problems";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const EMPTY = { text: "", name: "", email: "", phone: "", website: "" };

/** The shop's Sonderanfertigung request (ADR 0058): lands in the Stellwerk, the customer gets a confirmation. */
export function WishForm() {
  const t = useT();
  const [wish, setWish] = useState(EMPTY);
  const [checked, setChecked] = useState(false);
  const send = useMutation<unknown, ApiProblem>({
    mutationFn: () =>
      placeShopWish({
        text: wish.text.trim(),
        name: wish.name.trim(),
        email: wish.email.trim(),
        phone: wish.phone.trim(),
        website: wish.website,
      }),
  });
  const problems = {
    text: wish.text.trim() ? null : t("Bitte beschreib dein Wunschmodell."),
    name: wish.name.trim() ? null : t("Bitte gib deinen Namen ein."),
    email: EMAIL_PATTERN.test(wish.email.trim())
      ? null
      : t("Bitte gib eine gültige E-Mail-Adresse ein."),
  };
  const valid = Object.values(problems).every((p) => p === null);

  if (send.isSuccess) {
    return (
      <div
        role="status"
        className="rounded-lg border border-line bg-surface p-8 shadow-[0_18px_40px_-24px_rgb(38_33_30/0.45)]"
      >
        <p className="text-heading">{t("Danke, dein Wunsch ist bei uns!")}</p>
        <p className="mt-3 text-body-lg text-ink-secondary">
          {t(
            "Wir haben dir eine Bestätigung per E-Mail geschickt. Wir schauen uns deinen Wunsch in Ruhe an und melden uns mit einem unverbindlichen Angebot.",
          )}
        </p>
      </div>
    );
  }

  const field = (
    key: "name" | "email" | "phone",
    label: string,
    type: string,
    autoComplete: string,
  ) => (
    <label className="block">
      <span className="text-body font-medium">{label}</span>
      <Input
        type={type}
        autoComplete={autoComplete}
        value={wish[key]}
        onChange={(event) => setWish({ ...wish, [key]: event.target.value })}
        aria-invalid={
          checked && key !== "phone" && problems[key] !== null
            ? true
            : undefined
        }
        className="mt-2 h-12"
      />
      {checked && key !== "phone" && problems[key] ? (
        <span className="mt-1 block text-small text-danger">
          {problems[key]}
        </span>
      ) : null}
    </label>
  );

  return (
    <form
      noValidate
      className="grid gap-5 rounded-lg border border-line bg-surface p-6 shadow-[0_18px_40px_-24px_rgb(38_33_30/0.45)] sm:grid-cols-2 sm:p-8"
      onSubmit={(event) => {
        event.preventDefault();
        setChecked(true);
        if (valid) {
          send.mutate();
        }
      }}
    >
      <label className="block sm:col-span-2">
        <span className="text-body font-medium">{t("Dein Wunsch")}</span>
        <textarea
          value={wish.text}
          onChange={(event) => setWish({ ...wish, text: event.target.value })}
          rows={5}
          maxLength={2000}
          placeholder={t(
            "Vorbild, Maßstab, Stückzahl, Bausatz oder fertig: Je genauer, desto besser.",
          )}
          aria-invalid={checked && problems.text !== null ? true : undefined}
          className="mt-2 block w-full rounded-md border border-line-control bg-canvas px-4 py-3 text-body text-ink placeholder:text-ink-tertiary aria-invalid:border-danger"
        />
        {checked && problems.text ? (
          <span className="mt-1 block text-small text-danger">
            {problems.text}
          </span>
        ) : null}
      </label>
      <div className="sm:col-span-2">
        {field("name", t("Vor- und Nachname"), "text", "name")}
      </div>
      {field("email", t("E-Mail-Adresse"), "email", "email")}
      {field("phone", t("Telefon (freiwillig)"), "tel", "tel")}
      {/* A trap for bots: hidden from people and from screen readers. */}
      <input
        type="text"
        name="website"
        tabIndex={-1}
        autoComplete="off"
        aria-hidden="true"
        value={wish.website}
        onChange={(event) => setWish({ ...wish, website: event.target.value })}
        className="absolute -left-[9999px] h-px w-px opacity-0"
      />
      {send.isError ? (
        <p
          role="alert"
          className="rounded-md border border-danger bg-danger-subtle px-4 py-3 text-body text-ink sm:col-span-2"
        >
          {errorMessage(send.error)}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
        <Button
          type="submit"
          disabled={send.isPending}
          aria-busy={send.isPending || undefined}
        >
          {t("Wunsch senden")}
        </Button>
        <p className="text-small text-ink-secondary">
          {rich(
            t(
              "Unverbindlich: Bestellt ist damit noch nichts. Wir nutzen deine Angaben nur, um dir zu antworten ({privacy}).",
            ),
            {
              privacy: (
                <TextLink href="/datenschutz">{t("Datenschutz")}</TextLink>
              ),
            },
          )}
        </p>
      </div>
    </form>
  );
}
