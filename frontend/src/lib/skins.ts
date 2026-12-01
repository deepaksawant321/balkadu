// One brand, four experiences (DESIGN_SYSTEM §7). The skin follows the active profile's band
// and is set as data-skin on <html>.
export type Band = "5-8" | "9-12" | "13-17" | "18+";
export type Skin = "sprout" | "explorer" | "focus" | "studio";

const BY_BAND: Record<Band, Skin> = { "5-8": "sprout", "9-12": "explorer", "13-17": "focus", "18+": "studio" };

/** Guests, parents and adults get Studio. */
export function skinFor(band: Band | null | undefined): Skin {
  return band ? BY_BAND[band] : "studio";
}

/** Dark mode is only offered on Focus and Studio; Sprout and Explorer stay light in the MVP. */
export function supportsDark(skin: Skin): boolean {
  return skin === "focus" || skin === "studio";
}
