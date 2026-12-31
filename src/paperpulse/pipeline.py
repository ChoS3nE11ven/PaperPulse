"""Prepare a review packet and render a separate, address-free local digest."""
from datetime import date
from pathlib import Path
from . import ranking, render, review, semantic
from .support import ensure, save, read, norm


def prepare(config, groups, records, docs, day, history=None, model=None):
    weights = ranking.profile(config, groups, records, day)
    pool = dict(ranking.eligible(docs, records, history or {}))
    if model and pool:
        hits = semantic.select(model, config, groups, records, pool, weights)
    else:
        hits = ranking.shortlist(config, pool, weights)
    bylines = {h["id"]: pool[h["id"]]["byline"] for h in hits if "byline" in pool[h["id"]]}
    return dict(date=day.isoformat(), scanned=len(pool), areas=weights, hits=hits, bylines=bylines)


def publish_local(batch, selection, directory, demo=False, *, rules=False):
    ranked = review.validate_selection(batch, selection, rules=rules)
    date.fromisoformat(batch["date"])
    ensure(type(batch["scanned"]) is int and batch["scanned"] >= len(ranked), "Invalid count")
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    if selection["papers"]:
        rows = [
            dict(title=x["title"], url="https://arxiv.org/abs/" + x["id"]) for x in batch["hits"]
        ]
        render.generate(selection, rows, batch, directory, demo or batch.get("synthetic") is True)
    save(directory / "ranking.json", ranked)
    return len(selection["papers"])


def record(batch, selection, history_path, *, rules=False):
    """Explicit local acknowledgement. No automatic history changes on preview."""
    review.validate_selection(batch, selection, rules=rules)
    history_path = Path(history_path)
    old = read(history_path) if history_path.exists() else {"seen": [], "titles": []}
    ensure(set(old) == {"seen", "titles"}, "Unrecognized history file")
    selected = {p["id"] for p in selection["papers"]}
    seen = set(old["seen"]) | {p["id"] for p in batch["hits"]}
    titles = set(old["titles"]) | {norm(p["title"]) for p in batch["hits"] if p["id"] in selected}
    save(history_path, dict(seen=sorted(seen), titles=sorted(titles)))
