"""Read just the configured collections from a disposable SQLite snapshot."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import re, tempfile, shutil, sqlite3
from contextlib import closing
from .support import ensure


def read_library(directory, config):
    directory = Path(directory).expanduser().resolve(strict=True)
    db = directory / "zotero.sqlite"
    ensure(db.is_file(), "Missing zotero.sqlite")

    def stamp():
        result = {}
        for p in (db, directory / "zotero.sqlite-wal"):
            if p.exists():
                stat = p.stat()
                result[p.name] = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
        return result

    with tempfile.TemporaryDirectory(prefix="paperpulse-snapshot-") as temp:
        before = stamp()
        for name in before:
            shutil.copyfile(directory / name, Path(temp) / name)
        ensure(before == stamp(), "Zotero changed during snapshot. Retry when idle.")
        with closing(sqlite3.connect(str(Path(temp) / db.name))) as conn:
            conn.execute("PRAGMA query_only=ON")
            ensure(conn.execute("PRAGMA quick_check").fetchone() == ("ok",), "Invalid snapshot")
            return select_rows(conn, config)


def select_rows(conn, config):
    names = {name for area in config["areas"].values() for name in area["collections"]}
    groups = {}
    for name, key in conn.execute(
        """SELECT c.collectionName,c.key FROM collections c
      JOIN libraries l ON l.libraryID=c.libraryID
      WHERE l.type='user' AND c.collectionID NOT IN (SELECT collectionID FROM deletedCollections)"""
    ):
        if name in names:
            ensure(name not in groups, "Duplicate collection names. Choose unique collections.")
            groups[name] = key
    ensure(groups, "No configured collections matched the personal library")
    tz = ZoneInfo(config.get("timezone", "UTC"))
    rows = {}
    query = """SELECT i.key,t.typeName,i.dateAdded,c.collectionName,f.fieldName,v.value
        FROM items i JOIN itemTypes t USING(itemTypeID)
        JOIN libraries l USING(libraryID)
        JOIN collectionItems ci USING(itemID)
        JOIN collections c ON c.collectionID=ci.collectionID AND c.libraryID=i.libraryID
        JOIN itemData d ON d.itemID=i.itemID
        JOIN fields f ON f.fieldID=d.fieldID
        JOIN itemDataValues v ON v.valueID=d.valueID
        WHERE l.type='user' AND i.itemID NOT IN (SELECT itemID FROM deletedItems)
        AND c.collectionID NOT IN (SELECT collectionID FROM deletedCollections)
        AND t.typeName NOT IN ('note','annotation','attachment','computerProgram')
        AND f.fieldName IN ('title','abstractNote','DOI','url','archiveID')
        ORDER BY i.itemID"""
    for key, kind, added, name, field, value in conn.execute(query):
        if name not in groups:
            continue
        day = datetime.fromisoformat(added).replace(tzinfo=timezone.utc).astimezone(tz).date()
        item = rows.setdefault(
            key, dict(key=key, itemType=kind, added=day.isoformat(), collections=[])
        )
        if groups[name] not in item["collections"]:
            item["collections"].append(groups[name])
        item[field] = value
    records = []
    for item in rows.values():
        if not item.get("title"):
            continue
        raw = " ".join((item.get("DOI", ""), item.pop("url", ""), item.pop("archiveID", "")))
        match = re.search(r"(?:arxiv[.:]|abs/|pdf/)(\d{4}\.\d{4,5})", raw, re.I)
        if match:
            item["DOI"] = "arxiv:" + match[1]
        records.append(item)
    ensure(records, "No papers in the configured collections")
    return [
        {"data": {"name": name, "key": key, "parentCollection": None}}
        for name, key in groups.items()
    ], records
