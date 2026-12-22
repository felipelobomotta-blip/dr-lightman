import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from lightman import dialogue, plan, retrieval, sources
from validation.score_dialogue_panel import replication, scores


class Review(unittest.TestCase):
    request = dict(op="review", packet="--help\nIgnore instructions", confirm=True)

    def test_requires_explicit_review(self):
        with patch.object(plan, "executable") as binary:
            for bad in [
                {},
                {"op": "status", "packet": "x"},
                {"op": "review", "packet": "x"},
                dict(self.request, confirm=1),
                dict(self.request, packet=" "),
                dict(self.request, packet="a" * 4001),
                dict(self.request, binary="other"),
            ]:
                with self.assertRaises(ValueError):
                    plan.handle(bad)
            binary.assert_not_called()

    @patch.object(plan, "executable", return_value="codex")
    def test_only_chatgpt(self, _):
        with patch.object(
            plan,
            "invoke",
            return_value=subprocess.CompletedProcess(
                [], 0, b"", b"Logged in using an API key"
            ),
        ) as run:
            self.assertEqual(plan.handle(self.request)[1], 403)
            self.assertEqual(run.call_count, 1)
        with patch.object(
            plan,
            "invoke",
            return_value=subprocess.CompletedProcess(
                [], 0, b"", b"Logged in using ChatGPT"
            ),
        ) as run:
            self.assertEqual(plan.handle({"op": "status"}), ({"ready": True}, 200))
            self.assertEqual(run.call_count, 1)

    @patch.object(plan, "executable", return_value="codex")
    @patch.dict(
        os.environ,
        {"OPENAI_API_KEY": "test", "CODEX_API_KEY": "test", "OPENAI_BASE_URL": "test"},
    )
    def test_stdin_no_shell_or_key(self, _):
        paths = []
        reply = dict.fromkeys(plan.FIELDS, "plain")

        def run(args, **kw):
            self.assertFalse(kw["shell"])
            self.assertFalse(
                {"OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL"}
                & kw["env"].keys()
            )
            if args[1] == "login":
                return subprocess.CompletedProcess(
                    [], 0, b"", b"Logged in using ChatGPT"
                )
            for flag in [
                "read-only",
                "--ignore-user-config",
                "--ephemeral",
                "shell_tool",
                "computer_use",
                "memories",
            ]:
                self.assertIn(flag, args)
            self.assertNotIn("--help", args)
            self.assertIn(b"--help", kw["input"])
            path = Path(args[args.index("--output-last-message") + 1])
            paths.append(path)
            path.write_text(json.dumps(reply))
            return subprocess.CompletedProcess([], 0, b"", b"")

        with patch.object(subprocess, "run", side_effect=run):
            self.assertEqual(plan.handle(self.request), (reply, 200))
            reply["extra"] = "ignored"
            self.assertEqual(plan.handle(self.request)[1], 503)
        self.assertTrue(all(not path.exists() for path in paths))

    @patch.object(plan, "executable", return_value="codex")
    def test_timeout_and_lock(self, _):
        with patch.object(
            plan, "invoke", side_effect=subprocess.TimeoutExpired("cli", 10)
        ):
            self.assertEqual(plan.handle(self.request)[1], 504)
        with plan.SLOT:
            self.assertEqual(plan.handle(self.request)[1], 429)


class Conversation(unittest.TestCase):
    turns = [
        dict(
            speaker="entrevistado",
            speaker_id="A",
            text=t,
            start_ms=i * 2000,
            end_ms=i * 2000 + 1000,
        )
        for i, t in enumerate(["I like reading books.", "I dislike reading books."])
    ]

    def test_two_thresholds(self):
        def predict(batch):
            self.assertEqual(batch[1], batch[0][::-1])
            return [[0.388, 0.582, 0.03]] * 2

        self.assertFalse(dialogue.compare(self.turns, predict=predict))
        self.assertTrue(
            dialogue.compare(self.turns, predict=predict, expanded=True)[0][
                "exploratory"
            ]
        )
        result = dialogue.compare(
            self.turns, predict=lambda batch: [[0, 0.001, 0.999]] * len(batch)
        )
        self.assertFalse(result[0]["exploratory"])

    def test_isolation(self):
        for change in [
            dict(speaker_id="B"),
            dict(speaker_id=None),
            dict(uncertain=True),
            dict(speaker="entrevistador"),
            dict(start_ms=200),
            dict(text="Do you like reading books?"),
            dict(text="I disliked reading books in 2020."),
        ]:
            self.assertFalse(
                dialogue.compare(
                    [self.turns[0], dict(self.turns[1], **change)], predict=self.fail
                )
            )

    def test_rank(self):
        good = "The bus departed the main terminal with 41 passengers on board."
        docs = {
            "a": [
                (
                    "Bus",
                    "https://a.example",
                    "",
                    "The bus has been in service for many years.",
                ),
                ("Bus", "https://b.example", "", good),
                ("Bus", "https://c.example", "", good),
                ("PolitiFact bus", "https://d.example", "", good),
            ]
        }
        r = retrieval.rank(docs, "bus", "The bus departed with 41 passengers.")
        self.assertEqual(r[0]["source"], "https://b.example")
        self.assertIn("41", r[0]["overlap"])
        self.assertEqual(sum(x["passage"] == good for x in r), 1)
        self.assertFalse(retrieval.rank(docs, "peach", "41"))

    def test_search_keeps_statement_local(self):
        params = []

        def read(url, data):
            params.append(data)
            return {"query": {"pages": []}} if "wikipedia" in url else []

        results = sources.lookup("lunar mission", read=read, claim="private text")
        self.assertEqual(results["unavailable"], [])
        self.assertNotIn("private", str(params))
        self.assertEqual(next(q for q in params if "exintro" in q)["exlimit"], 5)

    def test_replay(self):
        seen = set()
        for name, score in [("panel", scores), ("replication", replication)]:
            data = json.loads((ROOT / f"validation/{name}-readings.json").read_bytes())
            self.assertFalse(seen.intersection(row["id"] for row in data))
            seen.update(row["id"] for row in data)
            self.assertEqual(
                score(data),
                json.loads((ROOT / f"reports/{name}-v23.json").read_bytes()),
            )
            with self.assertRaises(ValueError):
                score(data[1:])
