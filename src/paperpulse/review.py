"""The reviewer supplies marks. These functions only validate and rank them."""
from math import isfinite
import re
from .support import ensure, ID

FIELDS = ("relevance", "novelty", "insight", "evidence", "reproducibility")
WEIGHTS = (30, 25, 20, 15, 10)


def evaluate(batch, ratings):
    ids = [r["id"] for r in batch["hits"]]
    ensure(
        len(set(ids)) == len(ids) and all(ID.fullmatch(i) for i in ids),
        "Invalid or duplicate candidates",
    )
    ensure(
        isinstance(ratings, dict) and set(ids) == set(ratings), "Score all candidates exactly once"
    )
    ranked = []
    for aid in ids:
        marks = ratings[aid]
        ensure(
            isinstance(marks, list) and len(marks) == 5 and None not in marks[:4],
            "Expected five ratings",
        )
        pairs = [(x, w) for x, w in zip(marks, WEIGHTS) if x is not None]
        ensure(
            all(type(x) in (int, float) and isfinite(x) and 0 <= x <= 10 for x, w in pairs),
            "Invalid score",
        )
        score = round(10 * sum(x * w for x, w in pairs) / sum(w for x, w in pairs), 3)
        ranked.append(dict(id=aid, marks=marks, score=score))
    return sorted(ranked, key=lambda x: (-x["score"], -x["marks"][3], -x["marks"][0], x["id"]))


def validate_selection(batch, review, *, rules=False):
    ensure(set(review) == {"ratings", "lead", "papers"}, "Unexpected review fields")
    if rules:
        from .reviewer import extract

        ensure(review == extract(batch, batch["language"]), "Invalid rules selection")
        ranked = [dict(id=p["id"], position=i) for i, p in enumerate(batch["hits"], 1)]
    else:
        ranked = evaluate(batch, review["ratings"])
    picks = review["papers"]
    ensure(isinstance(picks, list) and len(picks) <= 3, "Select zero to three papers")
    order = {x["id"]: i for i, x in enumerate(ranked)}
    positions = [order[p["id"]] for p in picks]
    ensure(positions == sorted(set(positions)), "Picks must be unique and ranked")

    def check(text, n):
        ensure(
            isinstance(text, str)
            and 0 < len(text.strip()) <= n
            and not re.search(r"[\x00-\x1f<>@]|https?:|www\.", text, re.I),
            "Invalid or oversized review text",
        )

    if picks:
        check(review["lead"], 170)
    for p in picks:
        ensure(set(p) == {"id", "tags", "headline", "finding", "why"}, "Unexpected paper fields")
        ensure(isinstance(p["tags"], list) and 1 <= len(p["tags"]) <= 2, "Expected 1 or 2 tags")
        for tag in p["tags"]:
            check(tag, 38)
        for key, n in (("headline", 90), ("finding", 240), ("why", 190)):
            check(p[key], n)
    return ranked
