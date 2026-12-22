import re

HASHTAG = re.compile(r"#\w+")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")

# Strict phrases ("under 60 words") exclude N itself; inclusive ones ("at most 60 words") allow it.
STRICT_MAX = {"under", "below", "less than", "fewer than"}
STRICT_MIN = {"over", "more than"}

MAX_WORDS = [
    re.compile(
        r"\b(under|below|less than|fewer than|at most|no more than|max(?:imum)?(?: of)?)\s+(\d{1,4})\s+words?\b",
        re.I,
    ),
    re.compile(r"\b()(\d{1,4})\s+words?\s+(?:or\s+(?:fewer|less)|max(?:imum)?)\b", re.I),
]
MIN_WORDS = re.compile(
    r"\b(at least|(?<!no )more than|over|min(?:imum)?(?: of)?)\s+(\d{1,4})\s+words?\b", re.I
)
NO_HASHTAGS = re.compile(r"\b(?:no|without|avoid|remove)\s+(?:any\s+)?hashtags?\b", re.I)
NO_EMOJIS = re.compile(r"\b(?:no|without|avoid|remove)\s+(?:any\s+)?emojis?\b", re.I)


def _phrase(m: re.Match) -> str:
    """The limit's keyword, lowercased with whitespace collapsed ("Less  Than" -> "less than")."""
    return " ".join(m.group(1).lower().split())


def parse_constraints(goal: str) -> dict:
    """Pulls measurable limits out of the goal text. Raises ValueError if they conflict."""
    c = {}
    for pattern in MAX_WORDS:
        m = pattern.search(goal)
        if m:
            n = int(m.group(2))
            if _phrase(m) in STRICT_MAX:
                n -= 1
                if n < 1:
                    raise ValueError("The goal's word limit is too small.")
            c["max_words"] = n
            break
    m = MIN_WORDS.search(goal)
    if m:
        n = int(m.group(2))
        c["min_words"] = n + 1 if _phrase(m) in STRICT_MIN else n
    if NO_HASHTAGS.search(goal):
        c["no_hashtags"] = True
    if NO_EMOJIS.search(goal):
        c["no_emojis"] = True
    if "max_words" in c and "min_words" in c and c["min_words"] > c["max_words"]:
        raise ValueError("The goal asks for a minimum length above its maximum length.")
    return c


def check_post(text: str, constraints: dict) -> dict:
    words = len(text.split())
    hashtags = len(HASHTAG.findall(text))
    emojis = len(EMOJI.findall(text))
    problems, fixes = [], []

    mx = constraints.get("max_words")
    if mx is not None and words > mx:
        problems.append(f"too long: {words} words, limit {mx}")
        fixes.append(
            f"Shorten the post to about {max(1, int(mx * 0.85))} words (it is {words} now). "
            "Keep the meaning and the first-person voice."
        )

    mn = constraints.get("min_words")
    if mn is not None and words < mn:
        problems.append(f"too short: {words} words, minimum {mn}")
        fixes.append(
            f"Expand the post to about {int(mn * 1.15) + 1} words (it is {words} now) "
            "without inventing facts."
        )

    if constraints.get("no_hashtags") and hashtags:
        problems.append(f"has {hashtags} hashtag(s)")
        fixes.append("Remove all hashtags.")

    if constraints.get("no_emojis") and emojis:
        problems.append(f"has {emojis} emoji(s)")
        fixes.append("Remove all emojis.")

    return {
        "passed": not problems,
        "words": words,
        "hashtags": hashtags,
        "emojis": emojis,
        "problems": problems,
        "fixes": fixes,
    }
