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
import { StatusBadge } from "@/components/ui/status-badge";
import { ResponsivePicture } from "@/components/ui/responsive-picture";
import { Textarea } from "@/components/ui/textarea";
import {
  createProject,
  deleteProject,
  listAdminProjects,
  updateProject,
} from "@/lib/api/generated/admin-site/admin-site";
import type { ProjectOut } from "@/lib/api/generated/model";
import type { ApiProblem } from "@/lib/api/problem";
import { useApiForm } from "@/lib/forms/use-api-form";
import { errorMessage } from "@/lib/i18n/problems";
import { fairImagePending, fairPicture } from "@/lib/site/fair-image";
import { ROADMAP_STAGES } from "@/lib/site/roadmap";
import {
  EMPTY_PROJECT,
  projectSchema,
  splitScales,
  type ProjectValues,
} from "@/lib/validation/site";

import { PhotoList, photoItems, type PhotoItem } from "./photo-list";

export const PROJECTS_KEY = ["admin", "projects"] as const;

function useRefresh() {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: PROJECTS_KEY });
}

function stageLabel(code: string): string {
  return ROADMAP_STAGES.find((stage) => stage.code === code)?.label ?? code;
}

/**
 * The models of the shop's "Projekte" page: what the workshop builds next and how far
 * it is. A change shows in the shop at once; once a model is in the shop, delete it here.
 */
export function ProjectsManager() {
  const projects = useQuery<ProjectOut[], ApiProblem>({
    queryKey: PROJECTS_KEY,
    queryFn: async ({ signal }) => (await listAdminProjects({ signal })).items,
    // While the worker prepares new photos, look again every few seconds.
    refetchInterval: (query) =>
      query.state.data?.some((p) => p.photos.some(fairImagePending))
        ? 4000
        : false,
  });

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <Panel title="Im Shop unter „Projekte“">
        {projects.isPending ? (
          <PendingNotice>Projekte werden geladen …</PendingNotice>
        ) : projects.isError ? (
          <p role="alert" className="text-small text-danger">
            {errorMessage(projects.error)}
          </p>
        ) : projects.data.length === 0 ? (
          <p className="text-small text-ink-secondary">
            Noch kein Projekt eingetragen. Der Shop zeigt dann „Was als Nächstes
            kommt, verraten wir bald.“ Leg rechts das erste an.
          </p>
        ) : (
          <ul className="divide-y divide-line">
            {projects.data.map((project) => (
              <ProjectRow key={project.id} project={project} />
            ))}
          </ul>
        )}
      </Panel>
      <Panel title="Neues Projekt">
        <ProjectForm onDone={useRefresh()} />
      </Panel>
    </div>
  );
}

