"""Collect public credits independently of paper selection. Indices start at one."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unicodedata

from .support import ID, ensure

UNSAFE = re.compile(r"[<>@\x00-\x1f]|https?:|www\.|\bsrc\s*=|url\s*\(", re.I)
SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
MARKS = r"[*∗†‡✉§♠♣♦♥#✝]"
TEAM = re.compile(r".{1,110}\b(?:Team|Consortium|Research Group|AI Lab|Collaboration)$", re.I)
ORG = re.compile(
    r"\b(?:Universit\w*|Institute|College|School|Polytechnic|Laborator\w*|Labs?|Research|"
    r"Academy|Department|Center|Centre|MIT|ETH Zürich|Google|DeepMind|OpenAI|NVIDIA)\b|大学|研究院",
    re.I,
)
PAGE = """ObjC.import('PDFKit');
function run(args) {
    const doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(args[0]));
    return ObjC.unwrap(doc.pageAtIndex(0).string);
}"""


def clean(value, limit=150):
    if not isinstance(value, str) or UNSAFE.search(value):
        return ""
    value = " ".join(value.split())
    return value if len(value) <= limit else ""


def from_atom(entry):
    names, orgs, refs = [], [], []
    for author in entry.findall("{*}author"):
        name = clean(author.findtext("{*}name") or author.text)
        if not name:
            continue
        names.append(name)
        row = []
        for element in author.findall("{*}affiliation"):
            lab = clean(element.text, 240)
            if lab:
                if lab not in orgs:
                    orgs.append(lab)
                i = orgs.index(lab) + 1
                if i not in row:
                    row.append(i)
        refs.append(row)
    if len(names) == 1 and TEAM.fullmatch(names[0]):
        return {"team": names[0]}
    return dict(authors=names, institutions=orgs, refs=refs)


def first_page(aid):
    """Use only system tools on macOS. Keep the public PDF in a private temporary directory."""
    ensure(ID.fullmatch(aid), "Invalid arXiv ID")
    with tempfile.TemporaryDirectory(prefix="paperpulse-") as folder:
        path = Path(folder) / "paper.pdf"
        subprocess.run(
            [
                "/usr/bin/curl",
                "-q",
                "-fsS",
                "--proto",
                "=https",
                "--max-time",
                "20",
                "--max-filesize",
                "41943040",
                "-o",
                str(path),
                "https://arxiv.org/pdf/" + aid,
            ],
            check=True,
            timeout=23,
            stderr=subprocess.DEVNULL,
        )
        with path.open("rb") as stream:
            ensure(stream.read(5) == b"%PDF-", "Missing PDF")
        result = subprocess.run(
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", PAGE, str(path.resolve())],
            capture_output=True,
            timeout=10,
            check=True,
        )
        return result.stdout.decode("utf-8", errors="replace")[:16000]


def role_indices(page, suffixes, phrase):
    # A star by itself is ambiguous. Require its meaning in the first-page notes.
    symbols = set(re.findall(r"(" + MARKS + r")\s*(?:" + phrase + r")\b", page, re.I))
    return [i for i, s in enumerate(suffixes, 1) if symbols.intersection(s)]


def affiliations(tail, suffixes):
    tail = re.split(r"(?i)https?://|www\.|(?:^|\n)\s*(?:abstract|arxiv:)|" + MARKS, tail)[0]
    numbers = [list(dict.fromkeys(map(int, re.findall(r"\d{1,2}", s)))) for s in suffixes]
    fields = re.split(r"(?:^|[\s,;])(\d{1,2})\s*(?=[^\W\d_])", tail.strip())
    if len(fields) > 1:
        orgs = []
        for key, field in zip(fields[1::2], fields[2::2]):
            lines = field.strip(" ,;\n").splitlines()
            org = clean(lines[0], 240) if lines else ""
            if int(key) != len(orgs) + 1 or not ORG.search(org):
                return {}
            orgs.append(org)
        # Do not renumber an incomplete mapping.
        if set().union(*numbers) == set(range(1, len(orgs) + 1)):
            return dict(institutions=orgs, refs=numbers)
        return {}
    labs = []
    for line in tail.strip(" ,;\n").splitlines()[:6]:
        org = clean(line, 240)
        if not ORG.search(org) or len(org.split()) > 22:
            break
        if org not in labs:
            labs.append(org)
    return dict(institutions=labs, refs=[]) if labs else {}


def fold(text):
    # Preserve line breaks and markers while matching transliterated names.
    text = text.casefold().replace("ł", "l").replace("ø", "o")
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )


def column_affiliations(header, spans):
    """Handle layouts with an institution on the line underneath each author."""
    orgs, refs = [], []
    for start, end in spans:
        refs.append([])
        if header[header.rfind("\n", 0, start) + 1 : start].strip():
            continue
        rest, sep, tail = header[end:].partition("\n")
        if sep and not rest.strip():
            org = clean(tail.partition("\n")[0], 240)
            if ORG.search(org) and len(org.split()) <= 18:
                if org not in orgs:
                    orgs.append(org)
                refs[-1].append(orgs.index(org) + 1)
    if sum(bool(r) for r in refs) >= 2:
        return dict(institutions=orgs, refs=refs)
    return {}


def from_page(info, page, title):
    """Anchor on the feed's names. PDF columns can appear in a different order."""
    page = unicodedata.normalize("NFKC", page).replace("∗", "*")
    header = re.split(r"(?i)\babstract\b|摘要", page[:4500])[0]
    names = info.get("authors", [])
    if len(names) > 300:
        return info
    # Keep offsets into the original header for organization names.
    text, offsets = [], []
    for i, char in enumerate(header):
        fragment = fold(char)
        text.append(fragment)
        offsets.extend([i] * len(fragment))
    text = "".join(text)
    spans, suffixes = [], []
    for name in names:
        pattern = r"\s+".join(map(re.escape, fold(name).split()))
        matches = list(re.finditer(r"(?<!\w)" + pattern + r"(?![^\W\d_])", text))
        if len(matches) != 1:
            break
        match = matches[0]
        start, end = offsets[match.start()], offsets[match.end() - 1] + 1
        marker = re.match(r"(?:[ \t,]*(?:\d{1,2}|" + MARKS + r"))*", header[end:])
        suffixes.append(marker.group())
        spans.append((start, end + marker.end()))
    if not suffixes:
        # Accept a group credit only directly after the full title, never from the body.
        lines = [" ".join(line.split()) for line in header.splitlines() if line.strip()]
        for i, line in enumerate(lines[1:], 1):
            before = " ".join(lines[:i]).casefold()
            if (
                title
                and before.endswith(unicodedata.normalize("NFKC", title).casefold())
                and TEAM.fullmatch(line)
            ):
                if clean(line) and not any(fold(n) in text for n in names):
                    return {"team": line}
        return info
    if len(suffixes) != len(names) or len(set(spans)) != len(names):
        return info
    result = dict(info)
    if not info.get("institutions"):
        end = max(b for _, b in spans)
        result.update(column_affiliations(header, spans) or affiliations(header[end:], suffixes))
    for key, phrase in (
        ("equal", r"equal contributions?|contributed equally|co-first authors?"),
        ("corresponding", r"corresponding authors?|correspondence to"),
    ):
        indices = role_indices(page, suffixes, phrase)
        if indices:
            result[key] = indices
    return result


