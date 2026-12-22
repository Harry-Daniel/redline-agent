"use client";

import { useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Check, Target, TriangleAlert } from "lucide-react";
import type { GoalConstraints, GoalResponse, Post } from "@/lib/types";
import { usePostsContext } from "@/lib/postsContext";
import { StepDetail, truncate } from "./StepDetail";

// Goal-driven mode: the user states a goal (with optional measurable limits),
// the backend writes/edits the draft and code checks it after each edit.
// This panel never publishes: the Publish button in the post header and
// Assistant mode stay the only ways to post.
export function GoalPanel({
  activePost,
  draftText,
  header,
}: {
  activePost: Post | null;
  draftText: string;
  header?: ReactNode;
}) {
  const router = useRouter();
  const { submitGoal, goalResultFor } = usePostsContext();
  const [goal, setGoal] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // On the new-draft screen, a run that created no post has no post id to be
  // stored under in the context, so it's kept here instead.
  const [draftScreenResult, setDraftScreenResult] =
    useState<GoalResponse | null>(null);

  const result = activePost ? goalResultFor(activePost.id) : draftScreenResult;
  const canSend = goal.trim().length > 0;

  async function handleSend() {
    if (!canSend) return;
    setError(null);
    setDraftScreenResult(null);
    setLoading(true);
    try {
      if (activePost) {
        await submitGoal({ goal, postId: activePost.id }, activePost.current_text);
        setGoal("");
        setLoading(false);
      } else {
        const hasDraft = draftText.trim().length > 0;
        // null: if a post is created, diff against its original text.
        const response = await submitGoal(
          hasDraft ? { goal, draft: draftText } : { goal },
          null,
        );
        if (response.post) {
          router.push(`/posts/${response.post.id}`);
        } else {
          setDraftScreenResult(response);
          setGoal("");
          setLoading(false);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "The goal request failed");
      setLoading(false);
    }
  }

  return (
    <div className="border-t border-paper-100/10 bg-ink-800 px-4 py-3 space-y-3 sm:px-6 md:px-8 md:py-4">
      {header}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <textarea
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          disabled={loading}
          aria-label="Goal"
          placeholder="e.g. Write a post announcing my new tool. Under 60 words, no hashtags."
          rows={2}
          className="flex-1 resize-none rounded-md bg-ink-950 px-3 py-2 text-sm text-paper-100 placeholder:text-paper-100/40 focus:outline-none focus:ring-1 focus:ring-pen-600 disabled:opacity-60"
        />
        <button
          onClick={handleSend}
          disabled={!canSend || loading}
          className="flex items-center justify-center gap-2 rounded-md bg-pen-600 px-4 py-2 text-sm text-paper-100 disabled:opacity-40 sm:justify-start"
        >
          <Target size={16} />
          {loading ? "Working..." : "Send"}
        </button>
      </div>

      {loading && (
        <p className="text-xs text-paper-100/50">
          The model runs locally, so this can take a minute or more.
        </p>
      )}

      {error && <p className="text-sm text-redline-500">{error}</p>}

      {result && !loading && <GoalResult result={result} />}
    </div>
  );
}

const NEEDS_REVIEW = "Needs your review";

function OutcomeBanner({ result }: { result: GoalResponse }) {
  const reply = result.reply ? (
    <p className="mt-1 text-sm text-paper-100/90 whitespace-pre-wrap">
      {result.reply}
    </p>
  ) : null;

  if (result.outcome === "passed") {
    return (
      <div role="status" className="rounded-md border border-paper-100/15 bg-paper-100/5 px-3 py-2">
        <p className="flex items-center gap-1.5 text-sm text-paper-100">
          <Check size={14} className="text-paper-100/70" />
          Passed the checks
          <span className="text-xs text-paper-100/50">
            (length, hashtags, emojis)
          </span>
        </p>
        {reply}
      </div>
    );
  }

  if (result.outcome === "unchecked") {
    return (
      <div role="status" className="px-1">
        <p className="text-sm text-paper-100/60">Not checked</p>
        {reply}
      </div>
    );
  }

  // max_tweaks, no_change, step_limit, model_stopped, and any outcome the
  // backend adds later: never imply the draft is fine.
  return (
    <div role="status" className="rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-2">
      <p className="flex items-center gap-1.5 text-sm text-amber-500">
        <TriangleAlert size={14} />
        {NEEDS_REVIEW}
      </p>
      {reply}
    </div>
  );
}

function constraintLabels(constraints: GoalConstraints): string[] {
  const labels: string[] = [];
  if (typeof constraints.max_words === "number") {
    labels.push(`≤ ${constraints.max_words} words`);
  }
  if (typeof constraints.min_words === "number") {
    labels.push(`≥ ${constraints.min_words} words`);
  }
  if (constraints.no_hashtags) labels.push("no hashtags");
  if (constraints.no_emojis) labels.push("no emojis");
  return labels;
}

function GoalResult({ result }: { result: GoalResponse }) {
  const limits = constraintLabels(result.constraints ?? {});
  // Number only the edit steps; checks sit between them unnumbered.
  const editNumbers = result.steps.map(
    (_, i) =>
      result.steps.slice(0, i + 1).filter((s) => s.tool !== "check_post")
        .length,
  );

  return (
    <div className="max-h-80 overflow-y-auto space-y-3 rounded-md bg-ink-950 px-3 py-2">
      <OutcomeBanner result={result} />

      <p className="text-xs text-paper-100/70">
        Tone and facts aren&apos;t checked, only length, hashtags and emojis.
        Read the draft before you post it.
      </p>

      {limits.length > 0 ? (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs text-paper-100/50">Limits checked:</span>
          {limits.map((label) => (
            <span
              key={label}
              className="rounded-full border border-paper-100/15 px-2 text-xs leading-5 text-paper-100/80"
            >
              {label}
            </span>
          ))}
        </div>
      ) : (
        <p className="text-xs text-paper-100/50">
          No measurable limits found, so this draft was not checked.
        </p>
      )}

      {result.post && (
        <p className="text-xs text-paper-100/70">
          Review the draft, then publish it with the Publish button.
        </p>
      )}

      <details open className="text-xs text-paper-100/70">
        <summary className="cursor-pointer text-paper-100/50 hover:text-paper-100">
          What happened ({result.steps.length}{" "}
          {result.steps.length === 1 ? "step" : "steps"})
        </summary>
        {result.steps.length === 0 ? (
          <p className="mt-2 text-paper-100/40">No tools were used.</p>
        ) : (
          <ol className="mt-2 space-y-3">
            {result.steps.map((step, i) => {
              if (step.tool === "check_post") {
                return (
                  <li key={i}>
                    <CheckRow result={step.result} />
                  </li>
                );
              }
              return (
                <li key={i} className="space-y-1">
                  <StepDetail
                    label={`${editNumbers[i]}. ${step.tool}`}
                    args={step.args}
                    result={step.result}
                  />
                </li>
              );
            })}
          </ol>
        )}
      </details>
    </div>
  );
}

// An automatic check run by code after an edit (not a model tool call).
function CheckRow({ result }: { result: string }) {
  const passed = result.startsWith("Check passed");
  return (
    <p
      className={`flex items-start gap-1.5 whitespace-pre-wrap break-words ${
        passed ? "text-paper-100/50" : "text-amber-500"
      }`}
    >
      {passed ? (
        <Check size={12} className="mt-0.5 shrink-0" aria-label="Passed" />
      ) : (
        <TriangleAlert size={12} className="mt-0.5 shrink-0" aria-label="Failed" />
      )}
      {truncate(result)}
    </p>
  );
}
