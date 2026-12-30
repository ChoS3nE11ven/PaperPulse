"""Retrieve by collection and topic, then rank and deduplicate across areas."""
from collections import Counter, defaultdict
from datetime import date
import re
from .support import norm, ensure, ID

EVIDENCE = re.compile(
    r"\b(?:evaluat\w*|experiment\w*|benchmark\w*|ablation\w*|trials?|prov(?:e|es|ed)|theorem\w*|counterexample\w*|field tests?|real[- ]world (?:robot|test|deployment|task)|open[- ]source[ds]?|data ?set\w*)\b|\d\s*%",
    re.I,
)


def profile(config, groups, library, day):
    mapping = {col: name for name, a in config["areas"].items() for col in a["collections"]}
    areas = {g["data"]["key"]: mapping.get(g["data"]["name"]) for g in groups}
    recent = defaultdict(float)
    seen = set()
    for item in library:
        if item["itemType"] in ("attachment", "note", "annotation"):
            continue
        added = date.fromisoformat(item["added"])
        identity = (item.get("DOI") or norm(item["title"])).casefold()
        topics = set(filter(None, (areas.get(k) for k in item["collections"])))
        if not topics or identity in seen or not 0 <= (day - added).days < 60:
            continue
        seen.add(identity)
        for topic in topics:
            recent[topic, added] += (0.25 if item["itemType"] == "webpage" else 0.5) / len(topics)
    return {
        name: round(
            a.get("base", 0)
            + min(4, sum(min(2, v) for (area, _), v in recent.items() if area == name)),
            3,
        )
        for name, a in config["areas"].items()
    }


def focus(config, title, abstract):
    text = " " + norm(title + " " + abstract) + " "

    def contains(term):
        return " " + norm(term) + " " in text

    return [
        f
        for f in config["focus"]
        if any(map(contains, f["terms"]))
        and (not f.get("context") or any(map(contains, f["context"])))
    ]


def eligible(docs, library, history):
    titles = {norm(r["title"]) for r in library} | set(history.get("titles", []))
    ids = {r.get("DOI", "").lower().removeprefix("arxiv:") for r in library} | set(
        history.get("seen", [])
    )
    for aid, d in docs.items():
        ensure(ID.fullmatch(aid) and norm(d["title"]) and d["abstract"].strip(), "Invalid paper")
        if aid not in ids and norm(d["title"]) not in titles:
            yield aid, d


def shortlist(config, docs, profile, anchors=None, similar=None):
    """anchors maps a paper ID to (cosine, area). It never leaves the ranking step."""
    anchors = anchors or {}
    ranked, explore = [], []
    for aid, doc in docs.items():
        title, abstract = doc["title"], doc["abstract"]
        matches = focus(config, title, abstract)
        if not EVIDENCE.search(abstract) and not (
            matches
            and re.search(r"baseline|correlation|compared", abstract, re.I)
            and re.search(r"\d+\.\d+", abstract)
        ):
            continue
        cosine, area = anchors.get(aid, (None, None))
        if not matches and area is None:
            continue
        # Prefer a title match to a retrieval anchor from an adjacent field.
        title_matches = focus(config, title, "")
        if matches and (title_matches or area is None):
            best = max(title_matches or matches, key=lambda f: f.get("bonus", 0))
            area = best["area"]
        bonus = max(
            profile[area] + max((x.get("bonus", 0) for x in matches), default=0),
            max((x.get("floor", 0) for x in matches), default=0),
        )
        paper = dict(
            id=aid, title=title, abstract=abstract, area=area, focus=[m["name"] for m in matches]
        )
        score = 100 * (cosine or 0) + bonus
        if cosine is not None and cosine >= 0.48 and score >= 55:
            ranked.append((score, paper))
        elif matches:
            explore.append((100 * bool(title_matches) + bonus + (cosine or 0), paper))

    def ordered(rows):
        return sorted(rows, key=lambda pair: (-pair[0], pair[1]["id"]))

    ranked = ordered(ranked)
    counts = Counter()
    extra = []
    for score, paper in ordered(explore):
        topic = min(paper["focus"], key=lambda name: counts[name])
        extra.append((score - 4 * counts[topic], paper))
        counts[topic] += 1
    selected = []
    titles = set()
    for _, paper in ranked[:70] + ordered(extra) + ranked[70:]:
        name = norm(paper["title"])
        if name in titles or (
            similar and any(similar(paper["id"], r["id"]) >= 0.94 for r in selected)
        ):
            continue
        selected.append(paper)
        titles.add(name)
        if len(selected) == 85:
            break
    return selected
