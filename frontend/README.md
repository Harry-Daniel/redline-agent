# Redline (frontend)

Redline is a self-hosted agent that helps you draft, edit and publish social media posts using a language model running on your own machine.
It is a personal project built with AI assistance and shared as a reference for a conference talk, with no support promised.

This folder is the Next.js interface. It needs the Redline backend (Django REST Framework, PostgreSQL and Ollama). The [backend README](../backend/README.md) has the architecture, full setup, LinkedIn configuration, safety notes and known limitations. Read it first.

## Run it

With the backend running on `http://localhost:8000`, from the root of the repository:

```bash
cd frontend
bun install
bun run dev -H localhost
```

`-H localhost` keeps the app off your network: without it, Next.js listens on every interface.

Open `http://localhost:3000`. Use `localhost`, not `127.0.0.1`, because of the backend's CORS settings.

The API address can be changed with `NEXT_PUBLIC_API_BASE_URL`. See `.env.example`.

Other commands: `bun run test`, `bun run lint` and `bun run build`.

## Before you publish anything

- The **Post to LinkedIn** button publishes for real, after you confirm. The backend's dry-run setting covers Assistant mode only.
- Local use only: the API has no login. See [Security](../backend/README.md#security).
- Publishing is LinkedIn only. The platform chips are placeholders: they do not change how the text is rewritten.
- Goal-driven mode checks length, hashtags and emojis only, not tone or facts. Read every draft.

## Licence

MIT. See [LICENSE](../LICENSE).
