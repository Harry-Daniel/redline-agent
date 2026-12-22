"use client";

import { useState } from "react";

// The evidence step for marking a post "posted": the LinkedIn URL the user
// checked. Shared by UnconfirmedNotice ("It posted") and the "Mark as posted"
// panel. The parent owns the API call, its pending state and its error text.
export function PostUrlForm({
  pending,
  onSubmit,
  onCancel,
}: {
  pending: boolean;
  onSubmit: (url: string) => void;
  onCancel: () => void;
}) {
  const [url, setUrl] = useState("");
  const trimmedUrl = url.trim();

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    // No API call until there's a non-empty URL.
    if (!trimmedUrl || pending) return;
    onSubmit(trimmedUrl);
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2">
      <input
        type="url"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="Paste the LinkedIn post URL you checked"
        aria-label="LinkedIn post URL"
        autoFocus
        disabled={pending}
        className="min-w-0 flex-1 basis-64 rounded-md border border-paper-100/20 bg-ink-950 px-3 py-1.5 text-sm text-paper-100 placeholder:text-paper-100/40 focus:border-pen-600 focus:outline-none disabled:opacity-50"
      />
      <button
        type="submit"
        disabled={!trimmedUrl || pending}
        className="rounded-md bg-pen-600 px-3 py-1.5 text-sm text-paper-100 hover:bg-pen-600/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
      >
        {pending ? "Saving..." : "Confirm: it posted"}
      </button>
      <button
        type="button"
        onClick={onCancel}
        disabled={pending}
        className="rounded-md px-3 py-1.5 text-sm text-paper-100/60 hover:text-paper-100 transition-colors disabled:opacity-50"
      >
        Cancel
      </button>
    </form>
  );
}
