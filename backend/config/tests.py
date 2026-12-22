"""Settings read from the environment, including what happens at start-up."""
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from config.env import SECRET_KEY_PLACEHOLDER, env_bool, env_list, secret_key

ROOT = Path(__file__).resolve().parent.parent


def environ(**values):
    """os.environ with exactly these values set (None removes a name)."""
    patched = {k: v for k, v in os.environ.items() if k not in values}
    patched.update({k: v for k, v in values.items() if v is not None})
    return mock.patch.dict(os.environ, patched, clear=True)


class EnvHelperTests(SimpleTestCase):
    def test_bool_accepts_only_true_and_false(self):
        for value, expected in (("true", True), ("false", False), (None, True)):
            with self.subTest(value=value), environ(FLAG=value):
                self.assertIs(env_bool("FLAG", default=True), expected)
        for value in ("", "1", "0", "yes", "no", "True", "FALSE", " true", "ture"):
            with self.subTest(value=value), environ(FLAG=value), \
                    self.assertRaisesRegex(ImproperlyConfigured, "FLAG must be exactly"):
                env_bool("FLAG", default=True)

    def test_list(self):
        for value, expected in ((None, ["d"]), ("", ["d"]), ("a, b,", ["a", "b"])):
            with self.subTest(value=value), environ(HOSTS=value):
                self.assertEqual(env_list("HOSTS", ["d"]), expected)

    def test_secret_key_is_required(self):
        for value in (None, "", "  ", SECRET_KEY_PLACEHOLDER):
            with self.subTest(value=value), environ(SECRET_KEY=value), \
                    self.assertRaisesRegex(ImproperlyConfigured, "SECRET_KEY is not set"):
                secret_key()
        with environ(SECRET_KEY="test-only"):
            self.assertEqual(secret_key(), "test-only")

    def test_placeholder_matches_env_example(self):
        self.assertIn(f"SECRET_KEY={SECRET_KEY_PLACEHOLDER}\n", (ROOT / ".env.example").read_text())


class StartUpTests(SimpleTestCase):
    """Loads the real settings in a new process, as runserver does."""

    def load(self, **values):
        # Set values win over .env, so this doesn't depend on the local file.
        env = {**os.environ, "SECRET_KEY": "test-only", "AGENT_DRY_RUN": "true",
               "ALLOWED_HOSTS": "", "CORS_ALLOWED_ORIGINS": "", **values}
        code = ("from config import settings as s;"
                "print(s.AGENT_DRY_RUN, s.ALLOWED_HOSTS, s.CORS_ALLOWED_ORIGINS)")
        return subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                              capture_output=True, text=True)

    def test_defaults_are_localhost_only(self):
        self.assertEqual(
            self.load().stdout.strip(),
            "True ['localhost', '127.0.0.1'] ['http://localhost:3000']",
        )

    def test_bad_values_stop_start_up(self):
        for values, message in (({"SECRET_KEY": ""}, "SECRET_KEY is not set"),
                                ({"AGENT_DRY_RUN": "yes"}, "AGENT_DRY_RUN must be exactly")):
            with self.subTest(values=values):
                result = self.load(**values)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
