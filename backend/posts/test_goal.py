"""Goal-driven agent tests. Ollama is scripted, the writer is mocked, nothing is published."""
from unittest import mock

import requests
from django.test import TestCase
from rest_framework.test import APIClient

from posts import goal as goal_module
from posts.checks import check_post, parse_constraints
from posts.goal import MAX_TWEAKS, run_goal
from posts.models import Post

CHAT = "posts.goal.requests.post"
WRITE = "posts.goal.write_post"
TWEAK = "posts.goal.tweak_post"

SHORT = "I built my first social media tool and I am proud."  # 11 words
LONG = " ".join(["word"] * 30)


def chat(tool=None, **args):
    """One scripted Ollama /api/chat response."""
    message = {"role": "assistant", "content": ""}
    if tool:
        message["tool_calls"] = [{"function": {"name": tool, "arguments": args}}]
    else:
        message["content"] = "All good."
    res = mock.Mock()
    res.raise_for_status.return_value = None
    res.json.return_value = {"message": message}
    return res


class ParseConstraintsTests(TestCase):
    def test_under_and_no_hashtags(self):
        self.assertEqual(
            parse_constraints("Announce my tool. Under 60 words, no hashtags."),
            {"max_words": 59, "no_hashtags": True},
        )

    def test_under_is_exclusive(self):
        self.assertEqual(parse_constraints("under 60 words"), {"max_words": 59})

    def test_strict_max_phrases_are_exclusive(self):
        for phrase in ("below", "less than", "fewer than", "Under"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse_constraints(f"{phrase} 60 words"), {"max_words": 59})

    def test_at_most_60_is_inclusive(self):
        self.assertEqual(parse_constraints("at most 60 words"), {"max_words": 60})

    def test_no_more_than_60_is_inclusive(self):
        self.assertEqual(parse_constraints("no more than 60 words"), {"max_words": 60})

    def test_max_phrases_are_inclusive(self):
        for goal in ("max 60 words", "maximum of 60 words", "60 words max", "60 words or less"):
            with self.subTest(goal=goal):
                self.assertEqual(parse_constraints(goal), {"max_words": 60})

    def test_60_words_or_fewer_is_inclusive(self):
        self.assertEqual(parse_constraints("60 words or fewer"), {"max_words": 60})

    def test_over_is_exclusive(self):
        self.assertEqual(parse_constraints("over 80 words"), {"min_words": 81})

    def test_more_than_is_exclusive(self):
        self.assertEqual(parse_constraints("more than 80 words"), {"min_words": 81})

    def test_at_least_is_inclusive(self):
        self.assertEqual(parse_constraints("at least 80 words"), {"min_words": 80})

    def test_minimum_is_inclusive(self):
        for goal in ("min 80 words", "minimum of 80 words"):
            with self.subTest(goal=goal):
                self.assertEqual(parse_constraints(goal), {"min_words": 80})

    def test_under_1_word_is_too_small(self):
        with self.assertRaisesRegex(ValueError, "word limit is too small"):
            parse_constraints("under 1 word")

    def test_at_least_50_and_under_50_conflict(self):
        with self.assertRaisesRegex(ValueError, "minimum length above its maximum"):
            parse_constraints("at least 50 words and under 50 words")

    def test_at_least_50_and_at_most_50_is_allowed(self):
        self.assertEqual(
            parse_constraints("at least 50 words and at most 50 words"),
            {"min_words": 50, "max_words": 50},
        )

    def test_at_most(self):
        self.assertEqual(parse_constraints("at most 40 words"), {"max_words": 40})

    def test_words_or_fewer(self):
        self.assertEqual(parse_constraints("60 words or fewer please"), {"max_words": 60})

    def test_no_more_than_is_not_a_minimum(self):
        c = parse_constraints("no more than 50 words")
        self.assertEqual(c, {"max_words": 50})
        self.assertNotIn("min_words", c)

    def test_conflicting_limits_raise(self):
        with self.assertRaises(ValueError):
            parse_constraints("at least 30 words but under 20 words")

    def test_no_limits(self):
        self.assertEqual(parse_constraints("Write something upbeat about my launch."), {})

    def test_no_emojis(self):
        self.assertEqual(parse_constraints("Keep it clean, no emojis."), {"no_emojis": True})


