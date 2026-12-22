export type PostStatus =
  | "draft"
  | "scheduled"
  | "publishing"
  | "unconfirmed"
  | "posted"
  | "failed";

export type PostConfirmation = "api" | "manual" | "";

export type ResolveResult = "posted" | "not_posted";

// What POST /posts/{id}/publish/ came back with. Network or server errors
// other than these still throw.
export type PublishResult =
  // 200: LinkedIn confirmed the post.
  | { kind: "posted"; post: Post }
  // 202: LinkedIn didn't answer; the post may or may not have gone out.
  | { kind: "unconfirmed"; post: Post; detail: string }
  // 409: the post is already posted, publishing or unconfirmed.
  | { kind: "conflict"; message: string };

export type Post = {
  id: number;
  original_text: string;
  current_text: string;
  target_platforms: string[];
  status: PostStatus;
  // Read-only evidence for a "posted" status (empty strings when absent).
  post_url: string;
  external_id: string;
  // "api": LinkedIn confirmed it. "manual": the user confirmed it with a URL.
  confirmation: PostConfirmation;
  created_at: string;
  updated_at: string;
};

export type TweakPostRequest = {
  id?: number;
  originalText?: string;
  instruction: string;
  targetPlatforms?: string[];
};

export type LinkedInStatus = {
  connected: boolean;
  expires_at: string | null;
};

export type AgentTool = "tweak_post" | "publish_post";

export type AgentStep = {
  tool: AgentTool;
  args: Record<string, unknown>;
  result: string;
};

export type AgentRequest = {
  message: string;
  postId?: number;
  draft?: string;
};

export type AgentResponse = {
  reply: string;
  steps: AgentStep[];
  dry_run: boolean;
  // null when the assistant replied without creating or touching a post.
  post: Post | null;
};

export type AgentConfig = {
  dry_run: boolean;
};

// Goal-driven mode: POST /posts/goal/. Never publishes.
export type GoalOutcome =
  | "passed"
  | "unchecked"
  | "max_tweaks"
  | "no_change"
  | "model_stopped"
  // The post was published while the edit was running; the edit was dropped.
  | "blocked"
  | "step_limit";

// The measurable limits the backend found in the goal and checked the draft
// against. Empty when the goal had none.
export type GoalConstraints = {
  max_words?: number;
  min_words?: number;
  no_hashtags?: boolean;
  no_emojis?: boolean;
};

// tool is "write_post" / "tweak_post" (result: the new draft text) or
// "check_post" (result: "Check passed (…)" / "Check FAILED: …", run by code
// after each edit, not by the model).
export type GoalStep = {
  tool: string;
  args: Record<string, unknown>;
  result: string;
};

export type GoalRequest = {
  goal: string;
  postId?: number;
  draft?: string;
};

export type GoalResponse = {
  reply: string;
  // Typed as string too so an outcome added later on the backend still
  // renders (as "Needs your review") instead of breaking.
  outcome: GoalOutcome | (string & {});
  constraints: GoalConstraints;
  steps: GoalStep[];
  // null when the run didn't create or touch a post.
  post: Post | null;
};
