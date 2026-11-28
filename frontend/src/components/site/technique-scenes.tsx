import type { CSSProperties } from "react";

import { cn } from "@/lib/utils";

import "./technique-scenes.css";

/** Isometric projection: x runs to the lower right, y to the lower left, z up. */
function iso(x: number, y: number, z: number): string {
  return `${((x - y) * 0.866).toFixed(1)},${((x + y) * 0.5 - z).toFixed(1)}`;
}

function points(corners: readonly (readonly [number, number, number])[]): string {
  return corners.map(([x, y, z]) => iso(x, y, z)).join(" ");
}

type BoxProps = { at: readonly [number, number, number]; size: readonly [number, number, number]; className?: string };

/** A cuboid with its three visible faces; the material class sets their shades. */
function Box({ at: [x, y, z], size: [w, d, h], className }: BoxProps) {
  const x2 = x + w;
  const y2 = y + d;
  const z2 = z + h;
  return (
    <g className={className}>
      <polygon className="left" points={points([[x, y2, z2], [x2, y2, z2], [x2, y2, z], [x, y2, z]])} />
      <polygon className="right" points={points([[x2, y, z2], [x2, y2, z2], [x2, y2, z], [x2, y, z]])} />
      <polygon className="top" points={points([[x, y, z2], [x2, y, z2], [x2, y2, z2], [x, y2, z2]])} />
    </g>
  );
}

/** A flat outline in a horizontal plane. */
function flat(x: number, y: number, w: number, d: number, z: number): string {
  return points([[x, y, z], [x + w, y, z], [x + w, y + d, z], [x, y + d, z]]);
}

/** Layers of the print, from the build plate downwards: [inset, height]. */
const LAYERS = [
  [0, 6],
  [0, 6],
  [0, 6],
  [0, 6],
  [3, 5],
  [6, 4],
] as const;
const PLATE_Z = 74;
const SUPPORT = 6;
const RISE = PLATE_Z - 22;
const PRINT_HEIGHT = LAYERS.reduce((sum, [, height]) => sum + height, SUPPORT);

/** Each layer with its lower edge and the share of the print that is done before it. */
const SLABS = LAYERS.map(([inset, height], index) => {
  const above = LAYERS.slice(0, index).reduce((sum, [, h]) => sum + h, SUPPORT);
  return { inset, height, z: PLATE_Z - above - height, start: 18 + (34 * above) / PRINT_HEIGHT };
});

/** A resin printer: the build plate lifts the part out of the vat, layer by layer. */
export function PrintScene({ className }: { className?: string }) {
  return (
    <div className={cn("scene", className)} style={{ "--rise": `${RISE}px` } as CSSProperties}>
      <svg viewBox="-128 -112 256 196" aria-hidden="true">
        <polygon className="shadow" points={flat(10, 10, 66, 66, 0)} />
        <Box className="m-body" at={[0, 0, 0]} size={[64, 64, 16]} />
        <Box className="m-orange" at={[46, 64, 5]} size={[10, 0.01, 6]} />
        <Box className="m-steel" at={[27, 3, 16]} size={[10, 7, 88]} />
        <Box className="m-steel" at={[10, 12, 16]} size={[44, 44, 6]} />
        <polygon className="m-resin top" points={flat(13, 15, 38, 38, 22)} />
        <g className="rise">
          {[18, 26, 34, 42].flatMap((sx) =>
            [24, 34, 44].map((sy) => (
              <line
                key={`${sx}-${sy}`}
                className="support layer"
                style={{ animationRange: "cover 18% cover 22%" }}
                {...line([sx, sy, PLATE_Z], [sx, sy, PLATE_Z - SUPPORT])}
              />
            )),
          )}
          {SLABS.map(({ inset, height, z, start }) => (
            <g key={z} className="layer" style={{ animationRange: `cover ${start.toFixed(1)}% cover ${(start + 3).toFixed(1)}%` }}>
              <Box className="m-part" at={[16 + inset, 20, z]} size={[28 - inset * 2, 28, height]} />
            </g>
          ))}
          <Box className="m-steel" at={[14, 16, PLATE_Z]} size={[36, 36, 4]} />
          <Box className="m-body" at={[28, 10, PLATE_Z + 4]} size={[8, 26, 5]} />
        </g>
        <g className="hood">
          <polygon className="left" points={points([[1, 63, 110], [63, 63, 110], [63, 63, 16], [1, 63, 16]])} />
          <polygon className="right" points={points([[63, 1, 110], [63, 63, 110], [63, 63, 16], [63, 1, 16]])} />
          <polygon className="top" points={flat(1, 1, 62, 62, 110)} />
          <polygon className="gloss" points={points([[8, 63, 104], [16, 63, 104], [16, 63, 40], [8, 63, 56]])} />
        </g>
      </svg>
    </div>
  );
}

