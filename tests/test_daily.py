"""Only synthetic inputs, isolated profiles and fake transports."""
import json, os, sys, plistlib, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, date, timezone, timedelta
from email.parser import BytesParser

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paperpulse import cli, setup, reviewer, review, daily, schedule, delivery, arxiv
from paperpulse.support import read, save

NOW = datetime(2099, 1, 15, 15, tzinfo=timezone.utc)
ADDR = "synthetic" + chr(64) + "gmail.com"


class DailyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "profile"
        for name in (
            "socket.socket.connect",
            "socket.getaddrinfo",
            "paperpulse.delivery.credential",
        ):
            p = patch(name, side_effect=AssertionError("Unexpected live access"))
            p.start()
            self.addCleanup(p.stop)
        self.invoke("init", "--defaults", "--topics", "slip detection,corridor mapping")
        self.docs = read(cli.SAMPLE / "papers.json")
        self.settings = self.base / "settings.json"
        self.adjust(mailbox=ADDR)
        enrichment = patch("paperpulse.daily.bylines.enrich")
        self.enrich = enrichment.start()
        self.addCleanup(enrichment.stop)
        self.fetch = patch.object(arxiv, "fetch", return_value=self.docs)
        self.source = self.fetch.start()
        self.addCleanup(self.fetch.stop)

    def invoke(self, *args):
        with patch.object(sys, "argv", ["paperpulse.py", "--home", str(self.base), *args]):
            self.assertEqual(0, cli.main())

    def adjust(self, **changes):
        s = read(self.settings)
        s.update(changes)
        save(self.settings, s)

    def fake(self, batch):
        data = read(cli.SAMPLE / "selection.json")
        data["ratings"] = [
            dict(
                id=h["id"],
                **dict(zip(review.FIELDS, data["ratings"].get(h["id"], [3, 4, 3, 2, None]))),
            )
            for h in batch["hits"]
        ]
        return data

    def test_init_prefs(self):
        self.invoke(
            "prefs",
            "--reviewer",
            "ollama",
            "--model",
            "local",
            "--language",
            "zh",
            "--topics",
            "extra term",
            "--limit",
            "6",
        )
        self.invoke("doctor")
        s = read(self.settings)
        self.assertEqual(s["research"]["focus"][-1]["terms"], ["extra term"])
        self.assertEqual(s["limit"], 6)
        self.assertEqual(self.settings.stat().st_mode & 0o077, 0)
        self.assertEqual(s["mailbox"], ADDR)
        self.assertFalse(self.source.called)

    def test_interactive(self):
        with tempfile.TemporaryDirectory() as t:
            self.base = Path(t) / "new"
            with patch(
                "builtins.input", side_effect=["robotics", "example", "", "codex", "zh", ""]
            ):
                self.invoke("init")
            self.assertEqual(read(self.base / "settings.json")["reviewer"], "codex")
            with self.assertRaises(ValueError):
                setup.configure(
                    cli.parser().parse_args(["--home", str(self.base), "init", "--defaults"])
                )

    def test_rules(self):
        with patch.object(reviewer, "codex", side_effect=AssertionError):
            path, batch, selection = daily.preview(self.base)
        self.assertEqual(selection["ratings"], {})
        self.assertEqual(3, len(selection["papers"]))
        self.assertIn("No model review", (path / "preview/digest.html").read_text())
        self.assertFalse((self.base / "state.json").exists())
        self.assertFalse((self.base / "pending.json").exists())

    def test_codex_process(self):
        _, batch, _ = daily.preview(self.base)
        batch["private"] = "private-marker"
        batch["hits"][0]["focus"] = ["private-marker"]
        payload = self.fake(batch)
        payload["papers"].reverse()

        def fake_run(cmd, **opts):
            self.assertEqual(cmd[-1], "-")
            self.assertIn("--ephemeral", cmd)
            self.assertIn("--ignore-user-config", cmd)
            self.assertIn("read-only", cmd)
            self.assertNotIn("private-marker", opts["input"].decode())
            self.assertNotIn(ADDR, opts["input"].decode())
            self.assertNotIn("PAPERPULSE_SMTP_SECRET", opts["env"])
            self.assertNotIn("OPENAI_API_KEY", opts["env"])
            self.assertEqual(read(cmd[cmd.index("--output-schema") + 1]), reviewer.SCHEMA)
            self.assertEqual(
                Path(opts["cwd"]), Path(cmd[cmd.index("--output-last-message") + 1]).parent
            )
            save(cmd[cmd.index("--output-last-message") + 1], payload)
            return subprocess.CompletedProcess(cmd, 0)

        with patch.object(reviewer, "executable", return_value="stub"), patch(
            "subprocess.run", side_effect=fake_run
        ), patch.dict(os.environ, {"PAPERPULSE_SMTP_SECRET": "placeholder"}):
            s = reviewer.select(batch, dict(reviewer="codex", language="zh", model=""))
            self.assertEqual(s["papers"][0]["id"], "9901.00001")

    def test_bad_model(self):
        _, batch, _ = daily.preview(self.base)
        for mutate in (
            lambda d: d["ratings"].pop(),
            lambda d: d["ratings"].append(d["ratings"][0]),
            lambda d: d["papers"][0].update(id="9901.88888"),
            lambda d: d.update(recipient=ADDR),
            lambda d: d["papers"][0].update(why="<iframe>"),
        ):
            r = self.fake(batch)
            mutate(r)
            with self.assertRaises(ValueError):
                reviewer.decode(batch, r)

    def test_ollama(self):
        _, batch, _ = daily.preview(self.base)
        with patch("http.client.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(
                dict(message=dict(content=json.dumps(self.fake(batch))))
            ).encode()
            s = reviewer.select(batch, dict(reviewer="ollama", language="en", model="local"))
            self.assertEqual(2, len(s["papers"]))
            self.assertEqual(connect.call_args.args, ("127.0.0.1", 11434))
            response.status = 302
            with self.assertRaises(ValueError):
                reviewer.ollama("abc", "local")

    def test_no_candidates(self):
        self.source.return_value = {}
        self.adjust(reviewer="codex")
        with patch.object(reviewer, "codex", side_effect=AssertionError):
            daily.daily(self.base, True, now=NOW)
        self.assertEqual(daily.previous(self.base)["history"]["seen"], [])

    def test_schedule(self):
        with patch.dict(os.environ, {"PAPERPULSE_SMTP_SECRET": "private-marker"}):
            schedule.export(self.base, "14:00", True)
        data = (self.base / (schedule.LABEL + ".plist")).read_bytes()
        job = plistlib.loads(data)
        self.assertIn("--send", job["ProgramArguments"])
        self.assertNotIn(ADDR.encode(), data)
        self.assertNotIn(b"private-marker", data)
        with self.assertRaises(ValueError):
            schedule.export(self.base, "25:59", False)
        first = NOW.date()
        self.assertIsNone(daily.due(NOW - timedelta(hours=2), "14:00", first))
        self.assertEqual(daily.due(NOW + timedelta(hours=20), "14:00", first), first)
        self.assertEqual(
            daily.due(NOW + timedelta(days=4), "14:00", first), first + timedelta(days=4)
        )

    def test_lock(self):
        with daily.locked(self.base), self.assertRaises(RuntimeError):
            daily.daily(self.base, now=NOW)

    def test_failure_retry_limited(self):
        self.source.side_effect = OSError
        for _ in range(2):
            with self.assertRaises(OSError):
                daily.daily(self.base, False, "14:00", NOW.date(), NOW)
        daily.daily(self.base, False, "14:00", NOW.date(), NOW)
        self.assertEqual(self.source.call_count, 2)
        self.assertFalse((self.base / "state.json").exists())

    def test_timeout_stops_model_retries(self):
        self.adjust(reviewer="codex")
        with patch.object(reviewer, "executable", return_value="stub"), patch(
            "subprocess.run", side_effect=subprocess.TimeoutExpired("stub", 1)
        ) as call:
            with self.assertRaises(RuntimeError):
                daily.daily(self.base, True, "14:00", NOW.date(), NOW)
            daily.daily(self.base, True, "14:00", NOW.date(), NOW)
            self.assertEqual(call.call_count, 1)
        self.assertFalse((self.base / "state.json").exists())

    def test_self_send_and_dedupe(self):
        with patch.object(delivery, "credential", return_value="unusable"), patch(
            "smtplib.SMTP_SSL"
        ) as smtp:
            transport = smtp.return_value
            transport.sendmail.return_value = {}
            daily.daily(self.base, True, now=NOW)
            daily.daily(self.base, True, now=NOW)
            daily.daily(self.base, True, now=NOW + timedelta(days=1))
            self.assertEqual(self.source.call_count, 2)
            self.assertEqual(transport.sendmail.call_count, 1)
            sender, recipients, raw = transport.sendmail.call_args.args
            msg = BytesParser().parsebytes(raw)
            self.assertEqual((sender, recipients), (ADDR, [ADDR]))
            self.assertEqual(msg["To"], msg["From"])
            self.assertIsNone(msg["Bcc"])
            self.assertFalse((self.base / "pending.json").exists())

    def test_uncertain(self):
        def uncertain(user, body, mark):
            mark()
            raise RuntimeError("connection lost")

        with patch.object(delivery, "deliver", side_effect=uncertain) as transport:
            with self.assertRaises(RuntimeError):
                daily.daily(self.base, True, now=NOW)
            with self.assertRaises(ValueError):
                daily.daily(self.base, True, now=NOW + timedelta(days=1))
            daily.reconcile(self.base, "sent")
            daily.daily(self.base, True, now=NOW)
            self.assertEqual(transport.call_count, 1)

    def test_unsent(self):
        save(self.base / "pending.json", dict(done=str(NOW.date()), history={}))
        daily.reconcile(self.base, "unsent")
        self.assertEqual(daily.previous(self.base)["done"], "")
        self.assertFalse((self.base / "pending.json").exists())

    def test_headers(self):
        with self.assertRaises(ValueError):
            delivery.address(ADDR + "\nBcc: nobody")
        with self.assertRaises(ValueError):
            delivery.deliver(ADDR, b"Bcc: nobody\nSubject: hi\n\n", lambda: None)


