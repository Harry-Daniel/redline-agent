import type {
  AgentConfig,
  AgentRequest,
  AgentResponse,
  GoalRequest,
  GoalResponse,
  LinkedInStatus,
  Post,
  PublishResult,
  ResolveResult,
  TweakPostRequest,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api";

export async function getPosts(): Promise<Post[]> {
  const res = await fetch(`${API_BASE}/posts/`);
  if (!res.ok) throw new Error("Failed to fetch posts");
  return res.json();
}

export async function tweakPost(params: TweakPostRequest): Promise<Post> {
  const res = await fetch(`${API_BASE}/posts/tweak/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      id: params.id,
      original_text: params.originalText,
      instruction: params.instruction,
      target_platforms: params.targetPlatforms ?? [],
    }),
  });
  const data = await res.json().catch(() => null);
  // 409: the post is publishing, posted or unconfirmed, so it can't be edited.
  if (!res.ok) throw new Error(errorMessage(data, "Failed to tweak post"));
  return data;
}

// Hardcoded to localhost on purpose (not API_BASE / a LAN IP): the OAuth
// session cookie and LinkedIn's registered redirect URI are tied to localhost.
export const LINKEDIN_CONNECT_URL =
  "http://localhost:8000/api/auth/linkedin/connect/";

export async function getLinkedInStatus(): Promise<LinkedInStatus> {
  const res = await fetch(`${API_BASE}/auth/linkedin/status/`);
  if (!res.ok) throw new Error("Failed to fetch LinkedIn status");
  return res.json();
}

export async function publishPost(
  id: number,
  platform = "linkedin",
): Promise<PublishResult> {
  const res = await fetch(`${API_BASE}/posts/${id}/publish/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform }),
  });
  const data = await res.json().catch(() => null);
  if (res.status === 409) {
    return {
      kind: "conflict",
      message: errorMessage(data, "This post can't be published right now."),
    };
  }
  if (!res.ok) {
    throw new Error(errorMessage(data, "Failed to publish post"));
  }
  if (res.status === 202) {
    const { detail, ...post } = (data ?? {}) as Post & { detail?: unknown };
    return {
      kind: "unconfirmed",
      post,
      detail:
        typeof detail === "string" && detail
          ? detail
          : "LinkedIn didn't answer. The post may or may not have gone out.",
    };
  }
  return { kind: "posted", post: data };
}

export async function resolvePost(
  id: number,
  result: ResolveResult,
  // Required by the backend when result is "posted": the LinkedIn post URL.
  url?: string,
): Promise<Post> {
  const res = await fetch(`${API_BASE}/posts/${id}/resolve/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    // "not_posted" allows another publish, so the backend wants an explicit
    // confirmation. Only call this after the user has given one.
    body: JSON.stringify(
      result === "not_posted" ? { result, confirm: true } : { result, url },
    ),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(errorMessage(data, "Failed to record the result"));
  }
  return data;
}

// Pulls a readable message out of a DRF error body: either { error: "..." }
// or validation errors keyed by field ({ message: ["..."], ... }).
function errorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const body = data as Record<string, unknown>;
  if (typeof body.error === "string") return body.error;
  for (const value of Object.values(body)) {
    if (typeof value === "string") return value;
    if (Array.isArray(value) && typeof value[0] === "string") return value[0];
  }
  return fallback;
}

export async function runAgent({
  message,
  postId,
  draft,
}: AgentRequest): Promise<AgentResponse> {
  const res = await fetch(`${API_BASE}/posts/agent/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(
      postId !== undefined ? { message, post_id: postId } : { message, draft },
    ),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(errorMessage(data, "The assistant request failed"));
  }
  return data;
}

// Goal-driven mode. 400: the goal's limits conflict (the backend's text is
// shown); 404: the post wasn't found; 502: the model couldn't be reached.
// Never publishes.
export async function runGoal(
  goal: string,
  { postId, draft }: Omit<GoalRequest, "goal"> = {},
): Promise<GoalResponse> {
  const body: { goal: string; post_id?: number; draft?: string } = { goal };
  if (postId !== undefined) body.post_id = postId;
  if (draft !== undefined && draft.trim().length > 0) body.draft = draft;
  const res = await fetch(`${API_BASE}/posts/goal/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const fallback =
      res.status === 400
        ? "The goal's limits conflict with each other."
        : res.status === 404
          ? "This post couldn't be found."
          : res.status === 502
            ? "The model couldn't be reached. Check that Ollama is running."
            : "The goal request failed";
    throw new Error(errorMessage(data, fallback));
  }
  return data;
}

export async function getAgentConfig(): Promise<AgentConfig> {
  const res = await fetch(`${API_BASE}/posts/agent-config/`);
  if (!res.ok) throw new Error("Failed to fetch assistant config");
  return res.json();
}
