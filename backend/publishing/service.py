from django.db import transaction

from .errors import PublishBlocked, PublishError, PublishUncertain

BLOCKED_REASONS = {
    "posted": "this post was already published",
    "publishing": "a publish attempt for this post is already in progress",
    "unconfirmed": (
        "the last publish attempt is unconfirmed; check LinkedIn and resolve it first"
    ),
}


def attempt_publish(post, platform):
    """Publish `post` once. Returns (outcome, detail).

    outcome is "posted", "failed" or "unconfirmed". Never retries.
    Raises ValueError for an unknown platform and PublishBlocked if the post
    is posted, in flight or unconfirmed.
    """
    # Imported here: the package __init__ imports the publishers, and keeping
    # this lazy means importing publishing.service never forms a cycle.
    from . import PUBLISHERS

    publisher = PUBLISHERS.get(platform)
    if publisher is None:
        raise ValueError(f"Unsupported platform: {platform}")

    # Claim the post and commit "publishing" BEFORE any network call, so a
    # concurrent or later attempt sees it and is refused.
    with transaction.atomic():
        locked = type(post).objects.select_for_update().get(pk=post.pk)
        reason = BLOCKED_REASONS.get(locked.status)
        if reason:
            raise PublishBlocked(reason)
        locked.status = "publishing"
        locked.save(update_fields=["status"])
        text = locked.current_text

    update_fields = ["status"]
    try:
        external_id = publisher(text)
    except PublishUncertain as e:
        outcome, detail = "unconfirmed", str(e)
    except PublishError as e:
        outcome, detail = "failed", str(e)
    else:
        outcome, detail = "posted", ""
        # The publisher returns the platform's ID for the new post (may be "").
        locked.external_id = external_id or ""
        locked.confirmation = "api"
        update_fields += ["external_id", "confirmation"]

    locked.status = outcome
    locked.save(update_fields=update_fields)
    post.refresh_from_db()
    return outcome, detail
