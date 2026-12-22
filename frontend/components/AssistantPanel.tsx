"use client";

import { useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Sparkles } from "lucide-react";
import type { AgentResponse, Post } from "@/lib/types";
import { usePostsContext } from "@/lib/postsContext";
import { DryRunBadge } from "./DryRunBadge";
import { StepDetail } from "./StepDetail";

export function AssistantPanel({
  activePost,
  draftText,
  header,
}: {
  activePost: Post | null;
  draftText: string;
  header?: ReactNode;
}) {
  const router = useRouter();
  const { submitAgent, agentResultFor } = usePostsContext();
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // On the new-draft screen, a reply that created no post has no post id to
  // be stored under in the context, so it's kept here instead.
  const [draftScreenResult, setDraftScreenResult] =
    useState<AgentResponse | null>(null);

  const result = activePost
    ? agentResultFor(activePost.id)
    : draftScreenResult;
  const canSend = message.trim().length > 0;

  async function handleSend() {
    if (!canSend) return;
    setError(null);
    setDraftScreenResult(null);
    setLoading(true);
    try {
      if (activePost) {
        await submitAgent(
          { message, postId: activePost.id },
          activePost.current_text,
        );
        setMessage("");
        setLoading(false);
      } else {
        const hasDraft = draftText.trim().length > 0;
        const response = await submitAgent(
          hasDraft ? { message, draft: draftText } : { message },
          hasDraft ? draftText : null,
        );
        if (response.post) {
          router.push(`/posts/${response.post.id}`);
        } else {
          setDraftScreenResult(response);
          setMessage("");
          setLoading(false);
        }
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "The assistant request failed",
      );
      setLoading(false);
    }
  }

  return (
    <div className="border-t border-paper-100/10 bg-ink-800 px-4 py-3 space-y-3 sm:px-6 md:px-8 md:py-4">
      {header}
      <DryRunBadge />
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <textarea
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          disabled={loading}
          placeholder={
            activePost
              ? "Ask the assistant to do something with this post..."
              : "Try: write a post announcing my new tool"
          }
          rows={2}
          className="flex-1 resize-none rounded-md bg-ink-950 px-3 py-2 text-sm text-paper-100 placeholder:text-paper-100/40 focus:outline-none focus:ring-1 focus:ring-pen-600 disabled:opacity-60"
        />
        <button
          onClick={handleSend}
          disabled={!canSend || loading}
          className="flex items-center justify-center gap-2 rounded-md bg-pen-600 px-4 py-2 text-sm text-paper-100 disabled:opacity-40 sm:justify-start"
        >
          <Sparkles size={16} />
          {loading ? "Thinking..." : "Send"}
        </button>
      </div>

      {loading && (
        <p className="text-xs text-paper-100/50">
          The model runs locally, so this can take a minute or more.
        </p>
      )}

      {error && <p className="text-sm text-redline-500">{error}</p>}

      {result && !loading && <AgentResult result={result} />}
    </div>
  );
}

function AgentResult({ result }: { result: AgentResponse }) {
  return (
    <div className="max-h-64 overflow-y-auto space-y-2 rounded-md bg-ink-950 px-3 py-2">
      <p className="text-sm text-paper-100/90 whitespace-pre-wrap">
        {result.reply}
      </p>
      <details className="text-xs text-paper-100/70">
        <summary className="cursor-pointer text-paper-100/50 hover:text-paper-100">
          What the assistant did ({result.steps.length}{" "}
          {result.steps.length === 1 ? "step" : "steps"})
        </summary>
        {result.steps.length === 0 ? (
          <p className="mt-2 text-paper-100/40">No tools were used.</p>
        ) : (
          <ol className="mt-2 space-y-3">
            {result.steps.map((step, i) => (
              <li key={i} className="space-y-1">
                <StepDetail
                  label={`${i + 1}. ${step.tool}`}
                  args={step.args}
                  result={step.result}
                />
              </li>
            ))}
          </ol>
        )}
      </details>
    </div>
  );
}
