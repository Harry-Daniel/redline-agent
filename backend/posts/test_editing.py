"""Edits must never undo a publish. LinkedIn and Ollama are mocked throughout.

The race: an edit starts, the post is published while the model is still
working, then the edit saves. It used to write the old "draft" status back,
which let the same post be sent to LinkedIn twice.
"""
from unittest import mock

import requests
from rest_framework.test import APIClient

from posts.models import Post
from posts.tests import PublishTestBase, http_response, ollama_reply
from publishing.linkedin import POSTS_URL

TWEAK_CALL = [{"function": {"name": "tweak_post", "arguments": {"instruction": "shorter"}}}]
FROZEN = ("publishing", "posted", "unconfirmed")


class EditPublishRaceTests(PublishTestBase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()

    def publish(self):
        return self.client.post(
            f"/api/posts/{self.post.pk}/publish/", {"platform": "linkedin"}, format="json"
        )

    def race(self, edit_target, path, body, first_outcome=None):
        """Publishes in the middle of an edit, then tries to publish again.

        Returns the edit's response. Asserts LinkedIn was contacted once.
        """
        outcomes = [first_outcome or http_response(201), http_response(201)]
        sent = []

        def fake_post(url, *args, **kwargs):  # Ollama and LinkedIn share requests.post
            if url != POSTS_URL:
                return ollama_reply(TWEAK_CALL)
            sent.append(kwargs["json"]["commentary"])
            outcome = outcomes[len(sent) - 1]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        def slow_edit(*args, **kwargs):
            self.publish()
            return "text from the edit"

        with mock.patch("requests.post", side_effect=fake_post):
            with mock.patch(edit_target, side_effect=slow_edit):
                res = self.client.post(path, body, format="json")
            again = self.publish()

        self.assertEqual(sent, ["Hello LinkedIn"])  # one send, of the original text
        self.assertEqual(again.status_code, 409)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed" if first_outcome else "posted")
        self.assertEqual(self.post.current_text, "Hello LinkedIn")
        return res

    def test_manual_edit(self):
        res = self.race("posts.views.tweak_post", "/api/posts/tweak/",
                        {"id": self.post.pk, "instruction": "x"})
        self.assertEqual(res.status_code, 409)
        self.assertIn("Not edited", res.json()["error"])

    def test_manual_edit_after_unconfirmed_publish(self):
        self.race("posts.views.tweak_post", "/api/posts/tweak/",
                  {"id": self.post.pk, "instruction": "x"}, requests.ReadTimeout())

    def test_goal_edit(self):
        res = self.race("posts.goal.tweak_post", "/api/posts/goal/",
                        {"post_id": self.post.pk, "goal": "improve it"})
        self.assertEqual(res.json()["outcome"], "blocked")
        self.assertNotIn("Nothing has been published", res.json()["reply"])

    def test_assistant_edit(self):
        res = self.race("posts.agent.tweak_post", "/api/posts/agent/",
                        {"post_id": self.post.pk, "message": "make it shorter"})
        self.assertEqual(res.json()["reply"], "Not edited: this post was already published.")

    def test_patch_does_not_write_an_old_status_back(self):
        from posts.serializers import PostSerializer

        real = PostSerializer.is_valid

        def publish_then_validate(serializer, **kwargs):
            Post.objects.filter(pk=self.post.pk).update(status="posted")
            return real(serializer, **kwargs)

        with mock.patch.object(PostSerializer, "is_valid", publish_then_validate):
            self.client.patch(
                f"/api/posts/{self.post.pk}/", {"original_text": "new"}, format="json"
            )
        self.post.refresh_from_db()
        self.assertEqual((self.post.status, self.post.original_text), ("posted", "new"))


class FrozenPostTests(PublishTestBase):
    """A publishing, posted or unconfirmed post is refused before the model edits it."""

    def test_every_mode_refuses(self):
        client = APIClient()
        cases = [
            ("posts.views.tweak_post", "/api/posts/tweak/", {"id": self.post.pk, "instruction": "x"}),
            ("posts.goal.tweak_post", "/api/posts/goal/", {"post_id": self.post.pk, "goal": "x"}),
            ("posts.agent.tweak_post", "/api/posts/agent/", {"post_id": self.post.pk, "message": "x"}),
        ]
        for frozen in FROZEN:
            Post.objects.filter(pk=self.post.pk).update(status=frozen)
            for target, path, body in cases:
                with self.subTest(status=frozen, path=path), \
                        mock.patch("requests.post", return_value=ollama_reply(TWEAK_CALL)), \
                        mock.patch(target) as edit:
                    res = client.post(path, body, format="json")
                    edit.assert_not_called()
                    said = res.json().get("error") or res.json().get("reply")
                    self.assertTrue(said.startswith("Not edited"), said)
                    self.post.refresh_from_db()
                    self.assertEqual(self.post.status, frozen)

    def test_failed_and_draft_posts_can_still_be_edited(self):
        for status in ("draft", "failed"):
            Post.objects.filter(pk=self.post.pk).update(status=status)
            with mock.patch("posts.views.tweak_post", return_value=f"edited {status}"):
                res = APIClient().post(
                    "/api/posts/tweak/", {"id": self.post.pk, "instruction": "x"}, format="json"
                )
            self.assertEqual(res.status_code, 200)
            self.post.refresh_from_db()
            self.assertEqual((self.post.status, self.post.current_text), (status, f"edited {status}"))
