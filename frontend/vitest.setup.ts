import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

import { translator } from "@/lib/i18n/locale";

// Vitest runs without globals, so Testing Library cannot register its own cleanup.
afterEach(() => {
  cleanup();
});

// jsdom has no ResizeObserver; Radix measures the hidden input of a radio group inside a form.
class NoopResizeObserver {
  observe(): void {}
  unobserve(): void {}
  disconnect(): void {}
}
globalThis.ResizeObserver ??= NoopResizeObserver;

// Server components read the language from the request's cookies; tests have no request
// and render the German original.
vi.mock("@/lib/i18n/server", () => ({
  getLocale: () => Promise.resolve("de"),
  getT: () => Promise.resolve(translator({})),
}));
