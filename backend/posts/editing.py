"""The one place an edit to a post's text is saved.

A model edit can take minutes, and the post may be published in that time. So
an edit never writes back the row it loaded at the start: it re-reads the row
under a lock, refuses if the post is no longer editable, and saves the text only.
"""
from django.db import transaction

from .models import Post

LOCKED_REASONS = {
    "publishing": "this post is being published",
    "posted": "this post was already published",
    "unconfirmed": (
        "the last publish attempt is unconfirmed; check LinkedIn and resolve it first"
    ),
}


class EditBlocked(Exception):
    """The post is publishing, posted or unconfirmed, so its text is frozen."""


def ensure_editable(post):
    reason = LOCKED_REASONS.get(post.status)
    if reason:
        raise EditBlocked(reason)


def save_edit(post, new_text):
    """Saves `new_text` on `post`, or raises EditBlocked. Never writes status."""
    with transaction.atomic():
        # The same row lock attempt_publish takes, so the two can't interleave.
        locked = Post.objects.select_for_update().get(pk=post.pk)
        ensure_editable(locked)
        locked.current_text = new_text
        locked.save(update_fields=["current_text", "updated_at"])
    post.refresh_from_db()