function ProjectRow({ project }: { project: ProjectOut }) {
  const refresh = useRefresh();
  const [editing, setEditing] = useState(false);
  const remove = useMutation<void, ApiProblem>({
    mutationFn: () => deleteProject(project.id),
    onSuccess: refresh,
  });

  if (editing) {
    return (
      <li className="py-5">
        <ProjectForm
          project={project}
          onDone={() => {
            setEditing(false);
            refresh();
          }}
          onCancel={() => setEditing(false)}
        />
      </li>
    );
  }

  const reached = ROADMAP_STAGES.findIndex(
    (stage) => stage.code === project.stage,
  );
  const cover = project.photos[0] ? fairPicture(project.photos[0]) : null;
  return (
    <li className="grid gap-3 py-4 sm:grid-cols-[4.5rem_minmax(0,1fr)_auto] sm:items-start sm:gap-x-5">
      <div className="relative hidden aspect-square overflow-hidden rounded-sm border border-line bg-sunken sm:block">
        {cover ? (
          <ResponsivePicture
            image={cover}
            alt=""
            sizes="4.5rem"
            variant="thumb"
            fit="cover"
          />
        ) : null}
        {project.photos.length > 1 ? (
          <span className="absolute right-0 bottom-0 bg-ink/75 px-1 text-[0.625rem] text-canvas">
            {project.photos.length} Fotos
          </span>
        ) : null}
      </div>
      <div className="min-w-0">
        <p className="font-medium">{project.name}</p>
        <p className="mt-0.5 text-small text-ink-secondary">
          {[project.scales.join(" · "), project.timing]
            .filter(Boolean)
            .join(" · ")}
        </p>
        <p className="mt-2 flex flex-wrap items-center gap-3">
          <StatusBadge tone={project.stage === "bald" ? "success" : "accent"}>
            {stageLabel(project.stage)}
          </StatusBadge>
          <span aria-hidden="true" className="flex gap-1">
            {ROADMAP_STAGES.map((stage, index) => (
              <span
                key={stage.code}
                className={
                  index <= reached
                    ? "h-1.5 w-6 bg-accent"
                    : "h-1.5 w-6 bg-sunken"
                }
              />
            ))}
          </span>
        </p>
        {project.note ? (
          <p className="mt-2 text-small text-ink-secondary">{project.note}</p>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-1 sm:justify-end">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => setEditing(true)}
        >
          Bearbeiten
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="text-danger hover:bg-danger-subtle hover:text-danger"
          disabled={remove.isPending}
          onClick={() => {
            if (window.confirm(`Projekt „${project.name}“ löschen?`)) {
              remove.mutate();
            }
          }}
        >
          Löschen
        </Button>
        <span
          role="alert"
          className="w-full text-hint text-danger empty:hidden sm:text-right"
        >
          {remove.isError ? errorMessage(remove.error) : null}
        </span>
      </div>
    </li>
  );
}

function valuesOf(project: ProjectOut): ProjectValues {
  return {
    name: project.name,
    scales: project.scales.join(", "),
    stage: project.stage,
    note: project.note,
    timing: project.timing,
  };
}

type ProjectFormProps = {
  project?: ProjectOut;
  onDone: () => void;
  onCancel?: () => void;
};

function ProjectForm({ project, onDone, onCancel }: ProjectFormProps) {
  const [photos, setPhotos] = useState<PhotoItem[]>(() =>
    photoItems(project?.photos ?? []),
  );
  const [uploading, setUploading] = useState(false);
  const { form, onSubmit, formError } = useApiForm({
    schema: projectSchema,
    defaultValues: project ? valuesOf(project) : EMPTY_PROJECT,
    async submit(values) {
      const body = {
        ...values,
        scales: splitScales(values.scales),
        photo_ids: photos.map((photo) => photo.id),
      };
      if (project) {
        await updateProject(project.id, body);
      } else {
        await createProject(body);
        form.reset(EMPTY_PROJECT);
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
      aria-label={
        project ? `Projekt ${project.name} bearbeiten` : "Neues Projekt"
      }
    >
      <FormError message={formError?.message} className="mb-4" />
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label="Modell"
          hint="z. B. Eisenbahndrehkran EDK 6"
          error={errors.name?.message}
          className="sm:col-span-2"
        >
          {(control) => (
            <Input {...control} {...register("name")} maxLength={120} />
          )}
        </FormField>
        <FormField
          label="Maßstäbe"
          hint="Mit Komma getrennt, z. B. H0, TT"
          error={errors.scales?.message}
        >
          {(control) => (
            <Input {...control} {...register("scales")} autoComplete="off" />
          )}
        </FormField>
        <FormField
          label="Zeitraum"
          hint="Optional, z. B. Frühjahr 2027"
          error={errors.timing?.message}
        >
          {(control) => (
            <Input {...control} {...register("timing")} maxLength={60} />
          )}
        </FormField>
        <fieldset className="sm:col-span-2">
          <legend className="text-small font-medium">Stand</legend>
          <div className="mt-2 grid grid-cols-2 gap-2">
            {ROADMAP_STAGES.map((stage) => (
              <label
                key={stage.code}
                className="flex cursor-pointer items-center gap-2 rounded-md border border-line bg-surface px-3 py-2 text-small has-[:checked]:border-accent has-[:checked]:bg-accent-subtle"
              >
                <input
                  type="radio"
                  value={stage.code}
                  {...register("stage")}
                  className="size-4 accent-[var(--selected)]"
                />
                {stage.label}
              </label>
            ))}
          </div>
        </fieldset>
        <FormField
          label="Beschreibung"
          hint="Ein, zwei Sätze zum Modell"
          error={errors.note?.message}
          className="sm:col-span-2"
        >
          {(control) => (
            <Textarea
              {...control}
              {...register("note")}
              rows={3}
              className="min-h-20"
            />
          )}
        </FormField>
        <div className="sm:col-span-2">
          <PhotoList
            value={photos}
            onChange={setPhotos}
            onBusy={setUploading}
          />
        </div>
      </div>
      <div className="mt-5 flex flex-wrap gap-3">
        <SubmitButton
          disabled={uploading}
          pending={isSubmitting}
          pendingLabel="Speichert …"
          size="sm"
        >
          {project ? "Speichern" : "Projekt anlegen"}
        </SubmitButton>
        {onCancel ? (
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={onCancel}
          >
            Abbrechen
          </Button>
        ) : null}
      </div>
    </form>
  );
}