class CheckPostTests(TestCase):
    def test_over_limit(self):
        v = check_post(LONG, {"max_words": 20})
        self.assertFalse(v["passed"])
        self.assertEqual(v["words"], 30)
        self.assertIn("too long", v["problems"][0])
        self.assertIn("Shorten", v["fixes"][0])

    def test_under_minimum(self):
        v = check_post("Too short.", {"min_words": 10})
        self.assertFalse(v["passed"])
        self.assertIn("too short", v["problems"][0])
        self.assertIn("Expand", v["fixes"][0])

    def test_hashtags(self):
        v = check_post("Launch day #tools #ai", {"no_hashtags": True})
        self.assertFalse(v["passed"])
        self.assertEqual(v["hashtags"], 2)
        self.assertEqual(v["fixes"], ["Remove all hashtags."])

    def test_emojis(self):
        v = check_post("Launch day \U0001F680", {"no_emojis": True})
        self.assertFalse(v["passed"])
        self.assertEqual(v["emojis"], 1)
        self.assertEqual(v["fixes"], ["Remove all emojis."])

    def test_passing_post(self):
        v = check_post(
            SHORT, {"max_words": 20, "min_words": 5, "no_hashtags": True, "no_emojis": True}
        )
        self.assertTrue(v["passed"])
        self.assertEqual(v["problems"], [])
        self.assertEqual(v["fixes"], [])


class GoalTestBase(TestCase):
    """Patches the model, writer and editor, and fails loudly if anything publishes."""

    def setUp(self):
        self.chat = self._patch(CHAT)
        self.write = self._patch(WRITE)
        self.tweak = self._patch(TWEAK)
        self.publisher = mock.Mock(side_effect=AssertionError("published"))
        p = mock.patch.dict("publishing.PUBLISHERS", {"linkedin": self.publisher})
        p.start()
        self.addCleanup(p.stop)
        self.attempt_service = self._patch(
            "publishing.service.attempt_publish", side_effect=AssertionError("published")
        )
        self.attempt_agent = self._patch(
            "posts.agent.attempt_publish", side_effect=AssertionError("published")
        )
        self.attempt_views = self._patch(
            "posts.views.attempt_publish", side_effect=AssertionError("published")
        )

    def _patch(self, target, **kwargs):
        p = mock.patch(target, **kwargs)
        m = p.start()
        self.addCleanup(p.stop)
        return m

    def tearDown(self):
        self.publisher.assert_not_called()
        self.attempt_service.assert_not_called()
        self.attempt_agent.assert_not_called()
        self.attempt_views.assert_not_called()
        for post in Post.objects.all():
            self.assertEqual(post.status, "draft")

    def tools(self, steps):
        return [s["tool"] for s in steps]


