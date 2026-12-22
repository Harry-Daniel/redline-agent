"""Publishing-flow tests. Every HTTP call is mocked: nothing reaches LinkedIn or Ollama."""
import os
from unittest import mock

import requests
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APIClient

from connections.models import PlatformConnection
from posts.agent import _execute, _outcome_reply, _refusal_reply, run_agent
from posts.models import Post
from posts.post_urls import normalize_post_url
from publishing.errors import PublishBlocked, PublishError, PublishUncertain
from publishing.linkedin import POSTS_URL
from publishing.service import attempt_publish

LINKEDIN_POST = "publishing.linkedin.requests.post"


def http_response(status_code, text="", headers=None):
    res = mock.Mock()
    res.status_code = status_code
    res.text = text
    res.headers = headers or {}
    return res


class PublishTestBase(TestCase):
    def setUp(self):
        env = mock.patch.dict(os.environ, {"LINKEDIN_API_VERSION": "202501"})
        env.start()
        self.addCleanup(env.stop)
        PlatformConnection.objects.create(
            platform="linkedin",
            access_token="test-token",
            linkedin_member_urn="urn:li:person:test",
        )
        self.post = Post.objects.create(original_text="Hello LinkedIn")


class LinkedInErrorMappingTests(PublishTestBase):
    """The HTTP layer maps each failure to 'definitely not sent' or 'uncertain'."""

    def test_every_timeout_is_uncertain(self):
        from publishing.linkedin import publish_text

        for exc in (requests.ConnectTimeout(), requests.ReadTimeout(), requests.Timeout()):
            with self.subTest(exc=type(exc).__name__), \
                    mock.patch(LINKEDIN_POST, side_effect=exc), \
                    self.assertRaises(PublishUncertain):
                publish_text("x")

    def test_redirects_are_not_followed(self):
        from publishing.linkedin import publish_text

        with mock.patch(LINKEDIN_POST, return_value=http_response(201)) as m:
            publish_text("x")
        self.assertIs(m.call_args.kwargs["allow_redirects"], False)

    def test_uses_split_timeout(self):
        with mock.patch(LINKEDIN_POST, return_value=http_response(201)) as m:
            from publishing.linkedin import publish_text

            publish_text("x")
        self.assertEqual(m.call_args.kwargs["timeout"], (5, 30))

    def test_blocked_is_not_a_publish_error(self):
        self.assertFalse(issubclass(PublishBlocked, PublishError))


