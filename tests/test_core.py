import copy, hashlib, json, sqlite3, sys, tempfile, unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from paperpulse import arxiv, cli, pipeline, ranking, review, zotero
from paperpulse.support import read, save, validate

DAY = date(2099, 1, 15)


class TestDigest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.out = Path(td.name)
        self.cfg = validate(read(cli.SAMPLE / "config.json"))
        self.lib = read(cli.SAMPLE / "library.json")
        self.docs = read(cli.SAMPLE / "papers.json")
        self.choice = read(cli.SAMPLE / "selection.json")
        self.batch = pipeline.prepare(
            self.cfg, self.lib["groups"], self.lib["records"], self.docs, DAY
        )

    def test_offline(self):
        with patch("socket.getaddrinfo", side_effect=AssertionError), patch(
            "socket.socket.connect", side_effect=AssertionError
        ), patch.object(zotero, "read_library", side_effect=AssertionError):
            cli.demo(self.out / "demo")
        for filename in ("digest.html", "digest.txt"):
            text = (self.out / "demo" / filename).read_text()
            self.assertIn("虚构", text)
            self.assertNotIn("arxiv.org", text)
        self.assertEqual(len(self.batch["hits"]), 3)
        self.assertNotIn("PAPER001", json.dumps(self.batch))
        with self.assertRaises(FileExistsError):
            cli.demo(self.out / "demo")

    def test_history(self):
        note = self.out / "history.json"
        for number in (0, 1, 2, 3):
            chosen = copy.deepcopy(self.choice)
            extra = dict(chosen["papers"][0], id="9901.00003")
            chosen["papers"] = (chosen["papers"] + [extra])[:number]
            target = self.out / str(number)
            pipeline.publish_local(self.batch, chosen, target)
            self.assertEqual((target / "digest.eml").exists(), bool(number))
            if number:
                self.assertEqual(
                    (target / "digest.html").read_text().count('href="https://arxiv.org/'),
                    2 * number,
                )
        self.assertFalse(note.exists())
        pipeline.record(self.batch, self.choice, note)
        before = note.read_bytes()
        pipeline.record(self.batch, self.choice, note)
        self.assertEqual(note.read_bytes(), before)
        self.assertFalse(
            pipeline.prepare(
                self.cfg, self.lib["groups"], self.lib["records"], self.docs, DAY, read(note)
            )["hits"]
        )

    def test_empty(self):
        empty = dict(self.batch, hits=[])
        self.assertEqual(
            pipeline.publish_local(empty, dict(ratings={}, lead="", papers=[]), self.out / "empty"),
            0,
        )

    def test_invalid_selection(self):
        for mutate in (
            lambda x: x.update(papers=x["papers"] * 2),
            lambda x: x["papers"].reverse(),
            lambda x: x["papers"].append(x["papers"][0]),
            lambda x: x["ratings"].pop("9901.00003"),
            lambda x: x.update(to="elsewhere"),
            lambda x: x["papers"][0].update(finding="<img src=x>"),
            lambda x: x["ratings"]["9901.00001"].__setitem__(0, float("nan")),
        ):
            data = copy.deepcopy(self.choice)
            mutate(data)
            with self.assertRaises(ValueError):
                review.validate_selection(self.batch, data)
        with self.assertRaises(ValueError):
            f = self.out / "dup.json"
            f.write_text('{"rating":1,"rating":2}')
            read(f)

    def test_scoring(self):
        same = {key: [8, 8, 8, 8, None] for key in self.choice["ratings"]}
        self.assertTrue(all(x["score"] == 80 for x in review.evaluate(self.batch, same)))

    def test_recency(self):
        paper = self.lib["records"][0]

        def signal(rows):
            return ranking.profile(self.cfg, self.lib["groups"], rows, DAY)["Manipulation"]

        self.assertEqual(signal([dict(paper, added="2098-11-16")]), 2)
        self.assertEqual(signal([dict(paper, added="2098-11-17")]), 2.5)
        self.assertEqual(signal([paper, paper]), 2.5)
        self.assertEqual(signal([dict(paper, DOI=str(i)) for i in range(20)]), 4)
        self.assertEqual(signal([dict(paper, added="2099-01-16")]), 2)

    def test_semantic_dedup(self):
        config = dict(self.cfg, focus=[])
        docs = {"9901.00001": self.docs["9901.00001"], "9901.00002": self.docs["9901.00002"]}
        anchors = {k: (0.88, "Navigation") for k in docs}
        self.assertEqual(
            len(ranking.shortlist(config, docs, {"Navigation": 1}, anchors, lambda a, b: 0.95)), 1
        )

    def test_arxiv(self):
        page = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>https://arxiv.org/abs/9901.00001v2</id><published>2099-01-15T01:00:00Z</published><title>Demo</title><summary>Experiment</summary></entry></feed>'
        works, older, n = arxiv.parse(page, DAY, DAY)
        self.assertEqual(list(works), ["9901.00001"])
        self.assertFalse(older)
        self.assertEqual(n, 1)

    def test_snapshot(self):
        db = self.out / "zotero.sqlite"
        with closing(sqlite3.connect(db)) as c:
            c.executescript(
                """
            CREATE TABLE libraries(libraryID,type);
            CREATE TABLE collections(collectionID,libraryID,key,collectionName);
            CREATE TABLE deletedCollections(collectionID);
            CREATE TABLE deletedItems(itemID);
            CREATE TABLE items(itemID,libraryID,key,itemTypeID,dateAdded);
            CREATE TABLE collectionItems(collectionID,itemID);
            CREATE TABLE itemTypes(itemTypeID,typeName);
            CREATE TABLE itemData(itemID,fieldID,valueID);
            CREATE TABLE fields(fieldID,fieldName);
            CREATE TABLE itemDataValues(valueID,value);
            INSERT INTO libraries VALUES(1,'user'),(2,'group');
            INSERT INTO collections VALUES(1,1,'COL','Demo Grasping'),(2,2,'TEAM','Demo Grasping');
            INSERT INTO fields VALUES(1,'title'),(2,'extra');
            INSERT INTO itemTypes VALUES(1,'preprint'),(2,'note'),(3,'annotation'),(4,'attachment');
            INSERT INTO deletedItems VALUES(5);
            INSERT INTO itemDataValues VALUES(1,'Synthetic anchor'),(2,'HIDDEN');
            """
            )
            for i in range(1, 7):
                library = 2 if i == 6 else 1
                c.execute(
                    "INSERT INTO items VALUES(?,?,?,?,?)",
                    (i, library, str(i), i if i <= 4 else 1, "2099-01-01 10:00:00"),
                )
                c.execute("INSERT INTO collectionItems VALUES(?,?)", (library, i))
                c.execute("INSERT INTO itemData VALUES(?,1,?)", (i, 1 if i == 1 else 2))
            c.execute("INSERT INTO itemData VALUES(1,2,2)")
            c.commit()
        digest = hashlib.sha256(db.read_bytes()).hexdigest()
        groups, lib = zotero.read_library(self.out, self.cfg)
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(lib), 1)
        self.assertNotIn("HIDDEN", str(lib))
        self.assertEqual(digest, hashlib.sha256(db.read_bytes()).hexdigest())
        self.assertEqual(list(self.out.iterdir()), [db])


if __name__ == "__main__":
    unittest.main()
