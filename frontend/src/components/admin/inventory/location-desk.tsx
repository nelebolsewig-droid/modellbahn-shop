"use client";

import { useQueryClient } from "@tanstack/react-query";
import type { Route } from "next";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { ConnectionLamp } from "@/components/admin/connection-lamp";
import { Panel } from "@/components/admin/panel";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { PendingNotice } from "@/components/ui/pending-notice";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  getGetLocationQueryKey,
  getListLocationsQueryKey,
  useGetLocation,
  useListLocations,
  useListPlaceStock,
} from "@/lib/api/generated/admin-inventory/admin-inventory";
import type {
  LocatedPartsOut,
  LocatedUnitOut,
  LocationContentsOut,
  StaffRole,
} from "@/lib/api/generated/model";
import {
  LOCATION_KIND_LABELS,
  UNIT_STATUS_LABELS,
  UNIT_STATUS_TONES,
} from "@/lib/inventory/labels";
import { childKinds, labelCodes, subtree } from "@/lib/inventory/locations";
import { errorMessage } from "@/lib/i18n/problems";
import {
  ADMIN_EVENTS_URL,
  INVENTORY_EVENT_TYPES,
  stockEventOf,
} from "@/lib/realtime/events";
import { useEventStream } from "@/lib/realtime/use-event-stream";

import { MAY_MANAGE_STOCK } from "./inventory-overview";
import { LabelPrinter } from "./label-printer";
import { LocationDeleteDialog, LocationRenameDialog } from "./location-dialogs";
import { LocationGlyph } from "./location-glyph";
import { LocationTree } from "./location-panel";
import { partHref } from "./parts-panels";
import { CountDialog } from "./stock-dialogs";
import {
  SelectAllCheckbox,
  UnitCheckbox,
  UnitSelectionBar,
  useUnitSelection,
  type UnitSelection,
} from "./unit-selection";

/** Whether a stock event touched this location or a place below it. */
function concerns(
  codes: readonly string[],
  contents: LocationContentsOut | undefined,
  code: string,
): boolean {
  if (contents?.location.kind === "site") {
    return true;
  }
  return codes.some((other) => other === code || other.startsWith(`${code}-`));
}

/** One location: where it sits, what lies in it, and the places below it. */
export function LocationDesk({
  code,
  staffRole,
  onStreamClosed,
}: {
  code: string;
  staffRole: StaffRole;
  onStreamClosed: () => void;
}) {
  const queryClient = useQueryClient();
  const router = useRouter();
  const contents = useGetLocation(code);
  // The whole tree, for everything below this place (the contents name the direct children).
  const tree = useListLocations();
  const mayManage = MAY_MANAGE_STOCK.has(staffRole);
  const selection = useUnitSelection(contents.data?.units ?? []);
  const stock = useListPlaceStock({ location_code: code });
  const [booked, setBooked] = useState("");
  const stream = useEventStream({
    url: ADMIN_EVENTS_URL,
    eventTypes: INVENTORY_EVENT_TYPES,
    onMessage(data) {
      const event = stockEventOf(data);
      if (
        event !== null &&
        concerns(event.locationCodes, contents.data, code)
      ) {
        void queryClient.invalidateQueries({
          queryKey: getGetLocationQueryKey(code),
        });
        void queryClient.invalidateQueries({
          queryKey: getListLocationsQueryKey(),
        });
      }
    },
    onClosed: onStreamClosed,
  });

  if (contents.isPending) {
    return <PendingNotice>Der Platz wird geladen …</PendingNotice>;
  }
  if (contents.isError) {
    return (
      <div className="space-y-4">
        <Alert tone="danger" title="Der Platz konnte nicht geladen werden">
          <p>{errorMessage(contents.error)}</p>
        </Alert>
        <Button asChild variant="secondary">
          <Link href="/admin/lager">Zurück zum Lager</Link>
        </Button>
      </div>
    );
  }
  const { location, ancestors, children, units, parts } = contents.data;
  const nested = subtree(tree.data?.items ?? [], location.code);
  const below = nested.length > 0 ? nested : [location, ...children];
  const canHaveChildren = childKinds(location).length > 0;

  return (
    <>
      <nav
        aria-label="Lage im Lager"
        className="flex flex-wrap items-center gap-2 text-small text-ink-secondary"
      >
        <Link href="/admin/lager" className="font-medium hover:text-ink">
          Lager
        </Link>
        {ancestors.map((ancestor) => (
          <span key={ancestor.id} className="flex items-center gap-2">
            <span aria-hidden="true">/</span>
            <Link
              href={`/admin/lager/plaetze/${ancestor.code}` as Route}
              className="font-mono hover:text-ink"
            >
              {ancestor.code}
            </Link>
          </span>
        ))}
      </nav>

      <div className="mt-6 flex flex-wrap items-end justify-between gap-4">
        <div className="flex items-center gap-5">
          <span className="flex size-16 items-center justify-center rounded-md border border-line bg-surface">
            <LocationGlyph kind={location.kind} className="size-9 text-ink" />
          </span>
          <div>
            <p className="label-caps text-ink-tertiary">
              {LOCATION_KIND_LABELS[location.kind]}
            </p>
            <h1 className="mt-1 font-mono text-heading tracking-wide sm:text-title">
              {location.code}
            </h1>
            {location.name ? (
              <p className="mt-1 text-small text-ink-secondary">
                {location.name}
              </p>
            ) : null}
          </div>
        </div>
        <ConnectionLamp state={stream.state} onReconnect={stream.reconnect} />
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        {location.kind !== "site" ? (
          <LabelsDialog codes={labelCodes(below)} title={location.code} />
        ) : null}
        {mayManage &&
        location.holds_goods &&
        (stock.data?.items.length ?? 0) > 0 ? (
          <CountDialog
            title={location.name || location.code}
            rows={(stock.data?.items ?? []).map((line) => ({
              variantId: line.variant_id,
              locationCode: line.location.code,
              expected: line.free + line.reserved,
              counted: line.free + line.reserved,
              label: line.variant?.title ?? line.variant_id,
            }))}
            onDone={setBooked}
            trigger={
              <Button type="button" size="sm" variant="secondary">
                Zählen …
              </Button>
            }
          />
        ) : null}
        {mayManage ? (
          <LocationRenameDialog
            location={location}
            trigger={
              <Button type="button" size="sm" variant="ghost">
                Umbenennen
              </Button>
            }
          />
        ) : null}
        {mayManage ? (
          <LocationDeleteDialog
            location={location}
            places={below.length - 1}
            goods={
              units.length +
              parts.reduce((sum, entry) => sum + entry.quantity, 0)
            }
            onDeleted={() =>
              router.push(
                ancestors.length > 0
                  ? (`/admin/lager/plaetze/${ancestors.at(-1)?.code}` as Route)
                  : "/admin/lager",
              )
            }
            trigger={
              <Button
                type="button"
                size="sm"
                variant="ghost"
                className="text-danger hover:bg-danger-subtle hover:text-danger"
              >
                Entfernen
              </Button>
            }
          />
        ) : null}
      </div>

      <p
        role="status"
        className="text-small font-medium text-success not-empty:mt-4"
      >
        {booked}
      </p>

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-6">
          <Panel
            title={
              units.length === 1
                ? "Inhalt · 1 Stück"
                : `Inhalt · ${units.length} Stück`
            }
            actions={
              units.length > 0 ? (
                <SelectAllCheckbox units={units} selection={selection} />
              ) : null
            }
          >
            {units.length === 0 ? (
              <p className="text-small text-ink-secondary">
                {location.holds_goods
                  ? "Leer. Beim Einlagern diesen Platz scannen, dann die Ware."
                  : "Hier liegt nichts direkt; die Ware liegt in den Plätzen darin."}
              </p>
            ) : (
              <UnitTable
                units={units}
                here={location.code}
                selection={selection}
              />
            )}
            <UnitSelectionBar selection={selection} mayScrap={mayManage} />
          </Panel>
          {parts.length > 0 ? (
            <Panel
              title={`Teile · ${parts.reduce((sum, entry) => sum + entry.quantity, 0)}`}
            >
              <PartTable parts={parts} here={location.code} />
            </Panel>
          ) : null}
        </div>
        {canHaveChildren ? (
          <Panel title="Plätze darin">
            {below.length <= 1 ? (
              <p className="text-small text-ink-secondary">Noch keine.</p>
            ) : (
              <LocationTree items={below.slice(1)} />
            )}
          </Panel>
        ) : null}
      </div>
    </>
  );
}

