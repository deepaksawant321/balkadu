import { cn } from "@/lib/cn";
import type { Profile } from "@/lib/demo/data";

const TONES: Record<string, string> = {
  priya: "bg-ink text-surface",
  aarav: "bg-success-soft text-success",
  meera: "bg-marigold-soft text-marigold-text",
  riya: "bg-info-soft text-info",
};

export function Avatar({ profile, size = 40, className }: { profile: Pick<Profile, "id" | "initial">; size?: number; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn("inline-grid shrink-0 place-items-center rounded-pill font-display font-bold", TONES[profile.id] ?? "bg-ink-soft text-ink", className)}
      style={{ width: size, height: size, fontSize: size * 0.42 }}
    >
      {profile.initial}
    </span>
  );
}
