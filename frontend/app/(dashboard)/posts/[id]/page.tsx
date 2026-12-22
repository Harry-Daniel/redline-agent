"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import { usePostsContext } from "@/lib/postsContext";
import { PostWorkspace } from "@/components/PostWorkspace";

export default function PostPage() {
  const params = useParams<{ id: string }>();
  const postId = Number(params.id);
  const {
    posts,
    initialLoading,
    turnsFor,
    refresh,
    submitTweak,
  } = usePostsContext();
  const [instruction, setInstruction] = useState("");
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const activePost = posts.find((p) => p.id === postId) ?? null;

  function togglePlatform(platform: string) {
    setSelectedPlatforms((prev) =>
      prev.includes(platform)
        ? prev.filter((p) => p !== platform)
        : [...prev, platform],
    );
  }

  async function handleSubmit() {
    if (!activePost) return;
    setError(null);
    setSubmitting(true);
    try {
      await submitTweak(
        {
          id: activePost.id,
          instruction,
          targetPlatforms: selectedPlatforms,
        },
        activePost.current_text,
      );
      setInstruction("");
    } catch (err) {
      // fetch throws a TypeError when it can't reach the backend at all.
      setError(
        err instanceof Error && !(err instanceof TypeError)
          ? err.message
          : "Something went wrong. Check that Django and Ollama are running.",
      );
      // The edit may have been refused because the post's status changed.
      await refresh().catch(() => {});
    } finally {
      setSubmitting(false);
    }
  }

  if (!activePost) {
    return (
      <div className="flex-1 flex items-center justify-center text-sm text-paper-100/50">
        {initialLoading ? "Loading…" : "This post couldn't be found."}
      </div>
    );
  }

  return (
    <PostWorkspace
      activePost={activePost}
      draftText=""
      onDraftTextChange={() => {}}
      turns={turnsFor(activePost.id)}
      instruction={instruction}
      onInstructionChange={setInstruction}
      platforms={selectedPlatforms}
      onTogglePlatform={togglePlatform}
      onSubmit={handleSubmit}
      canSubmit={instruction.trim().length > 0}
      loading={submitting}
      error={error}
      onPublished={refresh}
    />
  );
}
