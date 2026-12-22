"use client";

import { useState } from "react";
import { usePostsContext } from "@/lib/postsContext";
import { PostUrlForm } from "./PostUrlForm";

// Opened by "Mark as posted": a post only becomes "posted" with evidence, so
// this asks for the LinkedIn URL and resolves through the backend rather than
// writing the status directly.
export function MarkPostedPanel({
  postId,
  onClose,
}: {
  postId: number;
  onClose: () => void;
}) {
  const { resolvePublish } = usePostsContext();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(url: string) {
    setError(null);
    setPending(true);
    try {
      // The backend's 400/409 error text arrives as the thrown message.
      await resolvePublish(postId, "posted", url);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to mark as posted",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="mx-4 mt-4 rounded-md border border-paper-100/10 bg-ink-800 px-4 py-3 sm:mx-6 md:mx-8">
      <p className="mb-3 text-sm text-paper-100/80">
        Paste the link to this post on LinkedIn to mark it as posted.
      </p>
      <PostUrlForm pending={pending} onSubmit={handleSubmit} onCancel={onClose} />
      {error && <p className="mt-2 text-xs text-redline-500">{error}</p>}
    </div>
  );
}
