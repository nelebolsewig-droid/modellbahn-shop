import { describe, expect, it } from "vitest";

import { translateUrl } from "./language-menu";

describe("translateUrl", () => {
  it("builds Google's proxy address for the page", () => {
    expect(translateUrl("www.adp-modelle.de", "/katalog?massstab=h0", "cs")).toBe(
      "https://www-adp--modelle-de.translate.goog/katalog?massstab=h0&_x_tr_sl=de&_x_tr_tl=cs&_x_tr_hl=cs",
    );
  });
});
