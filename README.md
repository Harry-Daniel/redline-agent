# Redline

Redline is a self-hosted agent that helps you draft, edit and publish LinkedIn posts using a language model running on your own machine.
It is a personal project built with AI assistance and shared as a reference for a conference talk, with no support promised.

> **Blog post:** [TODO: add the link to the Medium post here]

## Before you use it

- **Local use only.** The API has no login: anyone who can reach it can read, edit, delete and publish posts. Keep it on `localhost`. See [Security](backend/README.md#security).
- **LinkedIn is the only publishing target.** The other platform chips in the interface are placeholders.
- **Dry-run covers the assistant only.** The assistant does not publish for real unless you turn that on, but the **Post to LinkedIn** button always posts for real, after you confirm.
- **Read every draft.** The automatic checks cover length, hashtags and emojis, not tone or facts.

## Layout

| Folder | What it is | Start here |
| --- | --- | --- |
| `backend/` | Django REST Framework API, PostgreSQL, and the agent that talks to Ollama | [backend/README.md](backend/README.md) |
| `frontend/` | Next.js interface | [frontend/README.md](frontend/README.md) |

The backend README has the architecture, requirements and full setup for both parts, the LinkedIn configuration, and the known limitations.

## Licence

MIT. See [LICENSE](LICENSE).
