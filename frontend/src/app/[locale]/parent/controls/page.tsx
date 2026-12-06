"use client";

import { useState } from "react";

import { ChildControls } from "@/components/parent/ChildControls";
import { Avatar } from "@/components/ui/Avatar";
import { LIVE } from "@/lib/api/auth";
import { cn } from "@/lib/cn";
import { PROFILES } from "@/lib/demo/data";
import { useFamily } from "@/lib/parent/useFamily";

// Controls for every child, with a segmented child switcher.
export default function ControlsPage() {
  const { children, loading, error } = useFamily();
  const [id, setId] = useState("aarav");
  const child = children.find((c) => c.id === id) ?? children[0] ?? (LIVE ? undefined : PROFILES[0]);

  return (
    <div className="max-w-2xl">
      <h1 className="text-h2 font-bold text-ink lg:text-h1">Controls</h1>
      <div role="tablist" aria-label="Child" className="mt-5 inline-flex rounded-pill border border-line bg-surface p-1">
        {children.map((c) => (
          <button key={c.id} type="button" role="tab" aria-selected={child?.id === c.id} onClick={() => setId(c.id)} className={cn("flex min-h-10 items-center gap-2 rounded-pill px-3 font-semibold", child?.id === c.id ? "bg-ink text-surface" : "text-text-muted")}>
            <Avatar profile={c} size={24} /> {c.name}
          </button>
        ))}
      </div>
      {loading && <p role="status" className="mt-6 text-text-muted">Loading…</p>}
      {error && <p role="alert" className="mt-6 font-semibold text-retry">{error}</p>}
      {child && (
        <div className="mt-6" key={child.id}>
          <ChildControls child={child} />
        </div>
      )}
    </div>
  );
}
