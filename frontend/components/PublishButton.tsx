"use client";

import { useEffect, useState } from "react";
import { Check, Send } from "lucide-react";
import {
  getLinkedInStatus,
  LINKEDIN_CONNECT_URL,
  publishPost,
} from "@/lib/api";

const BUTTON =
  "flex items-center gap-2 rounded-md border border-paper-100/20 px-3 py-1.5 text-sm text-paper-100/80 hover:border-pen-600 hover:text-paper-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed";

export function PublishButton({
  postId,
  status,
  onPublished,
  onMessage,
}: {
  postId: number;
  status: string;
  // Called after every publish attempt that reached the server, so the post
  // list picks up the new status.
  onPublished?: () => void | Promise<void>;
  // A 202 detail or 409 reason. Shown by the parent, because this button
  // goes away once the post's status becomes "unconfirmed" or "posted".
  onMessage?: (message: string) => void;
}) {
  // null = still loading the connection status
  const [connected, setConnected] = useState<boolean | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getLinkedInStatus()
      .then((s) => {
        if (!cancelled) setConnected(s.connected);
      })
      .catch(() => {
        if (!cancelled) setConnected(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (status === "posted") {
    return (
      <span className="flex items-center gap-1.5 text-sm text-paper-100/60">
        Posted to LinkedIn ✓
      </span>
    );
  }

  if (connected === null) return null;

  if (!connected) {
    return (
      <a href={LINKEDIN_CONNECT_URL} className={BUTTON}>
        Connect LinkedIn
      </a>
    );
  }

  async function handleConfirm() {
    setError(null);
    setPublishing(true);
    try {
      const result = await publishPost(postId, "linkedin");
      setConfirming(false);
      if (result.kind === "unconfirmed") onMessage?.(result.detail);
      if (result.kind === "conflict") onMessage?.(result.message);
      // A failed list refresh isn't a failed publish: don't report it as one.
      await Promise.resolve(onPublished?.()).catch(() => {});
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish post");
    } finally {
      setPublishing(false);
    }
  }

  if (!confirming) {
    return (
      <button
        onClick={() => {
          setError(null);
          setConfirming(true);
        }}
        className={BUTTON}
      >
        <Send size={14} />
        Post to LinkedIn
      </button>
    );
  }

  return (
    <PublishConfirm
      publishing={publishing}
      error={error}
      onConfirm={handleConfirm}
      onCancel={() => {
        setError(null);
        setConfirming(false);
      }}
    />
  );
}

// The second step of publishing. This button is never a dry run.
export function PublishConfirm({
  publishing,
  error,
  onConfirm,
  onCancel,
}: {
  publishing: boolean;
  error: string | null;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div role="group" aria-label="Confirm publishing" className="flex flex-col items-end gap-1">
      <p className="text-sm text-paper-100">
        This will post to LinkedIn for real.
      </p>
      <div className="flex items-center gap-2">
        <button
          onClick={onConfirm}
          disabled={publishing}
          className="flex items-center gap-2 rounded-md bg-pen-600 px-3 py-1.5 text-sm text-paper-100 hover:bg-pen-600/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <Check size={14} />
          {publishing ? "Posting..." : "Yes, post it"}
        </button>
        <button
          onClick={onCancel}
          disabled={publishing}
          className="rounded-md px-3 py-1.5 text-sm text-paper-100/60 hover:text-paper-100 transition-colors disabled:opacity-50"
        >
          Cancel
        </button>
      </div>
      {error && <p className="text-xs text-redline-500">{error}</p>}
    </div>
  );
}
