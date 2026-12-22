import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from lightman import semantic, sources  # noqa: E402
from lightman.interview_context import text_report  # noqa: E402
from validation.score_interviews import decision, evaluate  # noqa: E402


class PublicSearch(unittest.TestCase):
    def test_providers_public_query_only(self):
        requests = []

        def read(url, params):
            requests.append((url, params))
            if "wikipedia" in url:
                return {
                    "query": {
                        "pages": [
                            dict(
                                title="Test",
                                lastrevid=72,
                                extract="Public companies include the following examples.",
                            )
                        ]
                    }
                }
            good = dict(
                link="https://www.factcheck.org/test",
                date="2026-12-22",
                title=dict(rendered="Public"),
                content=dict(
                    rendered="<p>Public records provide information for this example.</p>"
                ),
            )
            return [good, dict(good, link="https://example.org/other")]

        result = sources.lookup("Public", "pt", read=read)
        self.assertEqual(len(requests), 2)
        self.assertEqual(len(result["results"]), 2)
        self.assertTrue(
            any(
                a["source"] == "https://pt.wikipedia.org/w/index.php?oldid=72"
                for a in result["results"]
            )
        )
        self.assertFalse(any("<p>" in r["passage"] for r in result["results"]))
        self.assertTrue(
            all(
                "claim" not in params and "text" not in params for _, params in requests
            )
        )

    def test_offline(self):
        def offline(*args):
            raise OSError()

        data = sources.lookup("public", "en", read=offline)
        self.assertEqual(len(data["unavailable"]), 2)
        self.assertFalse(data["results"])

    def test_no_redirects_or_custom_destinations(self):
        self.assertIsNone(sources.NoRedirect().redirect_request(None))
        for q in [
            "https://bad.org",
            "a",
            " ",
            None,
            {},
            "1" * 50,
            "words " * 17,
            "a\nb",
            "user@example.org",
        ]:
            with self.assertRaises(ValueError):
                sources.keywords(q)
        with self.assertRaises(ValueError):
            sources.lookup("public", "evil.example")

    def test_signals_need_shared_terms(self):
        rows = [
            dict(passage="The company lost money in April."),
            dict(passage="A completely different passage."),
        ]
        result = semantic.annotate(
            rows,
            "The company made money in April.",
            lambda pairs: [(0.01, 0.03, 0.96)] * 2,
        )
        self.assertEqual([x["signal"] for x in result], ["possible conflict", "review"])


class Meaning(unittest.TestCase):
    def compare(self, a, b, second="R:A", start=3, predict=None):
        turns = text_report(f"0|2|R:A|{a}\n{start}|5|{second}|{b}")["transcripts"]
        return semantic.compare_meaning(
            turns, predict or (lambda pairs: [(0.01, 0.03, 0.96)] * len(pairs))
        )

    def test_contradiction_guard(self):
        a = "I paid the entire bill before leaving."
        b = "I left without paying the bill."
        self.assertEqual(self.compare(a, b)[0]["earlier"], a)
        for role in ["?", "R", "P", "R:B"]:
            self.assertFalse(self.compare(a, b, role))
        self.assertFalse(self.compare(a, b, start=1))
        self.assertFalse(self.compare(a, b.replace(".", "?")))
        self.assertFalse(self.compare(a, "Maybe " + b))
        self.assertFalse(
            self.compare(
                a, b, predict=lambda pairs: [(0.99, 0.01, 0), (0.01, 0.01, 0.98)]
            )
        )
        self.assertFalse(
            self.compare(
                "I went to school on Monday.", "I never went to school on Tuesday."
            )
        )
        self.assertFalse(
            self.compare(
                "I visited Berlin last month.", "I never visited London last month."
            )
        )
        self.assertFalse(
            self.compare("I opened the store at noon.", "I closed the store at noon.")
        )

    def test_local_files_only_when_present(self):
        if not all((semantic.MODEL / Path(p).name).is_file() for p in semantic.FILES):
            self.skipTest("Optional model missing")
        for a, b in [
            (
                "I paid the entire bill before leaving.",
                "I left without paying the bill.",
            ),
            ("Eu paguei a conta antes de sair.", "Eu saí sem pagar a conta."),
        ]:
            self.assertTrue(self.compare(a, b, predict=semantic.infer))

    def test_consensus(self):
        support = dict(url="a", signal="possible support")
        conflict = dict(url="b", signal="possible conflict")
        self.assertIsNone(decision([support, support]))
        self.assertIsNone(decision([support, dict(support, url="c"), conflict]))
        self.assertIs(decision([conflict, dict(conflict, url="c")]), True)

    def test_panel_replay(self):
        panel = (
            (ROOT / "validation/interview-panel.json")
            .read_bytes()
            .replace(b"\r\n", b"\n")
        )
        self.assertIn(
            hashlib.sha256(panel).hexdigest(),
            (ROOT / "docs/interview-protocol.md").read_text(encoding="utf8"),
        )
        rows = json.loads((ROOT / "validation/interview-readings.json").read_bytes())
        self.assertEqual(
            evaluate(rows),
            json.loads((ROOT / "reports/interviews-v22.json").read_bytes()),
        )
        with self.assertRaises(ValueError):
            evaluate(rows[:-1])
        with self.assertRaises(ValueError):
            evaluate([dict(rows[0], astra=-1)] + rows[1:])

    def test_broader_review_is_optional(self):
        turns = text_report(
            "0|1|R:1|I bought a blue car.\n3|4|R:1|I bought a red car."
        )["transcripts"]

        def predict(pairs):
            return [(0.12, 0.25, 0.63)] * len(pairs)

        self.assertFalse(semantic.compare_meaning(turns, predict))
        self.assertTrue(
            semantic.compare_meaning(turns, predict, expanded=True)[0]["exploratory"]
        )
        report = json.loads((ROOT / "reports/decode-review-v22.json").read_bytes())
        self.assertEqual(report["choice"], semantic.REVIEW_THRESHOLD)
        self.assertLessEqual(report["dev"][str(report["choice"])]["fpr"], 0.05)
        for split, count in [("test", 4216), ("human-bot", 764)]:
            for mode in ["strict", "expanded"]:
                self.assertEqual(
                    sum(report[split][mode][k] for k in ["tp", "fp", "tn", "fn"]), count
                )