class FeedTests(unittest.TestCase):
    xml = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:a="http://arxiv.org/schemas/atom">
    <entry><id>oai:arXiv.org:9901.00001v1</id><title>Synthetic</title>
    <published>2099-01-15T00:00:00-05:00</published>
    <summary>arXiv:9901.00001v1 Announce Type: new Abstract: Example.</summary>
    <a:announce_type>new</a:announce_type></entry></feed>"""

    def test_announcement(self):
        day = NOW.date()
        rows, _, _ = arxiv.parse(self.xml, day, day, announcements=True)
        self.assertEqual(rows["9901.00001"]["abstract"], "Example.")
        self.assertFalse(
            arxiv.parse(self.xml.replace(b">new<", b">replace<"), day, day, announcements=True)[0]
        )
        self.assertFalse(
            arxiv.parse(
                self.xml, day + timedelta(days=1), day + timedelta(days=1), announcements=True
            )[0]
        )

    def test_partial_coverage(self):
        from urllib.error import HTTPError

        with patch.object(
            arxiv, "fetch", side_effect=HTTPError("url", 429, "busy", {}, None)
        ), patch("time.sleep"), patch("urllib.request.urlopen") as u:
            u.return_value.__enter__.return_value.read.return_value = self.xml
            docs, limited = arxiv.recent(["cs.RO", "cs.RO"], NOW.date(), NOW.date())
            self.assertTrue(limited)
            self.assertEqual(len(docs), 1)
            self.assertEqual(u.call_count, 1)
            self.assertEqual(u.call_args.args[0].full_url, "https://rss.arxiv.org/atom/cs.RO")
            with self.assertRaises(ValueError):
                arxiv.recent(
                    ["cs.RO"], NOW.date() + timedelta(days=1), NOW.date() + timedelta(days=1)
                )

    def test_other_errors_propagate(self):
        from urllib.error import HTTPError

        with patch.object(
            arxiv, "fetch", side_effect=HTTPError("url", 400, "bad", {}, None)
        ), patch("urllib.request.urlopen", side_effect=AssertionError):
            with self.assertRaises(HTTPError):
                arxiv.recent(["cs.RO"], NOW.date(), NOW.date())

    def test_truncated_feed(self):
        from http.client import IncompleteRead

        with patch("time.sleep") as sleep, patch("urllib.request.urlopen") as u:
            body = u.return_value.__enter__.return_value.read
            body.side_effect = [IncompleteRead(b"partial"), self.xml]
            self.assertEqual(arxiv.download("test", 1), self.xml)
            sleep.assert_called_once()
            body.side_effect = [IncompleteRead(b"a"), IncompleteRead(b"b")]
            with self.assertRaises(IncompleteRead):
                arxiv.download("test", 1)
            self.assertEqual(u.call_count, 4)
