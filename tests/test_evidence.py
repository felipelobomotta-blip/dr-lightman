"""Regression and leakage checks for the local record matcher."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
from lightman.evidence import verify, parse, index_sources  # noqa: E402
from lightman.interview_context import text_report  # noqa: E402
from validation.score_shuttle import evaluate, paired  # noqa: E402


def record(statement="Trip 7 arrived at 13:00.", **extra):
    return {
        "source": "https://example.org/log",
        "as_of": "2026-12-20",
        "statement": statement,
        **extra,
    }


def check(*lines, refs=None):
    return verify(
        text_report("\n".join(lines))["transcripts"],
        [record()] if refs is None else refs,
    )


class Evidence(unittest.TestCase):
    def test_changed_and_supported_are_distinct(self):
        a, b, c = check(
            "0|1|R:A|Trip 7 arrived at 12:00.",
            "2|3|R:A|It arrived at 13:00.",
            "5|6|R:A|Trip 7 arrived at 13:00.",
        )
        self.assertEqual([a["status"], b["status"]], ["conflict", "supported"])
        self.assertTrue(b["inherited"])
        self.assertEqual(b["changed_from"]["value"], "12:00")
        self.assertIsNone(c["changed_from"])
        self.assertEqual(b["sources"], [record()])

    def test_resets_and_ambiguous_context(self):
        for mid in [
            "2|3|P|When?",
            "2|3|?|Another trip",
            "2|3|R:B|Trip 7 had 3 people.",
            "2|3|R:A|New subject.",
        ]:
            facts = check(
                "0|1|R:A|Trip 7 had 4 people.", mid, "4|5|R:A|It arrived at 13:00."
            )
            self.assertTrue(all(x["start_ms"] < 4000 for x in facts))
        self.assertEqual(
            len(
                check("0|1|R:A|Trip 7 had 4 people.", "32|35|R:A|It arrived at 13:00.")
            ),
            1,
        )
        self.assertFalse(check("0|1|R:A|It arrived at 13:00."))

    def test_speakers_and_event_keys(self):
        for line in [
            "2|3|R:B|Trip 7 arrived at 14:00.",
            "2|3|R:A|Trip 8 arrived at 14:00.",
            "2|3|R:A|Trip 7 departed at 14:00.",
        ]:
            self.assertIsNone(
                check("0|1|R:A|Trip 7 arrived at 13:00.", line)[-1]["changed_from"]
            )
        self.assertFalse(
            check(
                "0|2|R:A|Trip 7 arrived at 13:00.", "1|4|R:A|Trip 7 arrived at 13:10."
            )
        )
        for role in ["R", "P", "?"]:
            self.assertFalse(check("0|2|" + role + "|Trip 7 arrived at 13:00."))

    def test_disputed_and_missing(self):
        turn = "0|2|R:A|Trip 7 arrived at 13:00."
        self.assertEqual(check(turn, refs=[])[0]["status"], "unknown")
        self.assertEqual(
            check(turn, refs=[record(), record()])[0]["status"], "supported"
        )
        self.assertEqual(
            check(turn, refs=[record(), record("Trip 7 arrived at 15:00.")])[0][
                "status"
            ],
            "disputed",
        )

    def test_units_and_languages(self):
        self.assertEqual(
            parse("Voo 2 durou 2 horas."), parse("Voo 2 took 120 minutes.")
        )
        self.assertEqual(
            parse("Voo 2 saiu às 01:30."), parse("Voo 2 departed at 01:30.")
        )
        self.assertEqual(
            parse("Pedido 1 custou 2 reais."), parse("Pedido 1 cost 2 BRL.")
        )
        for other in ["2 USD", "2 reais"]:
            self.assertNotEqual(
                parse("Box 1 had 2 items."), parse("Box 1 cost " + other)
            )
        self.assertNotEqual(
            parse("Bus 1 had 2 people"), parse("Bus 1 had 2 passengers")
        )

    def test_conservative_grammar(self):
        for x in [
            "Trip 7 arrived at 29:90.",
            "Trip 7 arrived at 09:10?",
            "Talvez voo 1 saiu às 08:30.",
            "If Trip 7 arrived at 12:00.",
            "Trip 7 actually arrived at 13:00.",
            "Trip 7 never arrived at 14:00.",
            'She said "Trip 7 arrived at 13:00."',
            "Trip 7 cost 4 hours.",
            "Trip 7 had 12:00.",
            "A cost 10 or 20 reais.",
            "Order 8 cost 1,200 USD.",
        ]:
            self.assertIsNone(parse(x), x)

    def test_reference_validation(self):
        for r in [
            None,
            {},
            [{}],
            [record()] * 251,
            [record("It cost 2 USD.")],
            [record(as_of="2026-02-30")],
            [record("unstructured")],
            [record(source=1)],
            [record(source="https://evil@safe.io")],
            [record(source="file:///private")],
            [record(source="javascript:alert(1)")],
        ]:
            with self.assertRaises(ValueError):
                index_sources(r)

    def test_replay_frozen_panel(self):
        rows = json.loads((ROOT / "validation/launch-readings.json").read_bytes())
        key = [
            {
                k: r[k]
                for k in (
                    "id",
                    "mission",
                    "altered",
                    "pronoun",
                    "video",
                    "page",
                    "packet",
                )
            }
            for r in rows
        ]
        frozen = (ROOT / "docs/shuttle-protocol.md").read_text(encoding="utf-8")

        def freeze(x):
            return hashlib.sha256(
                json.dumps(x, indent=2).replace("\n", "\r\n").encode()
            ).hexdigest()

        self.assertIn(freeze(key), frozen)
        self.assertIn(
            freeze([r["record"] for r in sorted(rows, key=lambda x: x["mission"])]),
            frozen,
        )
        for r in rows:
            text = r["context"] + "\r\n" + r["target"]
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), r["packet"][0])
            self.assertEqual(
                not r["target"].endswith(r["nasa_time"] + "."), r["altered"]
            )
        report = evaluate(rows)
        self.assertEqual(
            report, json.loads((ROOT / "reports/shuttle-v21.json").read_bytes())
        )
        self.assertEqual(
            report["diagnostics"], dict(changed=19, repeat=19, other_speaker=19)
        )
        self.assertEqual(report["local"]["table_only"]["resolved"], 9)
        with self.assertRaises(ValueError):
            evaluate(rows[:-1])
        with self.assertRaises(ValueError):
            evaluate([{**rows[0], "astra": 101}] + rows[1:])

    def test_exact_discordances(self):
        self.assertAlmostEqual(paired([1] * 6, [1] * 6, [0] * 6)["p"], 0.03125)


class NaturalPassages(unittest.TestCase):
    def results(self, lines, refs=()):
        transcript = "\n".join(
            f"{2*i}|{2*i+1}|R:{who}|{line}" for i, (who, line) in enumerate(lines)
        )
        return verify(text_report(transcript)["transcripts"], list(refs), passages=True)

    def test_scoped_numeric_changes(self):
        one = "The city council approved 400 new homes."
        two = "The city council approved 450 new homes."
        three = "The city council rejected 450 new homes."
        a, b, c, d = self.results(
            [(1, one), (1, two), (1, three), (2, one)], [record(two)]
        )
        self.assertEqual(
            [x["status"] for x in [a, b, c, d]],
            ["conflict", "supported", "unknown", "conflict"],
        )
        self.assertEqual(b["changed_from"]["text"], one)
        self.assertIsNone(c["changed_from"])
        self.assertIsNone(d["changed_from"])
        self.assertEqual(a["relation"], "wording")

    def test_no_verdict_without_evidence(self):
        phrase = "A cidade recebeu 3,5 milhões de reais."
        result = self.results([(1, "Encerramos. " + phrase)])
        self.assertEqual(result[0]["status"], "unknown")
        self.assertEqual(result[0]["text"], phrase)
        self.assertEqual(result[0]["value"], "3,5")

    def test_keep_uncertainty_and_qualifiers_out(self):
        for phrase in [
            "The city will probably build 90 homes.",
            "They built 3 or 4 homes.",
            "The city built about 20 homes.",
            "Did the city build 90 homes?",
            "She said “The city built 90 homes.”",
            "A cidade não recebeu 90 casas.",
            "The city built more than 90 homes.",
        ]:
            self.assertFalse(self.results([(1, phrase)]), phrase)
