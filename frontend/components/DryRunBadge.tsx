"use client";

import { useEffect, useState } from "react";
import { getAgentConfig } from "@/lib/api";

export function DryRunBadge() {
  // null = still loading, or the request failed: render nothing rather than
  // guess which mode the backend is in.
  const [dryRun, setDryRun] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;
    getAgentConfig()
      .then((config) => {
        if (!cancelled) setDryRun(config.dry_run);
      })
      .catch(() => {
        if (!cancelled) setDryRun(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return dryRun === null ? null : <DryRunLabel dryRun={dryRun} />;
}

// The setting covers the assistant only, so both labels say so: the "Post to
// LinkedIn" button in the header posts for real either way.
export function DryRunLabel({ dryRun }: { dryRun: boolean }) {
  return dryRun ? (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/30 bg-amber-400/10 px-2.5 py-0.5 text-xs text-amber-300">
      <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
      Dry run: the assistant will not post for real. The Post to LinkedIn
      button still does.
    </span>
  ) : (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-redline-500/40 bg-redline-500/15 px-2.5 py-0.5 text-xs font-medium text-redline-500">
      <span className="h-1.5 w-1.5 rounded-full bg-redline-500" />
      LIVE: the assistant can publish to LinkedIn
    </span>
  );
}
