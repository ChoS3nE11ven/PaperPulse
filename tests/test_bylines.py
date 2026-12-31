"""Offline byline, privacy and rendering checks with fictional data."""
from datetime import date
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paperpulse import arxiv, bylines, cli, daily, reviewer
from paperpulse.support import read


class BylineTests(unittest.TestCase):
    def test_atom(self):
        xml = """<feed xmlns="http://www.w3.org/2005/Atom" xmlns:a="http://arxiv.org/schemas/atom">
        <entry><title>Test</title><id>https://arxiv.org/abs/9901.00001v2</id>
        <published>2099-01-15T00:00:00Z</published><summary>Example</summary>
        <author><name>Anne</name><a:affiliation>First Lab</a:affiliation></author>
        <author><name>Bo</name><a:affiliation>First Lab</a:affiliation>
        <a:affiliation>Next Lab</a:affiliation></author></entry></feed>"""
        day = date(2099, 1, 15)
        feed, _, _ = arxiv.parse(xml, day, day)
        info = feed["9901.00001"]["byline"]
        self.assertEqual(info["refs"], [[1], [1, 2]])
        self.assertEqual(bylines.lines(info, True)[0], ("作者", "Anne¹ · Bo¹˒²"))

    def test_threshold_and_middle_roles(self):
        names = [f"Person{i}" for i in range(1, 9)]
        self.assertNotIn("…", bylines.lines(dict(authors=names[:7]), True)[0][1])
        info = dict(authors=names, equal=[1, 2, 4], corresponding=[6, 8])
        self.assertEqual(
            bylines.lines(info, False)[0][1],
            "Person1* · Person2* · Person3 · Person4* · … · Person6✉ · Person7 · Person8✉",
        )

    def test_numbered_roles(self):
        info = dict(authors=["Jane Doe", "Bo Lee", "C Lin"])
        page = (
            "A Test\nJane Doe¹,∗ Bo Lee²,* C Lin¹,†\n1Example University 2Institute of Fiction"
            "\nAbstract\nA sample.\n∗Equal contribution †Corresponding author"
        )
        found = bylines.from_page(info, page, "A Test")
        self.assertEqual(found["institutions"], ["Example University", "Institute of Fiction"])
        self.assertEqual(bylines.lines(found, True)[0][1], "Jane Doe¹* · Bo Lee²* · C Lin¹✉")
        no_notes = bylines.from_page(info, page.split("Abstract")[0], "A Test")
        self.assertNotIn("corresponding", no_notes)
        self.assertNotIn("equal", no_notes)

    def test_column_order_and_privacy(self):
        info = dict(authors=["Jane Doe", "Bo Lee"])
        page = (
            "Title\nBo Lee\nWest University\nJane Doé\nEast College\n"
            "contact" + chr(64) + "mail.invalid\nAbstract"
        )
        out = bylines.from_page(info, page, "Title")
        self.assertEqual(out["institutions"], ["East College", "West University"])
        self.assertEqual(out["refs"], [[1], [2]])
        self.assertNotIn("contact", str(out))

    def test_team_and_uncertain_match(self):
        info = dict(authors=["Sample Author"])
        team = bylines.from_page(info, "A Test\nExample AI Lab\nAbstract", "A Test")
        self.assertEqual(bylines.lines(team, False), [("Team", "Example AI Lab")])
        self.assertEqual(bylines.from_page(info, "Unknown\nExample AI Lab", "A Test"), info)
        self.assertEqual(bylines.lines(info, True)[1][1], "暂未核实")
        self.assertEqual(bylines.lines({}, False), [])
        self.assertEqual(bylines.lines(dict(authors=["<img>"]), False), [])

    def test_only_selected_and_failure_fallback(self):
        aid = "9901.00001"
        choice = {"papers": [{"id": aid}]}
        info = {"authors": ["Sample Author"]}
        batch = dict(hits=choice["papers"] + [{"id": "9901.00002"}], bylines={aid: info})
        for h in batch["hits"]:
            h["title"] = "Test"
        with patch.object(sys, "platform", "darwin"), patch("time.sleep"), patch.object(
            bylines, "first_page", side_effect=subprocess.TimeoutExpired("test", 1)
        ) as get:
            bylines.enrich(dict(batch, synthetic=True), choice)
            bylines.enrich(batch, {"papers": []})
            get.assert_not_called()
            bylines.enrich(batch, choice)
            get.assert_called_once_with(aid)
            self.assertEqual(batch["bylines"][aid], info)
        with self.assertRaises(ValueError):
            bylines.first_page("../invalid")

    def test_both_languages_all_formats_no_model_leak(self):
        with tempfile.TemporaryDirectory() as base, patch.object(
            bylines, "first_page", side_effect=AssertionError("Offline demo")
        ):
            for lang in ("zh", "en"):
                path = Path(base) / lang
                cli.demo(path, language=lang)
                batch = read(path / "batch.json")
                prompt = reviewer.packet(batch, lang)
                self.assertEqual(prompt, reviewer.packet(dict(batch, bylines={}), lang))
                self.assertNotIn("Mira Lin", prompt)
                msg = BytesParser(policy=default).parsebytes((path / "digest.eml").read_bytes())
                for body in [
                    (path / "digest.html").read_text(),
                    (path / "digest.txt").read_text(),
                    msg.get_body(("html",)).get_content(),
                    msg.get_body(("plain",)).get_content(),
                ]:
                    for value in (
                        "Mira Lin¹*",
                        "Noa Chen¹✉",
                        "Wayfern Navigation Team",
                        "Northmere University",
                        "作者" if lang == "zh" else "Authors",
                    ):
                        self.assertIn(value, body)
                    self.assertNotIn("共同一作", body)
                    self.assertNotIn("corresponding author", body.lower())

    def test_live_build_enriches_only_after_review(self):
        settings = dict(
            research=read(cli.SAMPLE / "config.json"),
            zotero=None,
            semantic=None,
            reviewer="rules",
            limit=1,
            language="en",
        )
        docs = read(cli.SAMPLE / "papers.json")
        aid = "9901.00001"
        docs[aid]["byline"] = {"authors": ["Jane Doe", "Bo Lee"]}
        page = "Title\nJane Doe* Bo Lee\nExample University\nAbstract\n* Corresponding author"
        with tempfile.TemporaryDirectory() as base, patch.object(
            sys, "platform", "darwin"
        ), patch.object(arxiv, "recent", return_value=({aid: docs[aid]}, False)), patch(
            "time.sleep"
        ), patch.object(
            bylines, "first_page", return_value=page
        ) as get:
            path, batch, choice = daily.build(Path(base), settings, {}, date(2099, 1, 15))
            get.assert_called_once_with(aid)
            self.assertEqual(choice["papers"][0]["id"], aid)
            self.assertNotIn("Example University", reviewer.packet(batch, "en"))
            body = (path / "preview/digest.html").read_text()
            self.assertIn("Jane Doe✉", body)
            self.assertIn("Example University", body)
