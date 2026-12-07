import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { MESSAGES } from "./index";

const SRC = join(__dirname, "../../..");
/** The Stellwerk stays German; generated code and tests carry no shop texts. */
const SKIP = /(^|\/)(admin|generated)(\/|$)|\.test\.tsx?$/;

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (SKIP.test(path)) {
      return [];
    }
    if (statSync(path).isDirectory()) {
      return sourceFiles(path);
    }
    return /\.tsx?$/.test(name) ? [path] : [];
  });
}

/** Every German text the code hands to ``t("…")`` or marks with ``m("…")``. */
function germanTexts(): Set<string> {
  const texts = new Set<string>();
  for (const file of sourceFiles(SRC)) {
    for (const match of readFileSync(file, "utf8").matchAll(/(?<![\w.])[tm]\(\s*("(?:[^"\\\n]|\\.)*")/g)) {
      texts.add(JSON.parse(match[1] ?? '""') as string);
    }
  }
  return texts;
}

const placeholders = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();

describe("translations", () => {
  const texts = germanTexts();

  it("finds the shop's texts", () => {
    expect(texts.size).toBeGreaterThan(500);
  });

  for (const [locale, messages] of Object.entries(MESSAGES)) {
    it(`${locale} translates every text with the same placeholders`, () => {
      const missing = [...texts].filter((german) => !(german in messages));
      expect(missing).toEqual([]);
      const broken = Object.entries(messages).filter(
        ([german, text]) => placeholders(german).join() !== placeholders(text).join(),
      );
      expect(broken).toEqual([]);
    });
  }
});
