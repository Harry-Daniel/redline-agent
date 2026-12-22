"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { usePostsContext } from "@/lib/postsContext";
import { PostWorkspace } from "@/components/PostWorkspace";

export default function NewDraftPage() {
  const router = useRouter();
  const { submitTweak } = usePostsContext();
  const [draftText, setDraftText] = useState("");
  const [instruction, setInstruction] = useState("");
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function togglePlatform(platform: string) {
    setSelectedPlatforms((prev) =>
      prev.includes(platform)
        ? prev.filter((p) => p !== platform)
        : [...prev, platform],
    );
  }

  async function handleSubmit() {
    setError(null);
    setLoading(true);
    try {
      const result = await submitTweak(
        {
          originalText: draftText,
          instruction,
          targetPlatforms: selectedPlatforms,
        },
        draftText,
      );
      router.push(`/posts/${result.id}`);
    } catch {
      setError(
        "Something went wrong. Check that Django and Ollama are running.",
      );
      setLoading(false);
    }
  }

  const canSubmit =
    draftText.trim().length > 0 && instruction.trim().length > 0;

  return (
    <PostWorkspace
      activePost={null}
      draftText={draftText}
      onDraftTextChange={setDraftText}
      turns={[]}
      instruction={instruction}
      onInstructionChange={setInstruction}
      platforms={selectedPlatforms}
      onTogglePlatform={togglePlatform}
      onSubmit={handleSubmit}
      canSubmit={canSubmit}
      loading={loading}
      error={error}
    />
  );
}
