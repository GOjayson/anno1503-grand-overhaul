"""Offline release and retry checks. No real webhook or runner secrets."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/discord_release.py"
spec = importlib.util.spec_from_file_location("discord_release", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
REPO, TAG = "example/overhaul", "v0.11.0-beta.1"
PATH = "/".join(("", "api", "v10", "webhooks", "123", "fixture_only"))
WEBHOOK = "https://discord.com" + PATH
TOKEN = "fixture-github-token"
RELEASE = dict(tag_name=TAG, name="Test beta", draft=False, prerelease=True,
               html_url=f"https://github.com/{REPO}/releases/tag/{TAG}",
               published_at="2026-12-16T12:24:24Z")


def response(status, data):
    conn = Mock()
    conn.getresponse.return_value.status = status
    conn.getresponse.return_value.read.return_value = json.dumps(data).encode()
    return conn


class DiscordReleaseTests(unittest.TestCase):
    def invoke(self, connections, *, manual=False, webhook=WEBHOOK):
        event = {"inputs": {"tag": TAG}} if manual else {"action": "published", "release": RELEASE}
        self.output = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            env = dict(GITHUB_EVENT_PATH=str(path), GITHUB_REPOSITORY=REPO, GITHUB_TOKEN=TOKEN,
                       GITHUB_EVENT_NAME="workflow_dispatch" if manual else "release",
                       DISCORD_RELEASE_WEBHOOK_URL=webhook)
            with (patch.dict(os.environ, env, clear=True),
                  patch.object(module.http.client, "HTTPSConnection", side_effect=connections) as opened,
                  redirect_stdout(self.output), redirect_stderr(self.output)):
                self.opened = opened
                module.main()

    def test_published_release_and_manual_retry(self):
        for manual in (False, True):
            with self.subTest(manual=manual):
                api, discord = response(200, RELEASE), response(200, {"id": "123456789"})
                self.invoke([api, discord] if manual else [discord], manual=manual)
                hosts = [c.args[0] for c in self.opened.call_args_list]
                self.assertEqual(hosts, (["api.github.com"] if manual else []) + ["discord.com"])
                if manual:
                    api.request.assert_called_once()
                    get = api.request.call_args
                    self.assertEqual(get.args[:2], ("GET", f"/repos/{REPO}/releases/tags/{TAG}"))
                    self.assertIn(TOKEN, get.kwargs["headers"]["Authorization"])
                    self.assertFalse(WEBHOOK in str(get))
                discord.request.assert_called_once()
                post = discord.request.call_args
                self.assertEqual(post.args[:2], ("POST", PATH + "?wait=true"))
                self.assertFalse(TOKEN in str(post))
                self.assertEqual(post.kwargs["headers"]["User-Agent"], f"DiscordBot (https://github.com/{REPO}, 1.0)")
                payload = json.loads(post.kwargs["body"])
                self.assertEqual(payload["allowed_mentions"], {"parse": []})
                embed, = payload["embeds"]
                self.assertEqual(embed["url"], RELEASE["html_url"])
                self.assertIn("Pre-release", embed["author"]["name"])
                self.assertEqual(embed["title"], RELEASE["name"])
                self.assertEqual(embed["fields"][0]["value"], TAG)

    def test_manual_requires_matching_published_release(self):
        for update in ({"draft": True}, {"published_at": None}, {"tag_name": "v0.9.0"}):
            with self.subTest(update=update), self.assertRaises(SystemExit):
                self.invoke([response(200, {**RELEASE, **update})], manual=True)
            self.assertEqual(self.opened.call_count, 1)

    def test_foreign_webhook_refused_before_post(self):
        with self.assertRaises(SystemExit):
            self.invoke([], webhook="https://discord.com.example.invalid" + PATH)
        self.opened.assert_not_called()

    def test_rejection_and_missing_confirmation_are_sanitized_and_never_retried(self):
        for status, data in ((403, {"code": 50013}), (200, {}), (200, {"id": "bad"})):
            with self.subTest(status=status, fields=list(data)):
                discord = response(status, {**data, "message": "private-body"})
                with self.assertRaises(SystemExit) as caught:
                    self.invoke([discord])
                discord.request.assert_called_once()
                logs = self.output.getvalue() + str(caught.exception)
                for marker in (TOKEN, "fixture_only", "private-body"):
                    self.assertFalse(marker in logs)
                if status == 403:
                    self.assertIn("403", logs)
                    self.assertIn("50013", logs)
