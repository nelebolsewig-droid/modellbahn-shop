"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { Panel } from "@/components/admin/panel";
import { FormError } from "@/components/forms/form-error";
import { SubmitButton } from "@/components/forms/submit-button";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PendingNotice } from "@/components/ui/pending-notice";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { StatusBadge } from "@/components/ui/status-badge";
import { Textarea } from "@/components/ui/textarea";
import {
  createHelpTopic,
  deleteHelpTopic,
  listAdminHelpTopics,
  updateHelpTopic,
} from "@/lib/api/generated/admin-site/admin-site";
import type { HelpTopicOut } from "@/lib/api/generated/model";
import type { ApiProblem } from "@/lib/api/problem";
import { useApiForm } from "@/lib/forms/use-api-form";
import { errorMessage } from "@/lib/i18n/problems";
import { fairImagePending, fairPicture } from "@/lib/site/fair-image";
import { EMPTY_HELP_TOPIC, helpTopicSchema, type HelpTopicValues } from "@/lib/validation/site";

import { PhotoList, photoItems, type PhotoItem } from "./photo-list";

export const HELP_TOPICS_KEY = ["admin", "help-topics"] as const;

function useRefresh() {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: HELP_TOPICS_KEY });
}

/**
 * The tiles of the shop's "Hilfestellung": one topic of building the kits each, with
 * photos and a text. The shop shows the published ones, the oldest first.
 */