function UnitTable({
  units,
  here,
  selection,
}: {
  units: readonly LocatedUnitOut[];
  here: string;
  selection: UnitSelection<LocatedUnitOut>;
}) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {units.map((unit) => (
        <li
          key={unit.code}
          className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-baseline gap-x-3 gap-y-1 py-2.5"
        >
          <span className="self-center">
            <UnitCheckbox unit={unit} selection={selection} />
          </span>
          <div className="min-w-0">
            <Link
              href={`/admin/lager/einheiten/${unit.code}` as Route}
              className="font-mono text-small font-medium hover:underline"
            >
              {unit.display_code}
            </Link>
            <p className="truncate text-small text-ink-secondary">
              {unit.title ?? "Unbekanntes Modell"}
              {unit.sku ? (
                <span className="ml-2 font-mono text-hint text-ink-tertiary">
                  {unit.sku}
                </span>
              ) : null}
            </p>
          </div>
          <div className="text-right">
            <StatusBadge tone={UNIT_STATUS_TONES[unit.status]}>
              {UNIT_STATUS_LABELS[unit.status]}
            </StatusBadge>
            <p className="mt-0.5 font-mono text-hint text-ink-tertiary">
              {unit.location_code && unit.location_code !== here
                ? unit.location_code
                : ""}
              {unit.order_number ? ` ${unit.order_number}` : ""}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

function PartTable({
  parts,
  here,
}: {
  parts: readonly LocatedPartsOut[];
  here: string;
}) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {parts.map((entry) => (
        <li
          key={`${entry.part?.part_id ?? "?"}-${entry.location_code ?? ""}`}
          className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4 py-2.5"
        >
          <div className="min-w-0">
            {entry.part ? (
              <Link
                href={partHref(entry.part.part_number)}
                className="block truncate text-small font-medium hover:underline"
              >
                {entry.part.name}
              </Link>
            ) : (
              <p className="text-small">Unbekanntes Teil</p>
            )}
            <p className="truncate font-mono text-hint text-ink-tertiary">
              {entry.part?.part_number}
              {entry.location_code && entry.location_code !== here
                ? ` · ${entry.location_code}`
                : ""}
            </p>
          </div>
          <span className="text-body-lg font-medium tabular-nums">
            {entry.quantity}
          </span>
        </li>
      ))}
    </ul>
  );
}

function LabelsDialog({ codes, title }: { codes: string[]; title: string }) {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button type="button" size="sm">
          {codes.length === 1
            ? "Etikett drucken"
            : `Etiketten drucken (${codes.length})`}
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-2xl">
        <DialogTitle>Etiketten für {title}</DialogTitle>
        <DialogDescription>
          {codes.length === 1
            ? "Das Etikett für diesen Platz."
            : "Für diesen Platz und alle Plätze darin."}
        </DialogDescription>
        <LabelPrinter locationCodes={codes} className="mt-6" />
      </DialogContent>
    </Dialog>
  );
}
