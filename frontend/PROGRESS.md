# Redline — redesign progress

Tracking the move from the single-file MVP to a Claude-style dashboard.
See `AGENTS.md` for the architecture/convention writeup once this is built.

## Phase 1 — Foundations
- [x] `lib/types.ts` — shared `Post`/request types
- [x] `lib/api.ts` — typed, env-based `API_BASE`, added `updatePost`
- [x] `bun add diff clsx lucide-react` (+ `@types/diff`)

## Phase 2 — Design tokens & typography
- [x] `globals.css` palette (`ink-950/800`, `paper-100`, `pen-600`,
      `redline-500`, `moss-500`) + `@custom-variant dark` + `animate-fade-in`
- [x] `layout.tsx` — Source Serif 4, `data-theme="dark"`, real metadata

## Phase 3 — Components
- [x] `Sidebar` / `PostListItem` / `StatusBadge`
- [x] `PostWorkspace` / `Manuscript` / `DiffView`
- [x] `Composer` / `PlatformChips`

## Phase 4 — Integration
- [x] `app/page.tsx` rewritten as a thin container *(superseded — see Phase 6)*

## Phase 5 — Docs
- [x] `AGENTS.md` project section appended
- [x] `PROGRESS.md` (this file)

## Phase 6 — Routing (open post lives in the URL, not useState)
- [x] `lib/postsContext.tsx` — `PostsProvider`/`usePostsContext`, replaces
      `lib/hooks/usePosts.ts` (deleted); holds posts + session-only turns so
      they survive client-side navigation between routes
- [x] `app/(dashboard)/layout.tsx` — Sidebar + `PostsProvider`, derives the
      active post id from the current pathname
- [x] `app/(dashboard)/page.tsx` — `/`, new-draft compose view (old
      `app/page.tsx` deleted, replaced by this)
- [x] `app/(dashboard)/posts/[id]/page.tsx` — `/posts/{id}`, an open post;
      reloading this URL keeps the same post open instead of resetting to
      new-draft
- [x] `Manuscript` — added a "Current" block showing the post's saved
      `current_text` whenever there's no in-session turn yet, so a
      reopened/reloaded post never looks like it reverted to the original

## Verification
- [x] `bun run dev` against the running Django backend, clicked through the
      dashboard end to end (Playwright, since no browser tool was connected)
- [x] Created a new draft, submitted a tweak, diff rendered correctly
      (word-level insertions underlined moss, deletions struck red-line)
- [x] Toggled platform chips on a tweak (LinkedIn selected, visibly active)
- [x] Clicked "Mark as posted" — sidebar regrouped from Draft to Posted
      immediately, header status badge updated
- [x] `bun run lint` and `bun run build` — both clean
- [x] Selected a post, confirmed URL becomes `/posts/{id}`, hard-reloaded
      the page — same post stayed open (sidebar highlight + content correct)
      and the saved "Current" text showed correctly, turn thread empty as
      expected

## Open follow-ups (out of scope for this pass)
- [ ] UI to set "scheduled" status (currently display-only)
- [x] Real publishing, added after this redesign: the backend posts to
      LinkedIn's API and tracks `publishing`, `posted`, `failed` and
      `unconfirmed`. LinkedIn only; the other platform chips are placeholders
- [ ] Light theme / toggle (dark-only for now; `data-theme` scaffolding exists)
