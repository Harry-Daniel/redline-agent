import { afterEach, expect, test } from "bun:test";
import { resolvePost, tweakPost } from "./api";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

function mockFetch(status: number, body: unknown) {
  const sent: unknown[] = [];
  globalThis.fetch = (async (_url: unknown, init?: RequestInit) => {
    sent.push(JSON.parse(String(init?.body)));
    return new Response(JSON.stringify(body), { status });
  }) as typeof fetch;
  return sent;
}

test("not_posted is sent with an explicit confirmation", async () => {
  const sent = mockFetch(200, {});
  await resolvePost(1, "not_posted");
  await resolvePost(1, "posted", "https://www.linkedin.com/posts/a");
  expect(sent).toEqual([
    { result: "not_posted", confirm: true },
    { result: "posted", url: "https://www.linkedin.com/posts/a" },
  ]);
});

test("a refused edit shows the backend's reason", async () => {
  mockFetch(409, { error: "Not edited: this post was already published." });
  await expect(tweakPost({ id: 1, instruction: "x" })).rejects.toThrow(
    "Not edited: this post was already published.",
  );
});