class AttemptPublishTests(PublishTestBase):
    def test_read_timeout_is_unconfirmed(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ReadTimeout()):
            outcome, detail = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "unconfirmed")
        self.assertIn("may or may not", detail)
        self.assertEqual(self.post.status, "unconfirmed")
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed")

    def test_dropped_connection_is_unconfirmed(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ConnectionError()):
            outcome, _ = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "unconfirmed")

    def test_connect_timeout_is_unconfirmed(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ConnectTimeout()):
            outcome, _ = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "unconfirmed")
        self.assertEqual(self.post.status, "unconfirmed")

    def test_unclear_status_codes_are_unconfirmed_and_cannot_be_resent(self):
        for code in (200, 202, 204, 302, 307, 408):
            post = Post.objects.create(original_text=f"post {code}")
            with self.subTest(code=code), \
                    mock.patch(LINKEDIN_POST, return_value=http_response(code)) as m:
                outcome, detail = attempt_publish(post, "linkedin")
                self.assertEqual((outcome, post.status), ("unconfirmed", "unconfirmed"))
                self.assertIn(str(code), detail)
                with self.assertRaises(PublishBlocked):
                    attempt_publish(post, "linkedin")
                self.assertEqual(m.call_count, 1)

    def test_4xx_is_failed(self):
        for code in (400, 401, 403, 404, 409, 422, 429):
            post = Post.objects.create(original_text=f"post {code}")
            with mock.patch(LINKEDIN_POST, return_value=http_response(code, "nope")):
                outcome, detail = attempt_publish(post, "linkedin")
            self.assertEqual(outcome, "failed", code)
            self.assertIn(str(code), detail)

    def test_500_is_unconfirmed(self):
        for code in (500, 502, 503, 504):
            post = Post.objects.create(original_text=f"post {code}")
            with mock.patch(LINKEDIN_POST, return_value=http_response(code)):
                outcome, _ = attempt_publish(post, "linkedin")
            self.assertEqual(outcome, "unconfirmed", code)
            self.assertEqual(post.status, "unconfirmed")

    def test_201_is_posted(self):
        with mock.patch(
            LINKEDIN_POST, return_value=http_response(201, headers={"x-restli-id": "urn:1"})
        ):
            outcome, _ = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "posted")
        self.assertEqual(self.post.status, "posted")

    def test_201_stores_external_id_and_api_confirmation(self):
        with mock.patch(
            LINKEDIN_POST,
            return_value=http_response(201, headers={"x-restli-id": "urn:li:share:123"}),
        ):
            attempt_publish(self.post, "linkedin")
        fresh = Post.objects.get(pk=self.post.pk)
        self.assertEqual(fresh.status, "posted")
        self.assertEqual(fresh.external_id, "urn:li:share:123")
        self.assertEqual(fresh.confirmation, "api")
        self.assertEqual(fresh.post_url, "")

    def test_201_without_header_still_posted_with_api_confirmation(self):
        with mock.patch(LINKEDIN_POST, return_value=http_response(201)):
            outcome, _ = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "posted")
        self.assertEqual((self.post.external_id, self.post.confirmation), ("", "api"))

    def test_non_posted_outcomes_leave_evidence_empty(self):
        cases = [requests.ReadTimeout(), requests.ConnectTimeout()]
        for exc in cases:
            post = Post.objects.create(original_text=type(exc).__name__)
            with mock.patch(LINKEDIN_POST, side_effect=exc):
                attempt_publish(post, "linkedin")
            self.assertEqual((post.external_id, post.confirmation), ("", ""))

    def test_token_expired_is_failed_and_nothing_sent(self):
        from django.utils import timezone
        from datetime import timedelta

        PlatformConnection.objects.update(expires_at=timezone.now() - timedelta(days=1))
        with mock.patch(LINKEDIN_POST) as m:
            outcome, detail = attempt_publish(self.post, "linkedin")
        self.assertEqual(outcome, "failed")
        self.assertIn("expired", detail)
        m.assert_not_called()

    def assert_failed_without_sending(self, expected_in_detail):
        with mock.patch(LINKEDIN_POST) as m:
            outcome, detail = attempt_publish(self.post, "linkedin")
        m.assert_not_called()
        self.assertEqual(outcome, "failed")
        self.assertIn(expected_in_detail, detail)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "failed")

    def test_missing_env_var_is_failed_and_nothing_sent(self):
        with mock.patch.dict(os.environ):
            del os.environ["LINKEDIN_API_VERSION"]
            self.assert_failed_without_sending("LINKEDIN_API_VERSION")

    def test_empty_env_var_is_failed_and_nothing_sent(self):
        with mock.patch.dict(os.environ, {"LINKEDIN_API_VERSION": ""}):
            self.assert_failed_without_sending("LINKEDIN_API_VERSION")

    def test_not_connected_is_failed_and_nothing_sent(self):
        PlatformConnection.objects.all().delete()
        self.assert_failed_without_sending("isn't connected")

    def test_no_stored_token_is_failed_and_nothing_sent(self):
        PlatformConnection.objects.update(access_token="")
        self.assert_failed_without_sending("No LinkedIn token")

    def test_missing_member_urn_is_failed_and_nothing_sent(self):
        PlatformConnection.objects.update(linkedin_member_urn="")
        self.assert_failed_without_sending("account ID is missing")

    def test_unknown_platform_raises_value_error(self):
        with mock.patch(LINKEDIN_POST) as m:
            with self.assertRaises(ValueError):
                attempt_publish(self.post, "myspace")
        m.assert_not_called()
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "draft")

    def test_blocked_statuses_never_send(self):
        for blocked in ("unconfirmed", "publishing", "posted"):
            Post.objects.filter(pk=self.post.pk).update(status=blocked)
            with mock.patch(LINKEDIN_POST) as m:
                with self.assertRaises(PublishBlocked):
                    attempt_publish(self.post, "linkedin")
            m.assert_not_called()
            self.post.refresh_from_db()
            self.assertEqual(self.post.status, blocked)

    def test_second_attempt_after_unconfirmed_is_blocked(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ReadTimeout()) as m:
            attempt_publish(self.post, "linkedin")
            with self.assertRaises(PublishBlocked):
                attempt_publish(self.post, "linkedin")
        self.assertEqual(m.call_count, 1)

    def test_blocked_check_uses_database_not_stale_instance(self):
        stale = Post.objects.get(pk=self.post.pk)
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        self.assertEqual(stale.status, "draft")
        with mock.patch(LINKEDIN_POST) as m:
            with self.assertRaises(PublishBlocked):
                attempt_publish(stale, "linkedin")
        m.assert_not_called()

    def test_failed_post_can_be_published_again(self):
        with mock.patch(LINKEDIN_POST, return_value=http_response(400)):
            self.assertEqual(attempt_publish(self.post, "linkedin")[0], "failed")
        with mock.patch(LINKEDIN_POST, return_value=http_response(201)) as m:
            self.assertEqual(attempt_publish(self.post, "linkedin")[0], "posted")
        m.assert_called_once()

    def test_status_is_publishing_in_db_when_request_is_sent(self):
        seen = {}

        def fake_post(*args, **kwargs):
            seen["status"] = Post.objects.get(pk=self.post.pk).status
            seen["commentary"] = kwargs["json"]["commentary"]
            return http_response(201)

        self.post.current_text = "Edited text"
        self.post.save()
        with mock.patch(LINKEDIN_POST, side_effect=fake_post):
            attempt_publish(self.post, "linkedin")
        self.assertEqual(seen["status"], "publishing")
        self.assertEqual(seen["commentary"], "Edited text")


