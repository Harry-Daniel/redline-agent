"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  getPosts,
  resolvePost,
  runAgent,
  runGoal,
  tweakPost,
} from "@/lib/api";
import type {
  AgentRequest,
  AgentResponse,
  GoalRequest,
  GoalResponse,
  Post,
  ResolveResult,
  TweakPostRequest,
} from "@/lib/types";

export type Turn = {
  instruction: string;
  previousText: string;
  resultText: string;
};

export type EditMode = "manual" | "assistant" | "goal";

type PostsContextValue = {
  posts: Post[];
  initialLoading: boolean;
  turnsFor: (id: number) => Turn[];
  refresh: () => Promise<void>;
  submitTweak: (req: TweakPostRequest, previousText: string) => Promise<Post>;
  // The only way the UI changes a post's status: the user reports what they
  // saw on LinkedIn ("posted" needs the post's URL as evidence).
  resolvePublish: (
    id: number,
    result: ResolveResult,
    url?: string,
  ) => Promise<void>;
  // Assistant mode. Kept here (in memory only, not persisted) so the mode and
  // the last reply survive the "/" -> "/posts/{id}" navigation on a new draft.
  mode: EditMode;
  setMode: (mode: EditMode) => void;
  agentResultFor: (id: number) => AgentResponse | null;
  // previousText: the text before this request, for the diff turn. null when
  // there was no text yet (message-only), so the post's original is used.
  submitAgent: (
    req: AgentRequest,
    previousText: string | null,
  ) => Promise<AgentResponse>;
  // Goal-driven mode, same shape as Assistant mode. A post's previous goal
  // result is cleared as soon as a new goal is sent for it.
  goalResultFor: (id: number) => GoalResponse | null;
  // previousText: as for submitAgent; null when the post is created by this
  // request, so the diff compares against the post's original text.
  submitGoal: (
    req: GoalRequest,
    previousText: string | null,
  ) => Promise<GoalResponse>;
};

const PostsContext = createContext<PostsContextValue | null>(null);

function sortByLastUpdated(posts: Post[]): Post[] {
  return [...posts].sort(
    (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
  );
}

export function PostsProvider({ children }: { children: React.ReactNode }) {
  const [posts, setPosts] = useState<Post[]>([]);
  const [initialLoading, setInitialLoading] = useState(true);
  const [turnsByPost, setTurnsByPost] = useState<Record<number, Turn[]>>({});
  const [mode, setMode] = useState<EditMode>("manual");
  const [agentResultByPost, setAgentResultByPost] = useState<
    Record<number, AgentResponse>
  >({});
  const [goalResultByPost, setGoalResultByPost] = useState<
    Record<number, GoalResponse>
  >({});

  const refresh = useCallback(async () => {
    setPosts(sortByLastUpdated(await getPosts()));
  }, []);

  useEffect(() => {
    getPosts()
      .then((result) => setPosts(sortByLastUpdated(result)))
      .finally(() => setInitialLoading(false));
  }, []);

  const submitTweak = useCallback(
    async (req: TweakPostRequest, previousText: string) => {
      const result = await tweakPost(req);
      setTurnsByPost((prev) => ({
        ...prev,
        [result.id]: [
          ...(prev[result.id] ?? []),
          {
            instruction: req.instruction,
            previousText,
            resultText: result.current_text,
          },
        ],
      }));
      await refresh();
      return result;
    },
    [refresh],
  );

  const submitAgent = useCallback(
    async (req: AgentRequest, previousText: string | null) => {
      let result: AgentResponse;
      try {
        result = await runAgent(req);
      } catch (err) {
        // A request without a post_id may create a post before the model fails,
        // so refresh to make sure any new post shows in the list.
        if (req.postId === undefined) await refresh().catch(() => {});
        throw err;
      }
      const post = result.post;
      const before = previousText ?? post?.original_text;
      if (post && post.current_text !== before) {
        // Show the assistant's edit in the same diff thread as manual tweaks.
        setTurnsByPost((prev) => ({
          ...prev,
          [post.id]: [
            ...(prev[post.id] ?? []),
            {
              instruction: req.message,
              previousText: before ?? "",
              resultText: post.current_text,
            },
          ],
        }));
      }
      const resultKey = post?.id ?? req.postId;
      if (resultKey !== undefined) {
        setAgentResultByPost((prev) => ({ ...prev, [resultKey]: result }));
      }
      await refresh();
      return result;
    },
    [refresh],
  );

  const agentResultFor = useCallback(
    (id: number) => agentResultByPost[id] ?? null,
    [agentResultByPost],
  );

  const submitGoal = useCallback(
    async (req: GoalRequest, previousText: string | null) => {
      const { postId } = req;
      if (postId !== undefined) {
        setGoalResultByPost((prev) => {
          const next = { ...prev };
          delete next[postId];
          return next;
        });
      }
      let result: GoalResponse;
      try {
        result = await runGoal(req.goal, { postId, draft: req.draft });
      } catch (err) {
        // Without a post_id the backend may have created a post before failing.
        if (postId === undefined) await refresh().catch(() => {});
        throw err;
      }
      const post = result.post;
      const before = previousText ?? post?.original_text;
      if (post && post.current_text !== before) {
        // One diff entry per goal request, in the same thread as tweaks.
        setTurnsByPost((prev) => ({
          ...prev,
          [post.id]: [
            ...(prev[post.id] ?? []),
            {
              instruction: req.goal,
              previousText: before ?? "",
              resultText: post.current_text,
            },
          ],
        }));
      }
      const resultKey = post?.id ?? postId;
      if (resultKey !== undefined) {
        setGoalResultByPost((prev) => ({ ...prev, [resultKey]: result }));
      }
      await refresh();
      return result;
    },
    [refresh],
  );

  const goalResultFor = useCallback(
    (id: number) => goalResultByPost[id] ?? null,
    [goalResultByPost],
  );

  const resolvePublish = useCallback(
    async (id: number, result: ResolveResult, url?: string) => {
      await resolvePost(id, result, url);
      await refresh();
    },
    [refresh],
  );

  const turnsFor = useCallback(
    (id: number) => turnsByPost[id] ?? [],
    [turnsByPost],
  );

  return (
    <PostsContext.Provider
      value={{
        posts,
        initialLoading,
        turnsFor,
        refresh,
        submitTweak,
        resolvePublish,
        mode,
        setMode,
        agentResultFor,
        submitAgent,
        goalResultFor,
        submitGoal,
      }}
    >
      {children}
    </PostsContext.Provider>
  );
}

export function usePostsContext() {
  const ctx = useContext(PostsContext);
  if (!ctx) {
    throw new Error("usePostsContext must be used within a PostsProvider");
  }
  return ctx;
}
