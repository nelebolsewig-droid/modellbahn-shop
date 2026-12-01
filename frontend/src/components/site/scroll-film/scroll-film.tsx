"use client";

import { useEffect, useRef, type ReactNode } from "react";

import { startFilm } from "./film-driver";

import "./scroll-film.css";

const IMAGES = "/startseite/edk6";

/**
 * The assemblies of the EDK 6 from bottom to top, with their size in H0. `x`/`y` is where
 * each one ends up in the exploded view (% of the picture): the stack opens from the bottom
 * up along the crane's axis, the jib rides with the assembly `rides` and slides out along
 * the track. `tag` is where its number
 * sits in the picture (%).
 */
const PARTS = [
  { file: "drehgestell-hinten", name: "Drehgestell hinten", size: "30,9 × 34,9 × 8,7 mm", x: 0, y: 5, tag: [14, 72] },
  { file: "drehgestell-vorn", name: "Drehgestell vorn", size: "30,9 × 34,9 × 8,7 mm", x: 0, y: 5, tag: [50, 75] },
  { file: "unterwagen", name: "Unterwagen", size: "96,9 × 37,0 × 14,3 mm", x: 0, y: -4, tag: [54, 70] },
  { file: "grundplatte", name: "Grundplatte", size: "49,3 × 36,6 × 13,1 mm", x: 0, y: -14, tag: [45, 68] },
  { file: "gehaeuse", name: "Gehäuse", size: "53,0 × 41,0 × 42,2 mm", x: 0, y: -27, tag: [18, 60] },
  { file: "ausleger", name: "Knickausleger", size: "141,5 × 29,9 × 188,4 mm", x: 17, y: -8, rides: 3, tag: [55, 44] },
  { file: "seilklappe", name: "Seilklappe", size: "7,4 × 21,6 × 3,4 mm", x: 0, y: -38, tag: [40, 54] },
] as const;

/**
 * The start of the start page as a scroll film (ADR 0030), one pinned stage: the EDK 6
 * stands beside the headline, comes closer with the first scroll, then moves down and opens
 * from the bottom up into its seven assemblies while the list of parts takes the headline's place.
 * `actions` are the calls to action under the headline.
 *
 * The pictures are renderings of the workshop's own print files. They are decorative
 * plain <img>: the layers must stay pixel-identical to lie exactly on top of each other.
 */
export function ScrollFilm({ actions }: { actions: ReactNode }) {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => (root.current ? startFilm(root.current) : undefined), []);

  /* eslint-disable @next/next/no-img-element -- see above: layers that must not be re-encoded */
  return (
    <div ref={root} className="film">
      <div className="progress" data-film="progress" aria-hidden="true" />

      <section className="pin f-zerlegen" data-film="zerlegen" aria-labelledby="film-zerlegen">
        <div className="stage">
          <div className="word" data-film="word" aria-hidden="true">
            EDK 6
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
              alt="Eisenbahndrehkran EDK 6 mit mandarinfarbenem Führerhaus und dunklem Gitterausleger auf einem Stück Schottergleis; beim Scrollen zerlegt er sich in seine sieben Baugruppen"
            />
            {/* Behind the assemblies: the axis shows only in the gaps between them. */}
            <div className="axis" data-film="axis" aria-hidden="true" />
            {PARTS.map((part) => (
              <img
                key={part.file}
                className="layer"
                data-x={part.x}
                data-y={part.y}
                data-rides={"rides" in part ? part.rides : undefined}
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
              0 von 7 Baugruppen gelöst
            </p>
            <h2 id="film-zerlegen">
              Sieben Teile.
              <br />
              Ein Kran.
            </h2>
            <ol data-film="partList">
              {/* From the top of the crane down; the assemblies come off from the bottom up. */}
              {PARTS.toReversed().map((part) => (
                <li key={part.file}>
                  <b>{part.name}</b>
                  <span>{part.size}</span>
                </li>
              ))}
            </ol>
          </div>
          <div className="hero-copy" data-film="heroCopy">
            <p className="eyebrow">Seit 1992 · Handarbeit aus Deutschland</p>
            <h1>Kleine Serie. Großer Auftritt.</h1>
            <p>
              Fahrzeugmodelle für Sammler und Modellbahner. Lkw, Autokrane und Schienenfahrzeuge im Maßstab N
              bis 0.
            </p>
            {actions}
          </div>
          <div className="hint" data-film="hint" aria-hidden="true">
            <i />
            Scrollen
          </div>
        </div>
      </section>
    </div>
  );
  /* eslint-enable @next/next/no-img-element */
}
