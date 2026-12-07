import Link from "next/link";

import { SignalLamp } from "@/components/ui/signal-lamp";
import type { FairOut } from "@/lib/api/generated/model";
import { countdown, dateBlock, todayInGermany } from "@/lib/site/fairs";
import { getT } from "@/lib/i18n/server";

/**
 * The start page's pointer to the next fair, as one line: the fairs have their own
 * page ("Termine"), so here only when, what and where, and the way there.
 */
export async function NextFair({ fair }: { fair: FairOut }) {
  const t = await getT();
  const soon = countdown(fair, todayInGermany(), t);
  const block = dateBlock(fair, t);
  return (
    <aside aria-labelledby="naechste-messe" className="border-t border-line bg-stage">
      <Link
        href="/termine"
        className="group mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-1 px-5 py-4 text-small sm:px-8"
      >
        <span className="flex items-center gap-2 label-caps text-accent">
          <SignalLamp color="blue" blinking={countdown(fair, todayInGermany()) === "Heute geöffnet"} />
          {[t("Nächste Messe"), soon].filter(Boolean).join(" · ")}
        </span>
        <span id="naechste-messe" className="min-w-0 font-medium">
          <span className="sr-only">{fair.when}: </span>
          <span aria-hidden="true" className="tabular-nums">
            {block.days} {block.months}
          </span>{" "}
          · {fair.name}, {fair.city}
          {fair.booth ? ` · Stand ${fair.booth}` : ""}
        </span>
        <span className="ml-auto font-medium text-accent group-hover:underline">{t("Alle Termine →")}</span>
      </Link>
    </aside>
  );
}
