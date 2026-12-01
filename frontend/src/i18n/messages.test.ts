import { describe, expect, it } from "vitest";

import en from "../../messages/en.json";
import hi from "../../messages/hi.json";
import mr from "../../messages/mr.json";
import { routing } from "./routing";

function keys(obj: object, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    typeof v === "object" && v !== null ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  );
}

describe("message catalogues", () => {
  const catalogues = { en, hi, mr };

  it("exist for every routed locale", () => {
    expect(Object.keys(catalogues).sort()).toEqual([...routing.locales].sort());
  });

  it.each(["hi", "mr"] as const)("%s has exactly the English keys", (locale) => {
    expect(keys(catalogues[locale]).sort()).toEqual(keys(en).sort());
  });

  it.each(["hi", "mr"] as const)("%s strings are not empty", (locale) => {
    const flat = keys(catalogues[locale]);
    for (const k of flat) {
      const v = k.split(".").reduce<unknown>((o, p) => (o as Record<string, unknown>)[p], catalogues[locale]);
      expect(String(v).trim(), k).not.toBe("");
    }
  });
});
