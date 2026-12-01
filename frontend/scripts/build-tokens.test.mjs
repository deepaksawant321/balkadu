import { describe, expect, it } from "vitest";

import { build } from "./build-tokens.mjs";

const files = build();
const tokens = files["src/styles/tokens.css"];
const theme = files["src/styles/theme.css"];

describe("design tokens", () => {
  it("defines every variable the Tailwind theme references", () => {
    const defined = new Set([...tokens.matchAll(/(--bk-[\w-]+):/g)].map((m) => m[1]));
    const used = [...theme.matchAll(/var\((--bk-[\w-]+)\)/g)].map((m) => m[1]);
    expect(used.length).toBeGreaterThan(40);
    for (const name of used) expect(defined, name).toContain(name);
  });

  it("uses the next/font variables for the brand families", () => {
    expect(tokens).toContain("--bk-font-body: var(--font-mukta)");
    expect(tokens).toContain("--bk-font-playful: var(--font-baloo)");
  });

  it("scales type per skin and keeps Sprout touch targets large", () => {
    expect(tokens).toMatch(/\[data-skin="sprout"\] \{[^}]*--bk-type-scale: 1\.25;[^}]*--bk-touch-target: 56px;/);
    expect(tokens).toMatch(/\[data-skin="explorer"\] \{[^}]*--bk-type-scale: 1\.125;/);
  });

  it("limits dark mode to Studio and Focus", () => {
    expect(tokens).toContain(':is([data-skin="studio"], [data-skin="focus"])[data-theme="dark"]');
    expect(tokens).not.toMatch(/\[data-skin="sprout"\][^{]*\[data-theme="dark"\]/);
  });

  it("gives Devanagari more line height", () => {
    expect(tokens).toMatch(/:lang\(hi\), :lang\(mr\) \{\s*--bk-leading-mult: 1\.15;/);
  });
});