class PublishEndpointTests(PublishTestBase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()

    def url(self, action):
        return f"/api/posts/{self.post.pk}/{action}/"

    def test_posted_returns_200(self):
        with mock.patch(LINKEDIN_POST, return_value=http_response(201)):
            res = self.client.post(self.url("publish"), {"platform": "linkedin"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "posted")

    def test_unconfirmed_returns_202_with_detail(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ReadTimeout()):
            res = self.client.post(self.url("publish"), {"platform": "linkedin"}, format="json")
        self.assertEqual(res.status_code, 202)
        body = res.json()
        self.assertEqual(body["status"], "unconfirmed")
        self.assertEqual(body["id"], self.post.pk)
        self.assertIn("may or may not", body["detail"])

    def test_failed_returns_502(self):
        with mock.patch(LINKEDIN_POST, return_value=http_response(403, "forbidden")):
            res = self.client.post(self.url("publish"), {"platform": "linkedin"}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertIn("403", res.json()["error"])

    def test_blocked_returns_409_and_does_not_send(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        with mock.patch(LINKEDIN_POST) as m:
            res = self.client.post(self.url("publish"), {"platform": "linkedin"}, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertTrue(res.json()["error"].startswith("Not sent: "))
        m.assert_not_called()

    def test_unknown_platform_returns_400(self):
        with mock.patch(LINKEDIN_POST) as m:
            res = self.client.post(self.url("publish"), {"platform": "myspace"}, format="json")
        self.assertEqual(res.status_code, 400)
        m.assert_not_called()

    def test_resolve_posted_with_valid_url(self):
        for i, start in enumerate(("unconfirmed", "publishing")):
            Post.objects.filter(pk=self.post.pk).update(status=start, post_url="")
            url = f"https://www.linkedin.com/feed/update/urn:li:share:{i}/"
            res = self.client.post(
                self.url("resolve"), {"result": "posted", "url": url}, format="json"
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["status"], "posted")
            stored = url.rstrip("/")  # normalized: trailing slash dropped
            self.assertEqual(body["post_url"], stored)
            self.assertEqual(body["confirmation"], "manual")
            self.post.refresh_from_db()
            self.assertEqual(
                (self.post.status, self.post.post_url, self.post.confirmation),
                ("posted", stored, "manual"),
            )

    def test_resolve_posted_without_url_returns_400(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        for body in ({"result": "posted"}, {"result": "posted", "url": ""},
                     {"result": "posted", "url": "   "}):
            res = self.client.post(self.url("resolve"), body, format="json")
            self.assertEqual(res.status_code, 400, body)
            self.assertIn("url", res.json()["error"])
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed")

    def test_resolve_posted_with_bad_url_returns_400(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        bad = [
            "https://example.com/post/1",
            "http://www.linkedin.com/feed/update/urn:li:share:1/",  # not https
            "https://evil-linkedin.com/feed/update/1",
            "https://linkedin.com.evil.com/feed/update/1",
            "https://www.linkedin.com@evil.com/feed/update/1",
            "linkedin.com/feed/update/1",
            "https://user@www.linkedin.com/feed/update/1",
            "https://www.linkedin.com:8443/feed/update/1",
            "https://www.linkedin.com/" + "a" * 600,  # over max_length (500)
        ]
        for url in bad:
            res = self.client.post(
                self.url("resolve"), {"result": "posted", "url": url}, format="json"
            )
            self.assertEqual(res.status_code, 400, url)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed")
        self.assertEqual(self.post.post_url, "")

    def test_resolve_accepts_bare_linkedin_host(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"),
            {"result": "posted", "url": "https://linkedin.com/posts/abc"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)

    def test_resolve_duplicate_url_returns_409(self):
        url = "https://www.linkedin.com/feed/update/urn:li:share:42/"
        Post.objects.create(original_text="other", status="posted", post_url=url,
                            confirmation="manual")
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"), {"result": "posted", "url": url}, format="json"
        )
        self.assertEqual(res.status_code, 409)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed")
        self.assertEqual(self.post.post_url, "")

    def test_resolve_check_order(self):
        # Bad result beats wrong status; wrong status beats a bad url.
        Post.objects.filter(pk=self.post.pk).update(status="posted")
        res = self.client.post(self.url("resolve"), {"result": "maybe"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.post(
            self.url("resolve"), {"result": "posted", "url": "nope"}, format="json"
        )
        self.assertEqual(res.status_code, 409)

    def test_resolve_not_posted_ignores_url(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"),
            {"result": "not_posted", "confirm": True, "url": "https://example.com/whatever"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "failed")
        self.assertEqual(self.post.post_url, "")
        self.assertEqual(self.post.confirmation, "")

    def test_evidence_fields_are_read_only_via_patch(self):
        res = self.client.patch(
            f"/api/posts/{self.post.pk}/",
            {
                "post_url": "https://www.linkedin.com/feed/update/urn:li:share:9/",
                "external_id": "urn:li:share:9",
                "confirmation": "manual",
                "original_text": "changed",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.post.refresh_from_db()
        self.assertEqual(self.post.original_text, "changed")  # PATCH itself worked
        self.assertEqual(self.post.post_url, "")
        self.assertEqual(self.post.external_id, "")
        self.assertEqual(self.post.confirmation, "")

    def test_resolve_not_posted_allows_retry(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"), {"result": "not_posted", "confirm": True}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "failed")
        with mock.patch(LINKEDIN_POST, return_value=http_response(201)):
            res = self.client.post(self.url("publish"), {"platform": "linkedin"}, format="json")
        self.assertEqual(res.status_code, 200)

    def test_resolve_not_posted_needs_explicit_confirmation(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        for extra in ({}, {"confirm": False}, {"confirm": "true"}, {"confirm": 1}):
            with self.subTest(extra=extra), self.assertNoLogs("posts.views", "WARNING"):
                res = self.client.post(
                    self.url("resolve"), {"result": "not_posted", **extra}, format="json"
                )
                self.assertEqual(res.status_code, 400)
                self.assertIn("confirm", res.json()["error"])
                self.post.refresh_from_db()
                self.assertEqual(self.post.status, "unconfirmed")

    def test_resolve_not_posted_is_logged(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        with self.assertLogs("posts.views", "WARNING") as logs:
            self.client.post(
                self.url("resolve"), {"result": "not_posted", "confirm": True}, format="json"
            )
        self.assertEqual(len(logs.output), 1)
        self.assertIn(f"Post {self.post.pk} marked NOT POSTED", logs.output[0])
        self.assertIn("was unconfirmed", logs.output[0])

    def test_resolve_on_posted_post_returns_409(self):
        url = "https://www.linkedin.com/feed/update/urn:li:share:7"
        Post.objects.filter(pk=self.post.pk).update(status="posted")
        for body in ({"result": "posted", "url": url}, {"result": "not_posted"}):
            res = self.client.post(self.url("resolve"), body, format="json")
            self.assertEqual(res.status_code, 409, body)
            self.post.refresh_from_db()
            self.assertEqual((self.post.status, self.post.post_url), ("posted", ""))

    def test_resolve_not_posted_rejected_outside_unconfirmed_and_publishing(self):
        for start in ("draft", "scheduled", "failed"):
            Post.objects.filter(pk=self.post.pk).update(status=start)
            res = self.client.post(
                self.url("resolve"), {"result": "not_posted"}, format="json"
            )
            self.assertEqual(res.status_code, 409, start)
            self.post.refresh_from_db()
            self.assertEqual(self.post.status, start)

    def test_resolve_posted_from_draft_scheduled_and_failed(self):
        for i, start in enumerate(("draft", "failed", "scheduled")):
            Post.objects.filter(pk=self.post.pk).update(
                status=start, post_url="", confirmation=""
            )
            url = f"https://www.linkedin.com/feed/update/urn:li:share:10{i}"
            res = self.client.post(
                self.url("resolve"), {"result": "posted", "url": url}, format="json"
            )
            self.assertEqual(res.status_code, 200, start)
            self.post.refresh_from_db()
            self.assertEqual(
                (self.post.status, self.post.post_url, self.post.confirmation),
                ("posted", url, "manual"),
            )

    def test_resolve_posted_from_draft_still_requires_url(self):
        Post.objects.filter(pk=self.post.pk).update(status="draft")
        res = self.client.post(self.url("resolve"), {"result": "posted"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "draft")

    def test_resolve_duplicate_ignores_tracking_params_and_slash(self):
        Post.objects.create(
            original_text="other",
            status="posted",
            post_url="https://www.linkedin.com/feed/update/urn:li:share:55/?utm_source=a",
            confirmation="manual",
        )
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"),
            {
                "result": "posted",
                "url": "  https://WWW.LinkedIn.com/feed/update/urn:li:share:55"
                "?trk=public_post&utm_medium=x#comments  ",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 409)
        self.post.refresh_from_db()
        self.assertEqual((self.post.status, self.post.post_url), ("unconfirmed", ""))

    def test_resolve_unique_constraint_race_returns_409(self):
        # Simulate another request storing the URL after the duplicate check:
        # the check says "free", and the database constraint has to catch it.
        url = "https://www.linkedin.com/feed/update/urn:li:share:77"
        Post.objects.create(original_text="other", status="posted", post_url=url,
                            confirmation="manual")
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        with mock.patch("posts.views.post_url_taken", return_value=False):
            res = self.client.post(
                self.url("resolve"), {"result": "posted", "url": url}, format="json"
            )
        self.assertEqual(res.status_code, 409)
        self.assertIn("already linked", res.json()["error"])
        self.post.refresh_from_db()
        self.assertEqual((self.post.status, self.post.post_url), ("unconfirmed", ""))

    def test_resolve_stores_url_longer_than_200_chars(self):
        url = "https://www.linkedin.com/posts/" + "a" * 250
        self.assertGreater(len(url), 200)
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        res = self.client.post(
            self.url("resolve"), {"result": "posted", "url": url}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.post.refresh_from_db()
        self.assertEqual(self.post.post_url, url)

    def test_status_is_read_only_via_patch(self):
        res = self.client.patch(
            f"/api/posts/{self.post.pk}/", {"status": "posted"}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "draft")
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "draft")

    def test_create_ignores_status_and_defaults_to_draft(self):
        res = self.client.post(
            "/api/posts/", {"original_text": "new", "status": "posted"}, format="json"
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["status"], "draft")
        self.assertEqual(Post.objects.get(pk=res.json()["id"]).status, "draft")

    def test_resolve_bad_result_returns_400(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        for body in ({"result": "maybe"}, {}):
            res = self.client.post(self.url("resolve"), body, format="json")
            self.assertEqual(res.status_code, 400)
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "unconfirmed")


class NormalizePostUrlTests(TestCase):
    def test_strips_query_fragment_and_trailing_slash(self):
        self.assertEqual(
            normalize_post_url(
                " https://www.linkedin.com/feed/update/urn:li:share:1/?utm_source=x#c "
            ),
            "https://www.linkedin.com/feed/update/urn:li:share:1",
        )

    def test_lowercases_host_but_not_path(self):
        self.assertEqual(
            normalize_post_url("https://WWW.LinkedIn.COM/posts/AbC-123/"),
            "https://www.linkedin.com/posts/AbC-123",
        )

    def test_tracking_variants_normalize_equal(self):
        a = "https://www.linkedin.com/posts/abc?trk=feed"
        b = "https://www.linkedin.com/posts/abc/?utm_source=share&utm_medium=x"
        self.assertEqual(normalize_post_url(a), normalize_post_url(b))

    def test_rejects_non_linkedin_and_non_https(self):
        for url in ("http://www.linkedin.com/posts/a", "https://example.com/a",
                    "https://notlinkedin.com/a", "https://linkedin.com.evil.com/a",
                    "", "   ", None, 42):
            with self.assertRaises(ValueError, msg=repr(url)):
                normalize_post_url(url)

    def test_accepts_bare_host_and_subdomains(self):
        self.assertEqual(normalize_post_url("https://linkedin.com/posts/a"),
                         "https://linkedin.com/posts/a")
        self.assertEqual(normalize_post_url("https://uk.linkedin.com/posts/a"),
                         "https://uk.linkedin.com/posts/a")


class PostUrlConstraintTests(TestCase):
    def test_duplicate_nonblank_url_violates_constraint(self):
        url = "https://www.linkedin.com/posts/dup"
        Post.objects.create(original_text="a", post_url=url)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Post.objects.create(original_text="b", post_url=url + "/?trk=x")

    def test_blank_urls_are_exempt(self):
        Post.objects.create(original_text="a")
        Post.objects.create(original_text="b")
        self.assertEqual(Post.objects.filter(post_url="").count(), 2)


def ollama_reply(tool_calls=None, content=""):
    res = mock.Mock()
    res.raise_for_status.return_value = None
    res.json.return_value = {
        "message": {"role": "assistant", "content": content, "tool_calls": tool_calls or []}
    }
    return res


PUBLISH_CALL = [{"function": {"name": "publish_post", "arguments": {"platform": "linkedin"}}}]


class AgentPublishTests(PublishTestBase):
    def test_execute_returns_unconfirmed_text(self):
        with mock.patch(LINKEDIN_POST, side_effect=requests.ReadTimeout()):
            result, post = _execute(self.post, "publish_post", {"platform": "linkedin"},
                                    True, False, False)
        self.assertTrue(result.startswith("UNCONFIRMED: "))
        self.assertIn("Do not retry. Tell the user to check LinkedIn.", result)
        self.assertEqual(post.status, "unconfirmed")

    def test_execute_refuses_after_unconfirmed_without_sending(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        with mock.patch(LINKEDIN_POST) as m:
            result, _ = _execute(self.post, "publish_post", {"platform": "linkedin"},
                                 True, False, False)
        m.assert_not_called()
        self.assertTrue(result.startswith("Refused: "))
        self.assertIn("unconfirmed", _refusal_reply(result))

    def test_execute_refuses_already_published(self):
        Post.objects.filter(pk=self.post.pk).update(status="posted")
        with mock.patch(LINKEDIN_POST) as m:
            result, _ = _execute(self.post, "publish_post", {"platform": "linkedin"},
                                 True, False, False)
        m.assert_not_called()
        self.assertEqual(_refusal_reply(result), "This post was already published.")

    def test_dry_run_covers_the_assistant_but_not_the_publish_button(self):
        with self.settings(AGENT_DRY_RUN=True), mock.patch(
            "requests.post", side_effect=[ollama_reply(PUBLISH_CALL), ollama_reply(content="ok")]
        ):
            res = APIClient().post(
                "/api/posts/agent/", {"post_id": self.post.pk, "message": "post it"}, format="json"
            )
        self.assertTrue(res.json()["steps"][0]["result"].startswith("DRY RUN"))
        self.assertEqual(res.json()["post"]["status"], "draft")

        with self.settings(AGENT_DRY_RUN=True), mock.patch(
            LINKEDIN_POST, return_value=http_response(201)
        ) as m:
            res = APIClient().post(
                f"/api/posts/{self.post.pk}/publish/", {"platform": "linkedin"}, format="json"
            )
        m.assert_called_once()
        self.assertEqual(res.json()["status"], "posted")

    def test_execute_dry_run_does_not_send(self):
        with mock.patch(LINKEDIN_POST) as m:
            result, _ = _execute(self.post, "publish_post", {"platform": "linkedin"},
                                 True, True, False)
        m.assert_not_called()
        self.assertTrue(result.startswith("DRY RUN"))
        self.post.refresh_from_db()
        self.assertEqual(self.post.status, "draft")

    def test_run_agent_unconfirmed_does_not_retry(self):
        # requests.post is shared by the Ollama and LinkedIn calls: route on URL.
        # The model asks to publish twice; LinkedIn must only be hit once.
        model_turns = [
            ollama_reply(PUBLISH_CALL),
            ollama_reply(PUBLISH_CALL),
            ollama_reply(content="Done."),
        ]
        linkedin_calls = []

        def fake_post(url, *args, **kwargs):
            if url == POSTS_URL:
                linkedin_calls.append(url)
                raise requests.ReadTimeout()
            return model_turns.pop(0)

        with mock.patch("requests.post", side_effect=fake_post):
            reply, steps, post = run_agent(self.post, "post it", dry_run=False)

        self.assertEqual(len(linkedin_calls), 1)
        self.assertTrue(steps[0]["result"].startswith("UNCONFIRMED"))
        self.assertTrue(reply.startswith("Unconfirmed: LinkedIn didn't give a clear answer"))
        post.refresh_from_db()
        self.assertEqual(post.status, "unconfirmed")

    def test_run_agent_refused_returns_early(self):
        Post.objects.filter(pk=self.post.pk).update(status="unconfirmed")
        model_turns = [ollama_reply(PUBLISH_CALL)]

        def fake_post(url, *args, **kwargs):
            self.assertNotEqual(url, POSTS_URL, "LinkedIn must not be called")
            return model_turns.pop(0)

        with mock.patch("requests.post", side_effect=fake_post):
            reply, steps, _ = run_agent(self.post, "post it", dry_run=False)
        self.assertEqual(len(steps), 1)
        self.assertEqual(
            reply,
            "The last publish attempt is unconfirmed. Check LinkedIn and resolve it "
            "in the app before trying again.",
        )

    def test_execute_success_stores_external_id(self):
        with mock.patch(
            LINKEDIN_POST,
            return_value=http_response(201, headers={"x-restli-id": "urn:li:share:7"}),
        ):
            result, post = _execute(self.post, "publish_post", {"platform": "linkedin"},
                                    True, False, False)
        self.assertEqual(result, "Published successfully.")
        self.assertEqual(_outcome_reply("x", [{"tool": "publish_post", "result": result}]),
                         "Published to LinkedIn.")
        post.refresh_from_db()
        self.assertEqual((post.status, post.external_id, post.confirmation),
                         ("posted", "urn:li:share:7", "api"))

    def test_outcome_reply_ordering(self):
        steps = [{"tool": "publish_post", "result": "UNCONFIRMED: lost. Do not retry."}]
        self.assertTrue(_outcome_reply("x", steps).startswith("Unconfirmed:"))
        steps = [{"tool": "publish_post", "result": "Publish failed: 403"}]
        self.assertEqual(_outcome_reply("x", steps), "Publish failed: 403")
