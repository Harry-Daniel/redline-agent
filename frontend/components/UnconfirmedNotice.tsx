"use client";

import { useState } from "react";
import { usePostsContext } from "@/lib/postsContext";
import type { ResolveResult } from "@/lib/types";
import { PostUrlForm } from "./PostUrlForm";

const BUTTON =
  "rounded-md border border-paper-100/20 px-3 py-1.5 text-sm text-paper-100/80 hover:border-pen-600 hover:text-paper-100 transition-colors disabled:opacity-50 disabled:cursor-not-allowed";

// Shown instead of the Publish button while a post is "publishing" or
// "unconfirmed": LinkedIn never said whether the post went out, so only the
// user (looking at their profile) can settle it.
export function UnconfirmedNotice({
  postId,
  onResolved,
}: {
  postId: number;
  onResolved?: () => void;
}) {
  const { resolvePublish } = usePostsContext();
  const [pending, setPending] = useState<ResolveResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  // "It posted" needs the LinkedIn URL as evidence, so it opens a URL field
  // first instead of calling the API straight away.
  const [askingForUrl, setAskingForUrl] = useState(false);
  // "It didn't post" makes the post publishable again, so it asks once more.
  const [confirmingNotPosted, setConfirmingNotPosted] = useState(false);

  async function handleResolve(result: ResolveResult, postUrl?: string) {
    setError(null);
    setPending(result);
    try {
      // The backend's 400/409 error text arrives as the thrown message.
      await resolvePublish(postId, result, postUrl);
      onResolved?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to record the result",
      );
    } finally {
      setPending(null);
    }
  }

  return (
    <div className="mx-4 mt-4 rounded-md border border-amber-500/40 bg-amber-500/10 px-4 py-3 sm:mx-6 md:mx-8">
      <p className="text-sm text-paper-100">
        LinkedIn didn&apos;t confirm this post. Check your LinkedIn profile
        before doing anything else.
      </p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        {!askingForUrl && (
          <button
            onClick={() => {
              setError(null);
              setConfirmingNotPosted(false);
              setAskingForUrl(true);
            }}
            disabled={pending !== null}
            className={BUTTON}
          >
            It posted
          </button>
        )}
        {!confirmingNotPosted && (
          <button
            onClick={() => {
              setError(null);
              setAskingForUrl(false);
              setConfirmingNotPosted(true);
            }}
            disabled={pending !== null}
            className={BUTTON}
          >
            It didn&apos;t post
          </button>
        )}
      </div>
      {confirmingNotPosted && (
        <NotPostedConfirm
          pending={pending === "not_posted"}
          onConfirm={() => handleResolve("not_posted")}
          onCancel={() => {
            setError(null);
            setConfirmingNotPosted(false);
          }}
        />
      )}
      {askingForUrl && (
        <div className="mt-3">
          <PostUrlForm
            pending={pending === "posted"}
            onSubmit={(url) => handleResolve("posted", url)}
            onCancel={() => {
              setError(null);
              setAskingForUrl(false);
            }}
          />
        </div>
      )}
      {error && <p className="mt-2 text-xs text-redline-500">{error}</p>}
    </div>
  );
}

export function NotPostedConfirm({
  pending,
  onConfirm,
  onCancel,
}: {
  pending: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="mt-3 space-y-2">
      <p className="text-sm text-paper-100/80">
        Only confirm if you looked at your LinkedIn profile and the post
        isn&apos;t there. It can then be published again, so a mistake here
        means posting it twice.
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <button onClick={onConfirm} disabled={pending} className={BUTTON}>
          {pending ? "Saving..." : "I checked: it didn't post"}
        </button>
        <button
          onClick={onCancel}
          disabled={pending}
          className="rounded-md px-3 py-1.5 text-sm text-paper-100/60 hover:text-paper-100 transition-colors disabled:opacity-50"
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
