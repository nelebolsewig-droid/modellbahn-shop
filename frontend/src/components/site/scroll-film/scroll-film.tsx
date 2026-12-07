"use client";

import { useEffect, useRef, type ReactNode } from "react";

import { startFilm } from "./film-driver";

import "./scroll-film.css";
import { useT } from "@/lib/i18n/client";
import { m } from "@/lib/i18n/locale";

const IMAGES = "/startseite/edk6";

/**
 * The assemblies of the EDK 6 from bottom to top, with their size in H0. `x`/`y` is where
 * each one moves to in the exploded view (% of the picture): the stack lifts straight up
 * along the crane's axis, the jib slides out along the track. The track stays where it is;
 * the two bogies lift off it together, last of all. `tag` is where its number
 * sits in the picture (%).
 */
const PARTS = [
  { file: "drehgestell-hinten", name: m("Drehgestell hinten"), size: "30,9 × 34,9 × 8,7 mm", x: 0, y: -9, tag: [14, 72] },
  { file: "drehgestell-vorn", name: m("Drehgestell vorn"), size: "30,9 × 34,9 × 8,7 mm", x: 0, y: -9, tag: [50, 75] },
  { file: "unterwagen", name: m("Unterwagen"), size: "96,9 × 37,0 × 14,3 mm", x: 0, y: -17, tag: [54, 70] },
  { file: "grundplatte", name: m("Grundplatte"), size: "49,3 × 36,6 × 13,1 mm", x: 0, y: -27, tag: [45, 68] },
  { file: "gehaeuse", name: m("Gehäuse"), size: "53,0 × 41,0 × 42,2 mm", x: 0, y: -40, tag: [18, 60] },
  { file: "ausleger", name: m("Knickausleger"), size: "141,5 × 29,9 × 188,4 mm", x: 17, y: -21, tag: [55, 44] },
  { file: "seilklappe", name: m("Seilklappe"), size: "7,4 × 21,6 × 3,4 mm", x: 0, y: -51, tag: [40, 54] },
] as const;

/**
 * The start of the start page as a scroll film (ADR 0030), one pinned stage: the EDK 6
 * stands beside the headline, comes closer with the first scroll, then moves down and takes
 * itself apart from the top down into its seven assemblies while the list of parts takes the headline's place.
 * `actions` are the calls to action under the headline.
 *
 * The pictures are renderings of the workshop's own print files. They are decorative
 * plain <img>: the layers must stay pixel-identical to lie exactly on top of each other.
 */
export function ScrollFilm({ actions }: { actions: ReactNode }) {
  const t = useT();
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => (root.current ? startFilm(root.current) : undefined), []);

  /* eslint-disable @next/next/no-img-element -- see above: layers that must not be re-encoded */
  return (
    <div ref={root} className="film">
      <div className="progress" data-film="progress" aria-hidden="true" />

      <section className="pin f-zerlegen" data-film="zerlegen" aria-labelledby="film-zerlegen">
        <div className="stage">
          <div className="word" data-film="word" aria-hidden="true">
            {t("EDK 6")}
          </div>
          <div className="frame-marks" aria-hidden="true" />
          <div className="kit" data-film="kit">
            <div className="glow" data-film="glow" aria-hidden="true" />
            <img className="base" data-film="base" src={`${IMAGES}/gleis.webp`} width={1000} height={1000} alt="" />
            <img
              className="whole"
              data-film="whole"
              src={`${IMAGES}/szene.webp`}
              width={1000}
              height={1000}
              fetchPriority="high"
              alt={t("Eisenbahndrehkran EDK 6 mit mandarinfarbenem Führerhaus und dunklem Gitterausleger auf einem Stück Schottergleis; beim Scrollen zerlegt er sich in seine sieben Baugruppen")}
            />
            {/* Behind the assemblies: the axis shows only in the gaps between them. */}
            <div className="axis" data-film="axis" aria-hidden="true" />
            {PARTS.map((part) => (
              <img
                key={part.file}
                className="layer"
                data-x={part.x}
                data-y={part.y}
                src={`${IMAGES}/${part.file}.webp`}
                width={1000}
                height={1000}
                alt=""
              />
            ))}
            {PARTS.map((part, index) => (
              <div key={part.file} className="tag" aria-hidden="true">
                <b style={{ left: `${part.tag[0]}%`, top: `${part.tag[1]}%` }}>{PARTS.length - index}</b>
              </div>
            ))}
          </div>
          <div className="parts" data-film="parts">
            <p className="count" data-film="count" aria-hidden="true">
              {t("0 von 7 Baugruppen gelöst")}
            </p>
            <h2 id="film-zerlegen">
              {t("Sieben Teile.")}
              <br />
              {t("Ein Kran.")}
            </h2>
            <ol data-film="partList">
              {/* From the top of the crane down: the order in which the assemblies come off. */}
              {PARTS.toReversed().map((part) => (
                <li key={part.file}>
                  <b>{t(part.name)}</b>
                  <span>{part.size}</span>
                </li>
              ))}
            </ol>
          </div>
          <div className="hero-copy" data-film="heroCopy">
            <p className="eyebrow">{t("Seit 1992 · Handarbeit aus Deutschland")}</p>
            <h1>{t("Kleine Serie. Großer Auftritt.")}</h1>
            <p>
              {t("Fahrzeugmodelle für Sammler und Modellbahner. Lkw, Autokrane und Schienenfahrzeuge im Maßstab N bis 0.")}
            </p>
            {actions}
          </div>
          <div className="hint" data-film="hint" aria-hidden="true">
            <i />
            {t("Scrollen")}
          </div>
        </div>
      </section>
    </div>
  );
  /* eslint-enable @next/next/no-img-element */
}