class RunGoalTests(GoalTestBase):
    def test_first_draft_passes(self):
        self.chat.side_effect = [chat("write_post")]
        self.write.return_value = SHORT
        goal = "Announce my tool. Under 20 words, no hashtags."

        reply, steps, post, outcome = run_goal(None, goal, parse_constraints(goal))

        self.assertEqual(outcome, "passed")
        self.assertIn("first draft already meets every check", reply)
        self.write.assert_called_once_with(goal)
        self.tweak.assert_not_called()
        self.assertEqual(self.tools(steps), ["write_post", "check_post"])
        self.assertEqual(post.current_text, SHORT)

    def test_fails_then_one_tweak_passes(self):
        self.chat.side_effect = [chat("write_post"), chat("tweak_post", instruction="Shorter.")]
        self.write.return_value = LONG
        self.tweak.return_value = SHORT

        reply, steps, post, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "passed")
        self.assertIn("after 1 edit.", reply)
        self.assertEqual(
            self.tools(steps), ["write_post", "check_post", "tweak_post", "check_post"]
        )
        self.assertTrue(steps[1]["result"].startswith("Check FAILED"))
        self.assertTrue(steps[3]["result"].startswith("Check passed"))
        post.refresh_from_db()
        self.assertEqual(post.current_text, SHORT)

    def test_keeps_failing_stops_at_max_tweaks(self):
        self.chat.side_effect = [chat("write_post")] + [
            chat("tweak_post", instruction="Shorter.") for _ in range(10)
        ]
        self.write.return_value = LONG
        self.tweak.side_effect = [LONG + f" v{i}" for i in range(10)]

        reply, steps, post, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "max_tweaks")
        self.assertEqual(self.tweak.call_count, MAX_TWEAKS)
        self.assertEqual(self.tools(steps).count("tweak_post"), 4)
        self.assertIn("Stopped after 4 edits", reply)
        self.assertIn("Check FAILED", reply)

    def test_identical_tweak_stops_with_no_change(self):
        self.chat.side_effect = [chat("write_post"), chat("tweak_post", instruction="Shorter.")]
        self.write.return_value = LONG
        self.tweak.return_value = LONG

        reply, steps, post, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "no_change")
        self.assertEqual(steps[-1], {
            "tool": "tweak_post",
            "args": {"instruction": "Shorter."},
            "result": "The edit changed nothing.",
        })
        self.assertEqual(self.chat.call_count, 2)

    def test_goal_without_limits_is_unchecked_after_one_edit(self):
        self.chat.side_effect = [chat("write_post"), chat("tweak_post", instruction="x")]
        self.write.return_value = SHORT

        reply, steps, post, outcome = run_goal(None, "Something upbeat.", {})

        self.assertEqual(outcome, "unchecked")
        self.assertEqual(self.tools(steps), ["write_post"])
        self.assertEqual(self.chat.call_count, 1)
        self.tweak.assert_not_called()
        self.assertIn("no measurable limits", reply)

    def test_model_stops_without_tool_call(self):
        self.chat.side_effect = [chat()]

        reply, steps, post, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "model_stopped")
        self.assertIsNone(post)
        self.assertEqual(steps, [])
        self.assertIn("No draft was produced", reply)

    def test_existing_failing_post_gets_initial_check_and_edit(self):
        existing = Post.objects.create(original_text="Launch day #tools")
        self.chat.side_effect = [chat("tweak_post", instruction="Drop the tag.")]
        self.tweak.return_value = "Launch day"

        reply, steps, post, outcome = run_goal(existing, "no hashtags", {"no_hashtags": True})

        self.assertEqual(outcome, "passed")
        self.assertEqual(self.tools(steps), ["check_post", "tweak_post", "check_post"])
        self.assertTrue(steps[0]["result"].startswith("Check FAILED"))
        first_user_msg = self.chat.call_args_list[0].kwargs["json"]["messages"][1]["content"]
        self.assertIn("Check FAILED", first_user_msg)
        self.write.assert_not_called()
        existing.refresh_from_db()
        self.assertEqual(existing.current_text, "Launch day")

    def test_tweak_without_draft_is_rejected_and_loop_continues(self):
        self.chat.side_effect = [chat("tweak_post", instruction="x"), chat("write_post")]
        self.write.return_value = SHORT

        reply, steps, post, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "passed")
        self.assertEqual(steps[0]["tool"], "tweak_post")
        self.assertIn("no draft yet", steps[0]["result"])
        self.tweak.assert_not_called()
        # The messages list is shared across calls, so look for the tool reply in it.
        messages = self.chat.call_args_list[1].kwargs["json"]["messages"]
        tool_msgs = [m for m in messages if m["role"] == "tool"]
        self.assertIn("no draft yet", tool_msgs[0]["content"])

    def test_failed_rule_fixes_are_appended_to_instruction(self):
        self.chat.side_effect = [chat("write_post"), chat("tweak_post", instruction="Tighten it.")]
        self.write.return_value = LONG + " #launch"
        self.tweak.return_value = SHORT

        run_goal(None, "under 20 words, no hashtags", {"max_words": 20, "no_hashtags": True})

        text, instruction = self.tweak.call_args.args
        self.assertEqual(text, LONG + " #launch")
        self.assertTrue(instruction.startswith("Tighten it. "))
        self.assertIn("Shorten the post to about 17 words (it is 31 now).", instruction)
        self.assertIn("Remove all hashtags.", instruction)

    def test_only_first_tool_call_per_turn_runs(self):
        res = chat("write_post")
        res.json.return_value["message"]["tool_calls"].append(
            {"function": {"name": "tweak_post", "arguments": {"instruction": "x"}}}
        )
        self.chat.side_effect = [res]
        self.write.return_value = SHORT

        _, steps, _, outcome = run_goal(None, "under 20 words", {"max_words": 20})

        self.assertEqual(outcome, "passed")
        self.assertEqual(self.tools(steps), ["write_post", "check_post"])
        self.tweak.assert_not_called()

    def test_write_post_step_ignores_invented_args(self):
        self.chat.side_effect = [chat("write_post", post_content="something else")]
        self.write.return_value = SHORT
        goal = "Announce my tool. Under 20 words."

        _, steps, _, outcome = run_goal(None, goal, parse_constraints(goal))

        self.assertEqual(outcome, "passed")
        self.write.assert_called_once_with(goal)
        self.assertEqual(steps[0]["tool"], "write_post")
        self.assertEqual(steps[0]["args"], {})

    def test_refused_write_post_step_ignores_invented_args(self):
        existing = Post.objects.create(original_text=SHORT)
        self.chat.side_effect = [chat("write_post", post_content="something else"), chat()]

        _, steps, _, outcome = run_goal(existing, "Something upbeat.", {})

        self.assertEqual(outcome, "model_stopped")
        self.write.assert_not_called()
        self.assertEqual(steps[0]["tool"], "write_post")
        self.assertIn("Refused", steps[0]["result"])
        self.assertEqual(steps[0]["args"], {})

    def test_tools_offered_cannot_publish(self):
        names = {t["function"]["name"] for t in goal_module.TOOLS}
        self.assertEqual(names, {"write_post", "tweak_post"})


