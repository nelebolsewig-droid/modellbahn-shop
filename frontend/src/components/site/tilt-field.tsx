"use client";

import { useRef, type ReactNode } from "react";

/**
 * A list whose tiles lean towards the pointer: writes the pointer's place on the tile
 * under it as --tx/--ty (-1 … 1); the style sheet turns that into the tilt. Touch and
 * reduced motion get no tilt.
 */
export function TiltField({ className, children }: { className?: string; children: ReactNode }) {
  const last = useRef<HTMLElement | null>(null);

  const reset = () => {
    last.current?.style.removeProperty("--tx");
    last.current?.style.removeProperty("--ty");
    last.current = null;
  };

  return (
    <ul
      className={className}
      onPointerLeave={reset}
      onPointerMove={(event) => {
        if (event.pointerType !== "mouse") return;
        const tile = (event.target as HTMLElement).closest<HTMLElement>(".tile");
        if (tile !== last.current) reset();
        if (!tile) return;
        const box = tile.getBoundingClientRect();
        tile.style.setProperty("--tx", (((event.clientX - box.left) / box.width) * 2 - 1).toFixed(2));
        tile.style.setProperty("--ty", (((event.clientY - box.top) / box.height) * 2 - 1).toFixed(2));
        last.current = tile;
      }}
    >
      {children}
    </ul>
  );
}
