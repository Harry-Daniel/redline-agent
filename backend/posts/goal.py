import requests

from .agent import AGENT_MODEL, OLLAMA_CHAT_URL
from .ai import tweak_post, write_post
from .checks import check_post
from .editing import EditBlocked, save_edit
from .models import Post

MAX_STEPS = 8   # model turns per run
MAX_TWEAKS = 4  # edits before giving up and handing back to the human

SYSTEM_PROMPT = """You write and refine a social media post to meet the user's goal.
You have two tools: write_post (writes the first draft; only when there is no draft yet) and tweak_post (revises the existing draft).
After every edit the system checks the draft and tells you the result.
- If there is no draft, call write_post first.
- If the check failed, call tweak_post with a short instruction that fixes the listed problems.
- If the check passed, reply with one short sentence and do not edit again.
You cannot publish."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write_post",
            "description": "Write the first draft of the post from the user's goal. Only when there is no draft yet.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tweak_post",
            "description": "Revise the current draft with an instruction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "instruction": {"type": "string", "description": "What to change"}
                },
                "required": ["instruction"],
            },
        },
    },
]


def _describe(verdict):
    if verdict["passed"]:
        return f"Check passed ({verdict['words']} words)."
    return "Check FAILED: " + "; ".join(verdict["problems"]) + "."


def _check_step(verdict):
    return {"tool": "check_post", "args": {}, "result": _describe(verdict)}


def _final_reply(outcome, tweaks, verdict):
    if outcome == "passed":
        how = (
            "the first draft already meets every check"
            if tweaks == 0
            else f"the draft meets every check after {tweaks} edit{'s' if tweaks != 1 else ''}"
        )
        return f"Done: {how}. Review it. Nothing has been published."
    if outcome == "unchecked":
        return (
            "Done, but your goal has no measurable limits (word count, hashtags, emojis), "
            "so the draft was not checked. Review it before posting. Nothing has been published."
        )
    if outcome == "blocked":
        # Someone else published it, so don't claim "nothing has been published".
        return (
            "Stopped: this post was published, or a publish was started, while the edit "
            "was running. The last edit was discarded."
        )
    status = _describe(verdict) if verdict else "No draft was produced."
    if outcome == "max_tweaks":
        return f"Stopped after {tweaks} edits and handed back to you. {status} Nothing has been published."
    if outcome == "no_change":
        return f"Stopped: the last edit changed nothing. {status} Nothing has been published."
    if outcome == "model_stopped":
        return f"The assistant stopped early. {status} Nothing has been published."
    return f"Stopped: reached the step limit. {status} Nothing has been published."


def run_goal(post, goal, constraints):
    """Returns (reply, steps, post, outcome). Never publishes."""
    steps = []
    tweaks = 0
    verdict = None

    if post is not None:
        context = f"Current draft:\n---\n{post.current_text}\n---"
        if constraints:
            verdict = check_post(post.current_text, constraints)
            steps.append(_check_step(verdict))
            context += f"\n{_describe(verdict)}"
    else:
        context = "There is no draft yet."

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"{context}\n\nGoal: {goal}"},
    ]

    def finish(outcome):
        return _final_reply(outcome, tweaks, verdict), steps, post, outcome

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

        calls = (msg.get("tool_calls") or [])[:1]  # one action per turn
        if not calls:
            return finish("model_stopped")
        msg["tool_calls"] = calls
        messages.append(msg)

        name = calls[0]["function"]["name"]
        args = calls[0]["function"].get("arguments") or {}
        # write_post takes no parameters (the goal is the brief), so record the
        # args actually used rather than anything the model invented.
        step_args = {} if name == "write_post" else args
        edited = False
        result = ""

        if name == "write_post":
            if post is not None:
                result = "Refused: a draft already exists. Use tweak_post."
            else:
                text = write_post(goal)  # the goal itself is the brief, so its limits reach the writer
                if text:
                    post = Post.objects.create(original_text=text)
                    edited = True
                else:
                    result = "Error: could not write a draft."

        elif name == "tweak_post":
            if post is None:
                result = "Error: there is no draft yet. Call write_post first."
            else:
                instruction = str(args.get("instruction") or "Improve the draft toward the goal.")
                if verdict and verdict["fixes"]:
                    # Code, not the model, makes sure the failed rules are in the instruction.
                    instruction += " " + " ".join(verdict["fixes"])
                new_text = tweak_post(post.current_text, instruction)
                tweaks += 1
                if not new_text or new_text == post.current_text:
                    steps.append({"tool": name, "args": args, "result": "The edit changed nothing."})
                    return finish("no_change")
                try:
                    save_edit(post, new_text)
                except EditBlocked as e:
                    # Published (or being published) while the model was editing.
                    steps.append({"tool": name, "args": args, "result": f"Refused: {e}."})
                    return finish("blocked")
                edited = True
        else:
            result = f"Error: unknown tool {name}."

        if edited:
            steps.append({"tool": name, "args": step_args, "result": post.current_text})
            if not constraints:
                return finish("unchecked")
            verdict = check_post(post.current_text, constraints)
            steps.append(_check_step(verdict))
            if verdict["passed"]:
                return finish("passed")
            if tweaks >= MAX_TWEAKS:
                return finish("max_tweaks")
            result = f"Done. The draft was updated. {_describe(verdict)} Call tweak_post to fix it."
        else:
            steps.append({"tool": name, "args": step_args, "result": result})

        messages.append({"role": "tool", "tool_name": name, "content": result})

    return finish("step_limit")
