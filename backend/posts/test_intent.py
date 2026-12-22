"""The publish-permission check: an instruction to publish, not just the word."""
from unittest import mock

from django.test import SimpleTestCase

from posts.agent import run_agent
from posts.intent import wants_to_post
from posts.tests import PUBLISH_CALL, PublishTestBase, ollama_reply

ALLOWED = [
    "post it", "Post it.", "Post!", "publish", "Publish this now", "post to LinkedIn",
    "Please publish the draft on LinkedIn", "share it on LinkedIn", "go live",
    "Yes, post it", "ok post it please", "Looks good, publish it", "Go ahead and post it",
    "Can you post it?", "Could you please publish this?",
    "make it shorter and post it", "Make it shorter, then publish it.",
    "Fix the typo in my intro and then post it to LinkedIn", "Make it shorter. Post it.",
    "Post it, thanks",
]
REFUSED = [
    "", "make it shorter",
    # The word is there, the instruction isn't.
    "Write about my plan to publish a book",
    "make this post now sound friendlier",
    "I can't wait to share this with you, make it warmer",
    "Write a post about how I publish it every week",
    "Write about how I edit and publish",
    "Make it about how I write it and publish it",
    "Write about my routine and publish it",
    "This post is too long",
    "Improve the post",
    # Text for the post, not an order.
    'Add the line "post it"', "End with “just write, then post it”",
    "Change the ending to: stop waiting, post it",
    "Rewrite it in this style:\nWrite daily.\nPost it.",
    # Not now, or no.
    "don't post it", "Don’t post it", "do not publish this", "Make it shorter but don't post it",
    "post it tomorrow", "Post it when I say so", "If it looks good, post it", "not yet, post it later",
    # Questions.
    "Should I post it?", "Can I post this?", "post it?",
]


class WantsToPostTests(SimpleTestCase):
    def test_instructions_are_allowed(self):
        for message in ALLOWED:
            with self.subTest(message=message):
                self.assertTrue(wants_to_post(message))

    def test_everything_else_is_refused(self):
        for message in REFUSED:
            with self.subTest(message=message):
                self.assertFalse(wants_to_post(message))


class AssistantPermissionTests(PublishTestBase):
    def test_model_cannot_publish_from_a_mention(self):
        with mock.patch("requests.post", return_value=ollama_reply(PUBLISH_CALL)) as m:
            _, steps, post = run_agent(
                self.post, "Write about my plan to publish a book", dry_run=False
            )
        self.assertEqual(m.call_count, 1)  # the model only; never LinkedIn
        self.assertTrue(steps[0]["result"].startswith("Refused: the user did not ask"))
        self.assertEqual(post.status, "draft")