export function HelpTopicsManager() {
  const topics = useQuery<HelpTopicOut[], ApiProblem>({
    queryKey: HELP_TOPICS_KEY,
    queryFn: async ({ signal }) => (await listAdminHelpTopics({ signal })).items,
    refetchInterval: (query) => (query.state.data?.some((t) => t.photos.some(fairImagePending)) ? 4000 : false),
  });

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_26rem]">
      <Panel title="Im Shop unter „Hilfestellung“">
        {topics.isPending ? (
          <PendingNotice>Hilfestellungen werden geladen …</PendingNotice>
        ) : topics.isError ? (
          <p role="alert" className="text-small text-danger">
            {errorMessage(topics.error)}
          </p>
        ) : topics.data.length === 0 ? (
          <p className="text-small text-ink-secondary">
            Noch keine Hilfestellung. Leg rechts die erste an, zum Beispiel „Teile vom Druckträger lösen“ mit ein paar
            Fotos.
          </p>
        ) : (
          <ul className="divide-y divide-line">
            {topics.data.map((topic) => (
              <TopicRow key={topic.id} topic={topic} />
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="Neue Hilfestellung">
        <TopicForm onDone={useRefresh()} />
      </Panel>
    </div>
  );
}

function TopicRow({ topic }: { topic: HelpTopicOut }) {
  const refresh = useRefresh();
  const [editing, setEditing] = useState(false);
  const remove = useMutation<void, ApiProblem>({
    mutationFn: () => deleteHelpTopic(topic.id),
    onSuccess: refresh,
  });

  if (editing) {
    return (
      <li className="py-5">
        <TopicForm
          topic={topic}
          onDone={() => {
            setEditing(false);
            refresh();
          }}
          onCancel={() => setEditing(false)}
        />
      </li>
    );
  }

  const cover = topic.photos[0] ? fairPicture(topic.photos[0]) : null;
  return (
    <li className="grid gap-3 py-4 sm:grid-cols-[4.5rem_minmax(0,1fr)_auto] sm:items-start sm:gap-x-5">
      <div className="relative hidden aspect-square overflow-hidden rounded-sm border border-line bg-sunken sm:block">
        {cover ? <ResponsivePicture image={cover} alt="" sizes="4.5rem" variant="thumb" fit="cover" /> : null}
      </div>
      <div className="min-w-0">
        <p className="font-medium">{topic.title}</p>
        {topic.summary ? <p className="mt-0.5 text-small text-ink-secondary">{topic.summary}</p> : null}
        <p className="mt-2 flex flex-wrap items-center gap-3">
          {topic.published ? (
            <StatusBadge tone="success">Im Shop</StatusBadge>
          ) : (
            <StatusBadge tone="neutral">Entwurf</StatusBadge>
          )}
          <span className="text-hint text-ink-tertiary">
            {topic.photos.length === 1 ? "1 Foto" : `${topic.photos.length} Fotos`}
          </span>
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-1 sm:justify-end">
        <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(true)}>
          Bearbeiten
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="text-danger hover:bg-danger-subtle hover:text-danger"
          disabled={remove.isPending}
          onClick={() => {
            if (window.confirm(`Hilfestellung „${topic.title}“ löschen?`)) {
              remove.mutate();
            }
          }}
        >
          Löschen
        </Button>
        <span role="alert" className="w-full text-hint text-danger empty:hidden sm:text-right">
          {remove.isError ? errorMessage(remove.error) : null}
        </span>
      </div>
    </li>
  );
}

const LAYOUTS = [
  { value: "below", label: "Unter dem Text" },
  { value: "beside", label: "Neben dem Text" },
] as const;

/** A tiny drawing of the page: text lines and a photo below or beside them. */
function LayoutSketch({ beside }: { beside: boolean }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 40 28" className="h-7 w-10 shrink-0 text-ink-tertiary">
      {beside ? (
        <>
          <path d="M3 6h14M3 11h14M3 16h10" stroke="currentColor" strokeWidth="2" />
          <rect x="21" y="3" width="16" height="22" fill="var(--accent)" opacity="0.5" />
        </>
      ) : (
        <>
          <path d="M3 5h34M3 10h26" stroke="currentColor" strokeWidth="2" />
          <rect x="3" y="14" width="16" height="11" fill="var(--accent)" opacity="0.5" />
          <rect x="21" y="14" width="16" height="11" fill="var(--accent)" opacity="0.5" />
        </>
      )}
    </svg>
  );
}

function valuesOf(topic: HelpTopicOut): HelpTopicValues {
  return {
    title: topic.title,
    summary: topic.summary,
    text: topic.text,
    photo_layout: topic.photo_layout,
    published: topic.published,
  };
}

type TopicFormProps = {
  topic?: HelpTopicOut;
  onDone: () => void;
  onCancel?: () => void;
};

function TopicForm({ topic, onDone, onCancel }: TopicFormProps) {
  const [photos, setPhotos] = useState<PhotoItem[]>(() => photoItems(topic?.photos ?? []));
  const [uploading, setUploading] = useState(false);
  const { form, onSubmit, formError } = useApiForm({
    schema: helpTopicSchema,
    defaultValues: topic ? valuesOf(topic) : EMPTY_HELP_TOPIC,
    async submit(values) {
      const body = { ...values, photo_ids: photos.map((photo) => photo.id) };
      if (topic) {
        await updateHelpTopic(topic.id, body);
      } else {
        await createHelpTopic(body);
        form.reset(EMPTY_HELP_TOPIC);
        setPhotos([]);
      }
      onDone();
    },
  });
  const {
    register,
    formState: { errors, isSubmitting },
  } = form;
  return (
    <form
      noValidate
      onSubmit={onSubmit}
      aria-label={topic ? `Hilfestellung ${topic.title} bearbeiten` : "Neue Hilfestellung"}
    >
      <FormError message={formError?.message} className="mb-4" />
      <div className="grid gap-4">
        <FormField label="Thema" hint="z. B. Teile vom Druckträger lösen" error={errors.title?.message}>
          {(control) => <Input {...control} {...register("title")} maxLength={120} />}
        </FormField>
        <FormField label="Kurztext" hint="Optional, ein Satz auf der Kachel" error={errors.summary?.message}>
          {(control) => <Input {...control} {...register("summary")} maxLength={240} />}
        </FormField>
        <FormField
          label="Text"
          hint="So erklärst du es. Eine Leerzeile beginnt einen neuen Absatz."
          error={errors.text?.message}
        >
          {(control) => <Textarea {...control} {...register("text")} rows={8} className="min-h-40" />}
        </FormField>
        <PhotoList value={photos} onChange={setPhotos} onBusy={setUploading} />
        <fieldset>
          <legend className="text-small font-medium text-ink">Fotos auf dem Rechner</legend>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            {LAYOUTS.map((layout) => (
              <label
                key={layout.value}
                className="flex cursor-pointer items-center gap-3 border border-line-strong bg-canvas p-3 text-small has-checked:border-accent has-checked:bg-accent-subtle"
              >
                <input
                  type="radio"
                  value={layout.value}
                  {...register("photo_layout")}
                  className="size-4 accent-[var(--selected)]"
                />
                <LayoutSketch beside={layout.value === "beside"} />
                {layout.label}
              </label>
            ))}
          </div>
          <p className="mt-2 text-hint text-ink-tertiary">Auf dem Handy stehen die Fotos immer unter dem Text.</p>
        </fieldset>
      </div>
      <label className="mt-5 flex items-center gap-3 text-small">
        <input type="checkbox" {...register("published")} className="size-4 accent-[var(--selected)]" />
        Im Shop unter „Hilfestellung“ zeigen
      </label>
      <div className="mt-5 flex flex-wrap gap-3">
        <SubmitButton disabled={uploading} pending={isSubmitting} pendingLabel="Speichert …" size="sm">
          {topic ? "Speichern" : "Hilfestellung anlegen"}
        </SubmitButton>
        {onCancel ? (
          <Button type="button" variant="secondary" size="sm" onClick={onCancel}>
            Abbrechen
          </Button>
        ) : null}
      </div>
    </form>
  );
}