function line(from: readonly [number, number, number], to: readonly [number, number, number]) {
  const [x1, y1] = iso(...from).split(",");
  const [x2, y2] = iso(...to).split(",");
  return { x1, y1, x2, y2 };
}

/** The side wall of a wagon with three windows, as closed outlines in the plane z. */
function wall(x: number, y: number, z: number): string {
  const frame = `M${iso(x, y, z)} L${iso(x + 44, y, z)} L${iso(x + 44, y + 18, z)} L${iso(x, y + 18, z)} Z`;
  const windows = [5, 18, 31].map(
    (wx) =>
      `M${iso(x + wx, y + 4, z)} L${iso(x + wx + 8, y + 4, z)} L${iso(x + wx + 8, y + 11, z)} L${iso(x + wx, y + 11, z)} Z`,
  );
  return [frame, ...windows].join(" ");
}

/** A laser cutter: the head cuts a wagon wall out of a sheet, the finished one lifts off. */
export function LaserScene({ className }: { className?: string }) {
  const lift = 20;
  return (
    <div className={cn("scene", className)} style={{ "--lift": `${lift}px` } as CSSProperties}>
      <svg viewBox="-80 -50 196 150" aria-hidden="true">
        <polygon className="shadow" points={flat(4, 8, 112, 72, 0)} />
        <Box className="m-body" at={[-8, -4, 0]} size={[116, 72, 6]} />
        <Box className="m-steel" at={[-8, -4, 6]} size={[5, 72, 5]} />
        <Box className="m-steel" at={[-8, 14, 11]} size={[5, 7, 21]} />
        <Box className="m-wood" at={[4, 4, 6]} size={[92, 56, 3]} />
        <path className="cut" pathLength={1} d={wall(46, 8, 9)} />
        <polygon className="m-hole top" points={flat(10, 36, 44, 18, 9)} />
        <Box className="m-steel" at={[103, -4, 6]} size={[5, 72, 5]} />
        <Box className="m-steel" at={[103, 14, 11]} size={[5, 7, 21]} />
        <Box className="m-steel" at={[-8, 14, 32]} size={[116, 7, 6]} />
        <line className="beam" {...line([68, 26, 30], [68, 26, 9])} />
        <circle className="glow" r="4.5" cx={iso(68, 26, 9).split(",")[0]} cy={iso(68, 26, 9).split(",")[1]} />
        <circle className="spark" r="2" cx={iso(68, 26, 9).split(",")[0]} cy={iso(68, 26, 9).split(",")[1]} />
        <Box className="m-steel" at={[66, 24, 26]} size={[4, 4, 5]} />
        <Box className="m-orange" at={[62, 21, 31]} size={[12, 9, 14]} />
        <g className="lift">
          <path className="m-wood left" d={`M${iso(10, 54, 9 + lift)} L${iso(54, 54, 9 + lift)} L${iso(54, 54, 6 + lift)} L${iso(10, 54, 6 + lift)} Z`} />
          <path className="m-wood right" d={`M${iso(54, 36, 9 + lift)} L${iso(54, 54, 9 + lift)} L${iso(54, 54, 6 + lift)} L${iso(54, 36, 6 + lift)} Z`} />
          <path className="m-wood top" fillRule="evenodd" d={wall(10, 36, 9 + lift)} />
        </g>
      </svg>
    </div>
  );
}