def enrich(batch, choice):
    """Best effort, only after selection. Never make a second model call."""
    if sys.platform != "darwin" or batch.get("synthetic"):
        return
    titles = {row["id"]: row["title"] for row in batch["hits"]}
    credits = batch.setdefault("bylines", {})
    for paper in choice["papers"][:3]:
        aid = paper["id"]
        info = credits.get(aid, {})
        if aid not in titles or not ID.fullmatch(aid) or info.get("team"):
            continue
        time.sleep(3.2)
        try:
            credits[aid] = from_page(info, first_page(aid), titles[aid])
        except (OSError, subprocess.SubprocessError, ValueError):
            continue


def indices(values, size):
    return (
        {i for i in values if type(i) is int and 1 <= i <= size}
        if isinstance(values, list)
        else set()
    )


def lines(info, zh):
    """Compact both text and HTML identically. Never infer roles from author order."""
    if not isinstance(info, dict):
        return []
    team = clean(info.get("team"), 200)
    if team:
        return [("团队" if zh else "Team", team)]
    names, orgs = info.get("authors"), info.get("institutions")
    if not isinstance(names, list) or not names or not all(clean(n) for n in names):
        return []
    if not isinstance(orgs, list) or not all(clean(n, 240) for n in orgs):
        orgs = []
    count = len(names)
    equal = indices(info.get("equal"), count)
    contact = indices(info.get("corresponding"), count)
    keep = set(range(1, count + 1)) if count < 8 else {1, 2, 3, count - 1, count} | equal | contact
    refs = info.get("refs")
    numbered = (
        len(orgs) > 1
        and isinstance(refs, list)
        and len(refs) == count
        and any(refs)
        and all(isinstance(r, list) and len(indices(r, len(orgs))) == len(r) for r in refs)
    )
    display, previous = [], 0
    for i in sorted(keep):
        if i > previous + 1:
            display.append("…")
        name = clean(names[i - 1])
        if numbered:
            name += "˒".join(str(n).translate(SUPERSCRIPT) for n in refs[i - 1])
        display.append(name + ("*" if i in equal else "") + ("✉" if i in contact else ""))
        previous = i
    result = [("作者" if zh else "Authors", " · ".join(display))]
    included = {n for i in keep for n in refs[i - 1]} if numbered else set()
    labs = [
        (str(i).translate(SUPERSCRIPT) + "\u00a0" if numbered else "") + clean(org, 240)
        for i, org in enumerate(orgs, 1)
        if len(orgs) <= 18 or i <= 8 or i in included
    ]
    if len(labs) < len(orgs):
        labs.append("…")
    result.append(
        ("机构" if zh else "Affiliations", " · ".join(labs) or ("暂未核实" if zh else "Unverified"))
    )
    return result