class GoalEndpointTests(GoalTestBase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()

    def test_conflicting_limits_400(self):
        res = self.client.post(
            "/api/posts/goal/", {"goal": "at least 30 words, under 20 words"}, format="json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("minimum length", res.json()["error"])
        self.chat.assert_not_called()

    def test_unknown_post_id_404(self):
        res = self.client.post(
            "/api/posts/goal/", {"goal": "under 20 words", "post_id": 99999}, format="json"
        )
        self.assertEqual(res.status_code, 404)
        self.chat.assert_not_called()

    def test_success_returns_full_payload(self):
        self.chat.side_effect = [chat("write_post")]
        self.write.return_value = SHORT

        res = self.client.post(
            "/api/posts/goal/",
            {"goal": "Announce my tool. Under 20 words, no hashtags."},
            format="json",
        )

        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(set(body), {"reply", "outcome", "constraints", "steps", "post"})
        self.assertEqual(body["outcome"], "passed")
        self.assertEqual(body["constraints"], {"max_words": 19, "no_hashtags": True})
        self.assertEqual([s["tool"] for s in body["steps"]], ["write_post", "check_post"])
        self.assertEqual(body["post"]["current_text"], SHORT)
        self.assertEqual(body["post"]["status"], "draft")

    def test_draft_is_used_as_starting_post(self):
        self.chat.side_effect = [chat()]
        res = self.client.post(
            "/api/posts/goal/", {"goal": "under 20 words", "draft": SHORT}, format="json"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["outcome"], "model_stopped")
        self.assertEqual(res.json()["post"]["current_text"], SHORT)

    def test_model_unreachable_502(self):
        self.chat.side_effect = requests.ConnectionError("down")
        res = self.client.post("/api/posts/goal/", {"goal": "under 20 words"}, format="json")
        self.assertEqual(res.status_code, 502)
        self.assertIn("Could not reach the model", res.json()["error"])
