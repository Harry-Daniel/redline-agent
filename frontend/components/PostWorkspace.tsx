"use client";

import { useState } from "react";
import { Check } from "lucide-react";
import type { Post } from "@/lib/types";
import { usePostsContext, type Turn } from "@/lib/postsContext";
import { StatusBadge } from "./StatusBadge";
import { Manuscript } from "./Manuscript";
import { Composer } from "./Composer";
import { PublishButton } from "./PublishButton";
import { AssistantPanel } from "./AssistantPanel";
import { GoalPanel } from "./GoalPanel";
import { ModeSwitch } from "./ModeSwitch";
import { UnconfirmedNotice } from "./UnconfirmedNotice";
import { MarkPostedPanel } from "./MarkPostedPanel";
import { relativeTime } from "@/lib/relativeTime";

export function PostWorkspace({
  activePost,
  draftText,
  onDraftTextChange,
  turns,
  instruction,
  onInstructionChange,
  platforms,
  onTogglePlatform,
  onSubmit,
  canSubmit,
  loading,
  error,
  onPublished,
}: {
  activePost: Post | null;
  draftText: string;
  onDraftTextChange: (value: string) => void;
  turns: Turn[];
  instruction: string;
  onInstructionChange: (value: string) => void;
  platforms: string[];
  onTogglePlatform: (platform: string) => void;
  onSubmit: () => void;
  canSubmit: boolean;
  loading: boolean;
  error: string | null;
  onPublished?: () => void | Promise<void>;
}) {
  const { mode, setMode } = usePostsContext();
  const modeSwitch = <ModeSwitch mode={mode} onChange={setMode} />;
  // The last publish message (202 detail or 409 reason), tagged with its post
  // so it doesn't follow the user to another post.
  const [publishMessage, setPublishMessage] = useState<{
    postId: number;
    text: string;
  } | null>(null);
  // Which post has the "Mark as posted" URL panel open (null = closed).
  const [markingPostedId, setMarkingPostedId] = useState<number | null>(null);
  const awaitingConfirmation =
    activePost?.status === "unconfirmed" ||
    activePost?.status === "publishing";
  const message =
    activePost && publishMessage?.postId === activePost.id
      ? publishMessage.text
      : null;

  return (
    <div className="flex-1 flex flex-col h-full min-w-0">
      <header className="flex flex-wrap items-center justify-between gap-y-2 border-b border-paper-100/10 px-4 py-3 sm:px-6 md:px-8 md:py-4">
        <div className="flex items-center gap-3">
          {activePost ? (
            <>
              <StatusBadge status={activePost.status} />
              {activePost.status === "posted" &&
                activePost.confirmation !== "" && (
                  <span className="text-xs text-paper-100/40">
                    {activePost.confirmation === "api"
                      ? "confirmed by LinkedIn"
                      : "confirmed by you"}
                  </span>
                )}
              {activePost.status === "posted" && activePost.post_url && (
                <a
                  href={activePost.post_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-pen-600 hover:underline"
                >
                  View on LinkedIn
                </a>
              )}
              <span className="text-xs text-paper-100/40">
                Updated {relativeTime(activePost.updated_at)}
              </span>
            </>
          ) : (
            <span className="text-sm text-paper-100/60">New draft</span>
          )}
        </div>
        {activePost && (
          <div className="flex flex-wrap items-start gap-2">
            {!awaitingConfirmation && (
              <PublishButton
                key={activePost.id}
                postId={activePost.id}
                status={activePost.status}
                onPublished={onPublished}
                onMessage={(text) =>
                  setPublishMessage({ postId: activePost.id, text })
                }
              />
            )}
            {activePost.status !== "posted" && !awaitingConfirmation && (
              <button
                onClick={() => setMarkingPostedId(activePost.id)}
                className="flex items-center gap-2 rounded-md border border-paper-100/20 px-3 py-1.5 text-sm text-paper-100/80 hover:border-moss-500 hover:text-paper-100 transition-colors"
              >
                <Check size={14} />
                Mark as posted
              </button>
            )}
          </div>
        )}
      </header>

      {message && (
        <p className="mx-4 mt-4 rounded-md bg-paper-100/5 px-4 py-2 text-sm text-paper-100/80 sm:mx-6 md:mx-8">
          {message}
        </p>
      )}

      {activePost &&
        markingPostedId === activePost.id &&
        activePost.status !== "posted" &&
        !awaitingConfirmation && (
          <MarkPostedPanel
            key={activePost.id}
            postId={activePost.id}
            onClose={() => setMarkingPostedId(null)}
          />
        )}

      {activePost && awaitingConfirmation && (
        <UnconfirmedNotice
          postId={activePost.id}
          onResolved={() => setPublishMessage(null)}
        />
      )}

      {error && (
        <p className="mx-4 mt-4 rounded-md bg-redline-500/10 px-4 py-2 text-sm text-redline-500 sm:mx-6 md:mx-8">
          {error}
        </p>
      )}

      {activePost ? (
        <Manuscript
          originalText={activePost.original_text}
          currentText={activePost.current_text}
          turns={turns}
        />
      ) : (
        <div className="flex-1 overflow-y-auto px-4 py-4 sm:px-6 md:px-8 md:py-6">
          <textarea
            value={draftText}
            onChange={(e) => onDraftTextChange(e.target.value)}
            placeholder="Write a draft post..."
            className="w-full h-full min-h-40 resize-none rounded-md bg-paper-100 text-ink-950 font-serif leading-relaxed px-4 py-4 sm:px-5 placeholder:text-ink-950/40 focus:outline-none"
          />
        </div>
      )}

      {mode === "assistant" ? (
        <AssistantPanel
          key={activePost?.id ?? "new"}
          activePost={activePost}
          draftText={draftText}
          header={modeSwitch}
        />
      ) : mode === "goal" ? (
        <GoalPanel
          key={activePost?.id ?? "new"}
          activePost={activePost}
          draftText={draftText}
          header={modeSwitch}
        />
      ) : (
        <Composer
          instruction={instruction}
          onInstructionChange={onInstructionChange}
          platforms={platforms}
          onTogglePlatform={onTogglePlatform}
          onSubmit={onSubmit}
          canSubmit={canSubmit}
          loading={loading}
          header={modeSwitch}
        />
      )}
    </div>
  );
}
