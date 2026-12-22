"""Did the user tell the assistant to publish?

The model can ask for publish_post at any time; this decides, from the user's
own words, whether it is allowed. It looks for an instruction ("post it",
"make it shorter and post it"), not for the word "publish" somewhere in the
text. It is pattern matching, not understanding, so it is built to refuse when
unsure: a wrong refusal costs one more message, a wrong yes is a public post.
"""
import re

_OBJECT = (
    r"(?:it|this|that|(?:the|this|my)\s+(?:(?:final|current|latest|new|updated)\s+)?"
    r"(?:linkedin\s+)?(?:post|draft|version))"
)
_TO_LINKEDIN = r"(?:on|to)\s+(?:my\s+)?linkedin"
_TAIL = r"(?:,?\s+(?:live|now|right now|right away|immediately|please|thanks|thank you|for me|for real|as is))*"
_POLITE = (
    r"(?:(?:please|now|just|then|and|so|ok|okay|yes|yep|sure|great|go ahead and"
    r"|(?:can|could|would|will) you(?:\s+please)?),?\s+)*"
)

# "post it", "publish the draft on LinkedIn", "post to LinkedIn", "go live".
_COMMAND = re.compile(
    rf"{_POLITE}(?:(?:post|publish|share)\s+(?:{_OBJECT}(?:\s+{_TO_LINKEDIN})?|{_TO_LINKEDIN})"
    rf"|go\s+live){_TAIL}",
    re.I,
)
# "post" or "publish" with no object only counts when it is the whole sentence.
_BARE_COMMAND = re.compile(rf"{_POLITE}(?:post|publish){_TAIL}", re.I)

# What may come before "... and post it": a go-ahead, or an edit to this draft.
_GO_AHEAD = re.compile(
    r"(?:yes|yep|yeah|ok|okay|sure|great|perfect|good|nice|thanks|thank you|approved"
    r"|(?:it|this|that)?\s*(?:looks|is)\s+(?:good|great|fine|perfect))",
    re.I,
)
_EDIT = re.compile(
    r"(?:(?:please|just|now|(?:can|could|would|will) you(?:\s+please)?)\s+)*"
    r"(?:make|shorten|lengthen|expand|cut|trim|tighten|fix|correct|clean|polish|improve"
    r"|rewrite|rephrase|reword|edit|tweak|change|replace|remove|delete|simplify|translate)\b"
    r"(?P<rest>.*)",
    re.I | re.S,
)
# Words that suggest the "command" is really what the post should say.
_CONTENT = re.compile(
    r"\b(?:about|how|why|what|who|which|where|that|whether|i|we|they|people|say|says|saying"
    r"|mention|mentions|mentioning|read|reads|called|titled)\b",
    re.I,
)
_JOINER = re.compile(r"\s*,\s*(?:and\s+then\s+|and\s+|then\s+)?|\s+(?:and\s+then|and|then)\s+", re.I)

_NEGATION = re.compile(
    r"\b(?:don'?t|do not|never|without|not|can'?t|cannot|won'?t|shouldn'?t)\b[^.!?\n]*"
    r"\b(?:post|publish|share|go live)\b",
    re.I,
)
# A condition or a delay isn't permission to publish now.
_NOT_NOW = re.compile(
    r"\b(?:if|unless|until|when|once|after|before|later|tomorrow|tonight|yet|wait|hold)\b", re.I
)
_QUOTED = re.compile(r"\"[^\"]*(?:\"|$)|“[^”]*(?:”|$)|`[^`]*(?:`|$)|(?<!\w)'[^']*'(?!\w)")
_ASKS_US = re.compile(r"(?:please\s+)?(?:can|could|would|will)\s+you\b", re.I)


def _is_instruction(sentence):
    if _COMMAND.fullmatch(sentence) or _BARE_COMMAND.fullmatch(sentence):
        return True
    for joiner in _JOINER.finditer(sentence):
        before, command = sentence[: joiner.start()], sentence[joiner.end():]
        if not _COMMAND.fullmatch(command):
            continue
        if _GO_AHEAD.fullmatch(before):
            return True
        edit = _EDIT.fullmatch(before)
        if edit and not _CONTENT.search(edit["rest"]):
            return True
    return False


def wants_to_post(message: str) -> bool:
    text = message.replace("’", "'")
    text = _QUOTED.sub(" QUOTED ", text)
    # After a colon comes text to use ("change the ending to: ..."), not orders.
    text = text.split(":", 1)[0]
    if _NEGATION.search(text) or _NOT_NOW.search(text):
        return False
    for sentence, end in re.findall(r"([^.!?;\n]+)([.!?;\n]*)", text):
        sentence = sentence.strip()
        # "Should I post it?" is a question; "Can you post it?" is a request.
        if "?" in end and not _ASKS_US.match(sentence):
            continue
        if _is_instruction(sentence):
            return True
    return False
