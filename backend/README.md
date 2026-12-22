# Redline (backend)

Redline is a self-hosted agent that helps you draft, edit and publish social media posts using a language model running on your own machine.
It is a personal project built with AI assistance and shared as a reference for a conference talk, with no support promised.

This folder is the Django API. The Next.js interface is in [`../frontend`](../frontend/README.md). This README covers setup for both.

## Architecture

```text
Browser
   |
   v
Next.js frontend (localhost:3000)
   |  JSON over HTTP
   v
Django REST Framework (localhost:8000) ----> LinkedIn API
   |                |                        (OAuth and publishing only)
   v                v
PostgreSQL       Ollama (localhost:11434)
                 qwen2.5:7b-instruct
```

- **Backend:** Python 3.13+, Django 6.1, Django REST Framework, PostgreSQL, dependencies managed with uv.
- **Frontend:** Next.js 16, React 19, Tailwind CSS 4, dependencies managed with Bun.
- **Model:** `qwen2.5:7b-instruct` through a local Ollama server. The Ollama address is fixed in the code as `http://localhost:11434`.

## The three modes

| Mode | What happens |
| --- | --- |
| **Manual** | You give an editing instruction and the model rewrites the text. The interface shows what was removed and added. The model does not choose any tools. |
| **Assistant** | The model chooses between three tools: `write_post`, `tweak_post` and `publish_post`. The code refuses `write_post` when a draft exists, and refuses `publish_post` unless your message contains an instruction to publish, such as "post it". |
| **Goal-driven** | You state a goal, such as "under 60 words, no hashtags". The model writes or edits, code checks the result, and the loop stops after at most 4 edits or 8 model turns. It has no publishing tool. |

The platform chips (X, LinkedIn, Instagram, Facebook) are placeholders: they do not change how the text is rewritten. Only LinkedIn publishing is supported.

## Requirements

- [Ollama](https://ollama.com) with the `qwen2.5:7b-instruct` model (about 4.7 GB)
- PostgreSQL
- [uv](https://docs.astral.sh/uv/) (it can install Python 3.13 for you)
- [Bun](https://bun.sh) for the frontend
- A LinkedIn developer app, only if you want to publish

I run it on a machine with 32 GB of RAM and no GPU. One tweak can take up to about 5 minutes there.

## Setup

Run the commands from the root of the repository, except where a step changes folder. Steps marked *unverified* were not run while preparing this README.

### 1. Model

```bash
ollama pull qwen2.5:7b-instruct   # unverified: the model was already installed
```

Ollama must be running on `localhost:11434`.

### 2. Database

*Unverified:* the exact command depends on how PostgreSQL is installed. On a typical Linux install:

```bash
sudo -u postgres createuser --createdb --pwprompt redline
sudo -u postgres createdb --owner redline redline
```

`--createdb` lets the role create the temporary database that the tests use.

### 3. Backend

```bash
cd backend
uv sync
cp .env.example .env
```

Edit `.env`. `SECRET_KEY` and the five `DB_*` variables are required. The LinkedIn ones can wait until you want to publish. Generate the key with:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(50))"
```

The server refuses to start if `SECRET_KEY` is missing or still the placeholder. Then:

```bash
uv run python manage.py migrate
uv run python manage.py runserver
```

The API is now at `http://localhost:8000/api/`.

### 4. Frontend

In a second terminal, from the root of the repository:

```bash
cd frontend
bun install
bun run dev -H localhost
```

`-H localhost` matters: without it, Next.js listens on every network interface.

Open `http://localhost:3000`. Use `localhost`, not `127.0.0.1`: by default the backend's CORS settings only allow `http://localhost:3000`.

### Tests

All HTTP calls are mocked.

```bash
cd backend
uv run python manage.py test
```

```bash
cd frontend
bun run test
bun run lint
```

## Connecting LinkedIn

You need your own LinkedIn developer app. *Unverified:* these steps come from LinkedIn's documentation and from what the code requests. They were not repeated with a new app.

1. Create an app in the [LinkedIn Developer Portal](https://www.linkedin.com/developers/apps).
2. On the **Products** tab, add **Share on LinkedIn** (for `w_member_social`) and **Sign In with LinkedIn using OpenID Connect** (for `openid` and `profile`).
3. On the **Auth** tab, add this authorized redirect URL, exactly as written:

   ```text
   http://localhost:8000/api/auth/linkedin/callback/
   ```

4. Put the client ID and secret in `.env`, keep `LINKEDIN_REDIRECT_URI` identical to the URL above, and set `LINKEDIN_API_VERSION` to a version LinkedIn currently supports (`YYYYMM`).
5. Restart the backend, open a draft and click **Connect LinkedIn**.

The access token is stored unencrypted in your PostgreSQL database. The code does not refresh it, so you reconnect when it expires.

## Safety

**Dry-run is on by default, for Assistant mode only.** `AGENT_DRY_RUN` controls whether the assistant's `publish_post` tool can really publish:

| `AGENT_DRY_RUN` | Assistant's `publish_post` | **Post to LinkedIn** button |
| --- | --- | --- |
| unset or `true` | Sends nothing, and says so | Posts for real |
| `false` | Posts for real | Posts for real |
| anything else | The server does not start | The server does not start |

The button ignores the setting on purpose, because a person clicked it. It asks you to confirm first ("This will post to LinkedIn for real").

**Publishing is LinkedIn only.** There is no code that posts anywhere else.

**Goal-driven checks are narrow.** They cover maximum and minimum word count, "no hashtags" and "no emojis". They do not check tone or facts. A goal with none of those limits is reported as "not checked". A human should read every draft before it is published.

**Publish states.** A post is saved as `publishing` before the request is sent. Then it becomes:

- `posted` if LinkedIn confirms it.
- `failed` if LinkedIn clearly rejects it (a 4xx error other than 408), or if something was missing before sending, such as an expired token. You can publish it again.
- `unconfirmed` for everything else: any timeout, a lost connection, a server error or an unexpected response. The post may or may not exist. Redline does not retry it. You check LinkedIn, then either give the post's URL to mark it as posted, or confirm that it did not post, which is logged and allows another attempt.

While a post is `publishing`, `posted` or `unconfirmed`, its text cannot be edited in any mode. If you publish a post while an edit to it is still running, the edit is discarded.

## Security

Redline is for local use by one person. It is not built to be deployed.

- **The API has no login.** Anyone who can reach it can read, edit, delete and publish posts.
- **Keep it on localhost.** `manage.py runserver` listens on `127.0.0.1` by default. Start the frontend with `-H localhost`. `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` default to localhost, and widening them does not add any protection.
- **`DEBUG` is on**, set in `config/settings.py`. Error pages show code and settings. It must be off for any shared use, and you would also need to add authentication and HTTPS, which Redline does not have.
- **LinkedIn tokens are stored unencrypted** in PostgreSQL. Anyone who can read the database can post as you until the token expires.
- **Keep `.env` private.** It holds the `SECRET_KEY`, the database password and the LinkedIn client secret.

## Known limitations

- **Assistant mode can edit and publish in one request.** With dry-run off, "make it shorter and post it" publishes the new text before you have read it.
- **The check for a publishing instruction is pattern matching.** It is built to refuse when unsure, so it sometimes refuses a real request (say "post it" on its own), and unusual wording could still fool it.
- Drafts go only to the local Ollama server. Other network traffic: `next/font` downloads Google Fonts when the frontend is built or run in development, and Next.js collects anonymous telemetry unless you run `bunx next telemetry disable`.

## Licence

MIT. See [LICENSE](../LICENSE).
