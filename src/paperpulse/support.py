"""Small shared validation and private run-file utilities."""
import json, os, re, tempfile, unicodedata
from pathlib import Path

ID = re.compile(r"[0-9]{2}(?:0[1-9]|1[0-2])\.[0-9]{4,5}")


def norm(s):
    return " ".join(re.sub(r"[\W_]+", " ", unicodedata.normalize("NFKC", s).casefold()).split())


def ensure(condition, message):
    if not condition:
        raise ValueError(message)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        ensure(key not in result, "Duplicate key in JSON")
        result[key] = value
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=_unique)


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    ensure(not path.is_symlink(), "Output cannot be a symbolic link")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        try:
            f.write(
                data
                if isinstance(data, bytes)
                else (
                    json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
                ).encode()
            )
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def validate(config):
    areas = config["areas"]
    ensure(isinstance(areas, dict) and areas, "Specify at least one area")
    names = set()
    for label, a in areas.items():
        ensure(
            label.strip() and isinstance(a["collections"], list) and a["collections"],
            "Missing collection mapping",
        )
        for name in a["collections"]:
            ensure(name.strip() and name not in names, "Each collection must map to one area")
            names.add(name)
        ensure(0 <= a.get("base", 0) <= 4, "Area weights must be in [0,4]")
    topics = set()
    for f in config["focus"]:
        ensure(f["name"] not in topics and f["area"] in areas, "Invalid topic mapping")
        topics.add(f["name"])
        ensure(
            isinstance(f["terms"], list) and f["terms"] and all(norm(s) for s in f["terms"]),
            "Invalid topic terms",
        )
        ensure(0 <= f.get("bonus", 0) <= 4 and 0 <= f.get("floor", 0) <= 12, "Invalid topic weight")
    ensure(
        isinstance(config["categories"], list)
        and config["categories"]
        and all(re.fullmatch(r"[a-zA-Z0-9.-]+", c) for c in config["categories"]),
        "Invalid arXiv categories",
    )
    ensure(1 <= config.get("days", 5) <= 30, "Use a 1 to 30 day window")
    return config
