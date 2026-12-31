"""Sequential public arXiv metadata requests. Never accepts arbitrary endpoints."""
from datetime import datetime, timezone
import http.client
import urllib.error
import time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from .bylines import from_atom
from .support import ID, ensure


def parse(raw, begin, end, *, announcements=False):
    root = ET.fromstring(raw)
    rows = root.findall("{*}entry")
    works = {}
    older = False
    for entry in rows:

        def field(name):
            return " ".join((entry.findtext("{*}" + name) or "").split())

        if announcements:
            if field("announce_type") not in ("new", "cross"):
                continue
            aid = field("id").rsplit(":", 1)[-1].split("v")[0]
        else:
            aid = field("id").split("/abs/")[-1].split("v")[0]
        ensure(ID.fullmatch(aid), "Malformed arXiv response")
        published = (
            datetime.fromisoformat(field("published").replace("Z", "+00:00"))
            .astimezone(timezone.utc)
            .date()
        )
        if published < begin:
            older = True
        if begin <= published <= end and field("title") and field("summary"):
            summary = field("summary")
            if announcements and summary.startswith("arXiv:"):
                summary = summary.partition("Abstract:")[2].strip() or summary
            works[aid] = dict(
                title=field("title"),
                abstract=summary,
                created_date=str(published),
                byline=from_atom(entry),
            )
    return works, older, len(rows)


def download(request, timeout):
    """Retry a dropped public transfer once. Never replay a throttled HTTP request."""
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            if not raw.rstrip().endswith(b">"):
                raise http.client.IncompleteRead(raw)
            return raw
        except urllib.error.HTTPError:
            raise
        except (
            http.client.IncompleteRead,
            http.client.RemoteDisconnected,
            TimeoutError,
            ConnectionError,
            urllib.error.URLError,
        ):
            if attempt:
                raise
            print("Public feed transfer interrupted. Retrying once.")
            time.sleep(4)


def fetch(categories, begin, end):
    works = {}
    last = None
    for category in dict.fromkeys(categories):
        for start in range(0, 5000, 200):
            params = urllib.parse.urlencode(
                dict(
                    search_query="cat:" + category,
                    start=start,
                    max_results=200,
                    sortBy="submittedDate",
                    sortOrder="descending",
                )
            )
            request = urllib.request.Request(
                "https://export.arxiv.org/api/query?" + params,
                headers={"User-Agent": "PaperPulse/0.4"},
            )
            if last is not None:
                time.sleep(max(0, 3.2 - (time.monotonic() - last)))
            page, older, count = parse(download(request, 55), begin, end)
            last = time.monotonic()
            ensure(count or start, "No response for category")
            works.update(page)
            if older or count < 200:
                break
        else:
            raise ValueError("Page cap reached. Reduce the time window.")
    return works


def recent(categories, begin, end):
    """Use the latest announcements on throttling. Return a partial coverage flag."""
    try:
        return fetch(categories, begin, end), False
    except urllib.error.HTTPError as exc:
        if exc.code not in (429, 503):
            raise
        print(
            f"arXiv API returned HTTP {exc.code}. Using latest announcements only, not the entire window."
        )
    works = {}
    for category in dict.fromkeys(categories):
        time.sleep(3.2)
        req = urllib.request.Request(
            "https://rss.arxiv.org/atom/" + category, headers={"User-Agent": "PaperPulse/0.4"}
        )
        page, _, _ = parse(download(req, 30), begin, end, announcements=True)
        works.update(page)
    ensure(works, "No current announcements during API throttling. Please retry later.")
    return works, True
