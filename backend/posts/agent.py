import os

import requests
from django.conf import settings

from publishing import PUBLISHERS
from publishing.errors import PublishBlocked
from publishing.service import attempt_publish
from .ai import tweak_post, write_post
from .editing import EditBlocked, ensure_editable, save_edit
from .intent import wants_to_post
from .models import Post

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
AGENT_MODEL = os.environ.get("AGENT_MODEL", "qwen2.5:7b-instruct")
MAX_STEPS = 5

SYSTEM_PROMPT = """You help write, edit and publish a social media post.
You have three tools: write_post to write a first draft from a brief, tweak_post to change the wording of an existing draft, and publish_post to publish it.
Rules:
- If there is no draft yet, call write_post first. If a draft already exists, never call write_post.
- Call a tool only when the request needs it. Never call publish_post unless the user explicitly asks to post or publish.
- After a tool succeeds, do not call it again for the same request. Reply with one short sentence saying what you did.
- If the user asks for several changes, combine them into a single tweak_post call."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write_post",
            "description": "Write a first draft of a new post from a short brief. Only use when there is no draft yet.",
            "parameters": {
                "type": "object",
                "properties": {
                    "brief": {
                        "type": "string",
                        "description": "What the post should be about",
                    }
                },
                "required": ["brief"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tweak_post",
            "description": "Rewrite the current draft following an editing instruction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "instruction": {
                        "type": "string",
                        "description": "What to change, e.g. 'make it shorter'",
                    }
                },
                "required": ["instruction"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "publish_post",
            "description": "Publish the current draft live. Only use when the user explicitly asks to post or publish.",
            "parameters": {
                "type": "object",
                "properties": {
                    "platform": {"type": "string", "enum": ["linkedin"]}
                },
                "required": ["platform"],
            },
        },
    },
]

def is_dry_run() -> bool:
    return settings.AGENT_DRY_RUN


def _execute(post, name, args, can_publish, dry_run, wrote_draft):
    """Runs one tool. Returns (result_text, post)."""
    if name == "write_post":
        if post is not None:
            return "Refused: a draft already exists. Use tweak_post to change it.", post
        brief = args.get("brief")
        if not brief:
            return "Error: brief is required.", post
        text = write_post(brief)
        if not text:
            return "Error: could not write a draft.", post
        post = Post.objects.create(original_text=text)
        return (
            "Done. The draft was written and the step is complete. "
            "Do not call write_post again for this request. "
            f"Text:\n{post.current_text}"
        ), post

    if name == "tweak_post":
        if post is None:
            return "Error: there is no draft yet. Call write_post first.", post
        instruction = args.get("instruction")
        if not instruction:
            return "Error: instruction is required.", post
        try:
            ensure_editable(post)
            save_edit(post, tweak_post(post.current_text, instruction))
        except EditBlocked as e:
            return f"Refused: not edited, {e}.", post
        return (
            "Done. The draft was updated and the edit is complete. "
            "Do not call tweak_post again for this request. "
            f"New text:\n{post.current_text}"
        ), post

    if name == "publish_post":
        if post is None:
            return "Error: there is no draft yet.", post
        if not can_publish:
            return (
                "Refused: the user did not ask to publish. Tell the user the draft "
                "is ready and that they can say 'post it' to publish."
            ), post
        if wrote_draft:
            return (
                "Refused: the draft was written in this request and the user has "
                "not reviewed it yet. Ask them to review it first."
            ), post
        platform = args.get("platform", "linkedin")
        publisher = PUBLISHERS.get(platform)
        if publisher is None:
            return f"Error: unsupported platform {platform}.", post
        if dry_run:
            return (
                "DRY RUN: the post was NOT published, on purpose, because dry-run "
                "mode is on. This is not an error."
            ), post
        try:
            outcome, detail = attempt_publish(post, platform)
        except PublishBlocked as e:
            return f"Refused: {e}.", post
        if outcome == "posted":
            return "Published successfully.", post
        if outcome == "unconfirmed":
            return (
                f"UNCONFIRMED: {detail} Do not retry. Tell the user to check LinkedIn."
            ), post
        return f"Publish failed: {detail}", post

    return f"Error: unknown tool {name}.", post


def _outcome_reply(reply, steps):
    for s in steps:
        if s["tool"] != "publish_post":
            continue
        result = s["result"]
        if result == "Published successfully.":
            return "Published to LinkedIn."
        if result.startswith("DRY RUN"):
            return "Dry run: the post is ready, but nothing was actually posted."
        if result.startswith("UNCONFIRMED"):
            return (
                "Unconfirmed: LinkedIn didn't give a clear answer, so the post may have "
                "gone out. Check your LinkedIn profile before trying again."
            )
        if result.startswith("Publish failed"):
            return result
    return reply


def _refusal_reply(result):
    if "unconfirmed" in result:
        return (
            "The last publish attempt is unconfirmed. Check LinkedIn and resolve "
            "it in the app before trying again."
        )
    if "already published" in result:
        return "This post was already published."
    return "The draft is ready. Review it, then say 'post it' when you want it published."


def run_agent(post, message, dry_run=False):
    """Returns (reply, steps, post). `post` may be None until write_post runs."""
    can_publish = wants_to_post(message)
    context = (
        f"Current draft:\n---\n{post.current_text}\n---"
        if post is not None
        else "There is no draft yet."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"{context}\n\nRequest: {message}"},
    ]
    steps = []
    used = set()

    for _ in range(MAX_STEPS):
        res = requests.post(
            OLLAMA_CHAT_URL,
            json={
                "model": AGENT_MODEL,
                "messages": messages,
                "tools": TOOLS,
                "stream": False,
                "options": {"num_ctx": 4096, "temperature": 0},
            },
            timeout=180,
        )
        res.raise_for_status()
        msg = res.json()["message"]
        messages.append(msg)

        calls = msg.get("tool_calls") or []
        if not calls:
            return _outcome_reply(msg.get("content", "").strip(), steps), steps, post

        for call in calls:
            name = call["function"]["name"]
            args = call["function"].get("arguments") or {}

            if name in used:
                result = "Skipped: this tool was already used for this request. Reply to the user now."
            else:
                used.add(name)
                result, post = _execute(
                    post, name, args, can_publish, dry_run, "write_post" in used
                )

            steps.append({"tool": name, "args": args, "result": result})
            messages.append({"role": "tool", "tool_name": name, "content": result})

            if name == "publish_post" and result.startswith("Refused"):
                return _refusal_reply(result), steps, post
            if name == "tweak_post" and result.startswith("Refused"):
                # Say so in code: the model might claim the edit worked. A publish
                # outcome from earlier in this request still takes priority.
                refusal = result.removeprefix("Refused: not edited, ")
                return _outcome_reply(f"Not edited: {refusal}", steps), steps, post

    return "Stopped: reached the step limit.", steps, post