import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PhotoMark, finishName } from "./photo-mark";

describe("PhotoMark", () => {
  it("names both finishes when a model comes as kit and finished model", () => {
    render(<PhotoMark finishes={["unpainted", "painted"].map(finishName)} />);
    expect(screen.getByLabelText("adp-Modelle")).toBeInTheDocument();
    expect(screen.getByText("Bausatz · Fertigmodell")).toBeInTheDocument();
  });

  it("shows only the wordmark without a finish", () => {
    const { container } = render(<PhotoMark finishes={[]} />);
    expect(container.textContent).toBe("adp-Modelle");
  });
});

describe("PhotoMark of a partner", () => {
  it("shows the partner's logo instead of adp's wordmark", () => {
    render(<PhotoMark finishes={[]} partner="vehicle-world" />);
    expect(screen.getByRole("img", { name: "Vehicle World" })).toHaveAttribute("src", "/partner/vehicle-world.webp");
    expect(screen.queryByLabelText("adp-Modelle")).not.toBeInTheDocument();
  });
});
