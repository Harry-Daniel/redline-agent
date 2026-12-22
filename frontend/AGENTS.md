<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# Redline — project conventions

A dashboard for drafting and AI-tweaking social posts, styled as an editorial
"redline" (copyeditor's markup) tool rather than a generic SaaS dashboard.
See `PROGRESS.md` for the current build status of this redesign.

## Directory layout

- `lib/types.ts` — the single source of truth for the `Post` shape (mirrors
  the Django `PostSerializer`) and request types. Import types from here, do
  not redeclare them in components.
- `lib/api.ts` — typed fetch wrappers (`getPosts`, `tweakPost`,
  `publishPost`, `resolvePost`, …) against the Django backend. There is
  deliberately no generic PATCH wrapper: post status is read-only on the
  backend and changes only through publish/resolve. `API_BASE` reads
  `NEXT_PUBLIC_API_BASE_URL`, falling back to `http://localhost:8000/api`.
- `lib/postsContext.tsx` — `PostsProvider`/`usePostsContext`. Owns the post
  list and session-only tweak turns (keyed by post id) so both routes below
  share them without refetching or losing history on navigation. Per-page
  UI state (draft text, instruction, selected platforms, submit loading)
  stays local to each page component — only what must survive navigating
  between routes lives in this context.
- `app/(dashboard)/layout.tsx` — wraps the two routes below in
  `PostsProvider` and renders `Sidebar`. The route group `(dashboard)`
  doesn't affect the URL; it exists to share this layout without touching
  the root `app/layout.tsx` (fonts/metadata/html shell).
- `app/(dashboard)/page.tsx` — the `/` route: an empty "new draft" compose
  view. On first successful tweak, it `router.push`es to `/posts/{id}`.
- `app/(dashboard)/posts/[id]/page.tsx` — the `/posts/{id}` route: an
  already-open post. **The open post lives in the URL, not in `useState`**
  — this is deliberate, so a page reload keeps you on the same post instead
  of bouncing back to the new-draft screen. It reads `id` client-side via
  `useParams()` (this Next.js version's dynamic APIs are async on the
  server; a client component sidesteps that entirely).
- `components/` — one file per UI piece (`Sidebar`, `PostListItem`,
  `StatusBadge`, `PostWorkspace`, `Manuscript`, `DiffView`, `Composer`,
  `PlatformChips`). No component library is installed (no shadcn/Radix/MUI)
  — everything here is hand-rolled on purpose, per the design brief.

## Design tokens (`app/globals.css`, Tailwind v4 `@theme` block)

- `ink-950` / `ink-800` — app background / panel surfaces.
- `paper-100` — manuscript/post-content surface only (not general UI bg).
- `pen-600` — primary accent: buttons, links, focus rings, "scheduled" status.
- `redline-500` / `moss-500` — reserved **only** for diff deletions/insertions
  in `DiffView` (and the matching "failed"/"posted" status dots). Don't reuse
  these for general decoration — that dilutes the one deliberate signal the
  design relies on.
- `amber-500` — reserved for "LinkedIn didn't confirm" states only: the
  "unconfirmed"/"publishing" status dots and `UnconfirmedNotice`.
- Typography: Geist Sans = UI chrome, `font-serif` (Source Serif 4) =
  manuscript/post text only, Geist Mono = reserved for genuinely tabular data
  (not yet used) — never used as decorative label styling.
- One deliberate motion moment: `animate-fade-in` on the newest tweak turn in
  `Manuscript`. Don't add hover/entrance animations elsewhere without reason.
- No OS-driven dark/light switching — `data-theme="dark"` is set statically
  on `<html>` in `app/layout.tsx`; the `@custom-variant dark` in
  `globals.css` is scaffolding for a future light mode, not wired to a toggle.

## Known limitations (by design, not bugs)

- **Tweak history is session-only.** `PostsProvider` keeps each tweak's
  instruction + diff in memory, keyed by post id. The Django backend only
  persists `current_text` (no revision model), so this resets on page
  reload — but the saved `current_text` itself is not lost: `Manuscript`
  shows it in a "Current" block whenever there's no in-session turn history
  yet, so reopening (or reloading) a previously-tweaked post never looks
  like it reverted to the original. `Manuscript` also shows a plain-language
  notice that the turn-by-turn thread itself resets — don't remove either
  without also solving history persistence server-side.
- **"posted" always needs evidence.** `status` is read-only on the backend
  serializer, so never send it in a PATCH. A post becomes "posted" either
  through `publishPost` (LinkedIn confirmed it) or `resolvePost(id,
  "posted", url)` with the LinkedIn URL the user checked — "Mark as posted"
  and the unconfirmed notice's "It posted" both use `PostUrlForm` for that.
  "Scheduled" is display-only for now — nothing in the UI sets it.

