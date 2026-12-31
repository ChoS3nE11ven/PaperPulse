"""Preview and scheduled runs, with a lock and a crash-safe local outbox."""
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import os, tempfile
from pathlib import Path
from . import arxiv, bylines, delivery, pipeline, reviewer, setup, zotero
from .support import ensure, read, save


@contextmanager
def locked(base):
    ensure(os.name == "posix", "Daily state requires a POSIX lock")
    import fcntl

    with (base / "daily.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another run is active") from None
        yield


def build(base, s, history, day, feed=None, before_review=None):
    c = s["research"]
    groups, records = zotero.read_library(s["zotero"], c) if s["zotero"] else ([], [])
    start = day - timedelta(days=c["days"] - 1)
    fallback = False
    if feed:
        docs = read(feed)
    else:
        docs, fallback = arxiv.recent(c["categories"], start, day)
    batch = pipeline.prepare(c, groups, records, docs, day, history, s["semantic"])
    if fallback:
        batch["announcements"] = True
    batch["hits"] = batch["hits"][: s["limit"]]
    batch["language"] = s["language"]
    if feed:
        batch["synthetic"] = True
    if before_review and batch["hits"] and s["reviewer"] != "rules":
        before_review()
    choice = reviewer.select(batch, s)
    if not feed:
        bylines.enrich(batch, choice)
    path = Path(tempfile.mkdtemp(prefix="issue-" + str(day) + "-", dir=base))
    save(path / "batch.json", batch)
    save(path / "selection.json", choice)
    total = pipeline.publish_local(
        batch, choice, path / "preview", demo=bool(feed), rules=s["reviewer"] == "rules"
    )
    print(f"{batch['scanned']} eligible papers, {len(batch['hits'])} shortlisted.")
    print(
        f"{total} picks. "
        + (f"Open {path/'preview'/'digest.html'}" if total else "No message generated.")
    )
    return path, batch, choice


def previous(base):
    state = base / "state.json"
    return read(state) if state.exists() else dict(done="", history={"seen": [], "titles": []})


def preview(folder, feed=None):
    base, s = setup.load(folder)
    with locked(base):
        return build(base, s, previous(base)["history"], datetime.now(timezone.utc).date(), feed)


def due(now, at, start):
    day = now.date()
    if now.strftime("%H:%M") < at:
        day -= timedelta(days=1)
    return day if day >= start else None


def settle(base, status):
    pending = base / "pending.json"
    ensure(pending.is_file(), "No pending delivery")
    item = read(pending)
    if status == "sent":
        save(base / "state.json", item)
    else:
        ensure(status == "unsent" and previous(base)["done"] != item["done"], "Already recorded")
    pending.unlink()


def reconcile(folder, status):
    base = setup.root(folder)
    with locked(base):
        settle(base, status)
        print("Pending delivery resolved. No message sent.")


def daily(folder, send=False, slot=None, start=None, now=None):
    base, s = setup.load(folder)
    now = now or datetime.now().astimezone()
    day = due(now, slot, start) if slot else now.date()
    if not day:
        return
    with locked(base):
        state = previous(base)
        if (base / "pending.json").exists():
            ensure(
                read(base / "pending.json") == state,
                "Delivery uncertain. Check Sent and use resolve sent or resolve unsent.",
            )
            (base / "pending.json").unlink()
        if state["done"] >= str(day):
            print("Already complete.")
            return
        if send:
            delivery.address(s["mailbox"])
        attempts = base / "attempts.json"
        count = 0
        if attempts.exists():
            item = read(attempts)
            if item["day"] == str(day):
                count = item["count"]
        if slot and count >= 2:
            print("Automatic attempts exhausted. Inspect locally before retrying manually.")
            return
        save(attempts, dict(day=str(day), count=count + 1))
        # A local day identifies the delivery slot. Query the latest available UTC window.
        path, batch, choice = build(
            base,
            s,
            state["history"],
            now.astimezone(timezone.utc).date(),
            before_review=lambda: save(attempts, dict(day=str(day), count=2)),
        )
        history = path / "history.json"
        save(history, state["history"])
        pipeline.record(batch, choice, history, rules=s["reviewer"] == "rules")
        updated = dict(done=str(day), history=read(history))
        if send and choice["papers"]:
            delivery.deliver(
                s["mailbox"],
                (path / "preview" / "digest.eml").read_bytes(),
                lambda: save(base / "pending.json", updated),
            )
            settle(base, "sent")
        else:
            save(base / "state.json", updated)
        print(f"Completed slot {day}.")
