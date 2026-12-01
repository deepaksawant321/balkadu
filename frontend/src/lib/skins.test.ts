import { describe, expect, it } from "vitest";

import { skinFor, supportsDark } from "./skins";

describe("skins", () => {
  it("maps each band to its skin", () => {
    expect(skinFor("5-8")).toBe("sprout");
    expect(skinFor("9-12")).toBe("explorer");
    expect(skinFor("13-17")).toBe("focus");
    expect(skinFor("18+")).toBe("studio");
  });

  it("gives guests and parents the Studio skin", () => {
    expect(skinFor(null)).toBe("studio");
    expect(skinFor(undefined)).toBe("studio");
  });

  it("offers dark mode only on Focus and Studio", () => {
    expect(supportsDark("studio")).toBe(true);
    expect(supportsDark("focus")).toBe(true);
    expect(supportsDark("sprout")).toBe(false);
    expect(supportsDark("explorer")).toBe(false);
  });
});
