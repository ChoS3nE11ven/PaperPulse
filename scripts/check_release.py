"""Audit a source-only checkout. Optionally write an allowlisted ZIP outside it."""
import argparse, hashlib
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = set(
    """
.gitignore RELEASE.md assets/logo.svg assets/banner.svg assets/badges.svg LICENSE README.md THIRD_PARTY.md paperpulse.py pyproject.toml requirements-semantic.txt
src/paperpulse/presets/default.json src/paperpulse/presets/robotics.json docs/design.md docs/privacy.md
prompts/research_review.md examples/preview.html examples/preview-en.html
scripts/check_release.py scripts/download_model.py scripts/install.sh tests/test_core.py tests/test_bylines.py tests/test_daily.py README.zh-CN.md docs/automation.md docs/showcase.html
""".split()
)
FILES.update(
    "src/paperpulse/" + s + ".py"
    for s in "__init__ arxiv bylines cli encoder model pipeline ranking render review semantic support worker zotero daily setup delivery reviewer schedule".split()
)
FILES.update(
    "src/paperpulse/samples/" + s + ".json" for s in "config papers library selection selection-en".split()
)
# Only reviewed PNGs can be packaged. Recheck pixels and metadata before a hash update.
REVIEWED_IMAGES = {
    "assets/digest-en.png": "4e5ece32f6cc19bd5e848f63959de4054761ac734a5764bb522818b5d676d9b3",
    "assets/digest.png": "0b6bb053d1502891b62a0791964e1348b01e8a92a05bcb4e96954e2f09d78b20",
    "assets/architecture.png": "bfb350dc19ce8483cf6341a9f458429bed81419465acb4815f17642bc1bc9081",
}
FILES.update(REVIEWED_IMAGES)
RULES = {
    "email": r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}",
    "personal path": r"/(?:Users|home|private/(?:tmp|var))/[^/\s]+/|[A-Z]:\\Users\\",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "secret": r"\b(?:gh[pousr]_|github_pat_|sk-|AIza|ya29\.|xox[baprs]-)[A-Za-z0-9._-]{15,}",
    "credential": r"""(?i)(?:api[_-]?key|password|access[_-]?token|authorization)\s*[:=]\s*['"]?[a-z0-9_.-]{8,}""",
    "local identifier": r"\b[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}\b|zotero://select/[a-zA-Z0-9]",
}


def checked():
    found = set()
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if rel.parts[0] == ".git":
            continue
        if path.is_symlink():
            raise ValueError(f"Symbolic link in {rel}")
        if not path.is_dir():
            found.add(rel.as_posix())
    if found != FILES:
        raise ValueError(
            f"Unexpected files: {len(found-FILES)}. Missing files: {len(FILES-found)}. Use a clean source tree."
        )
    result = {}
    for name in sorted(FILES):
        data = (ROOT / name).read_bytes()
        if name in REVIEWED_IMAGES:
            if hashlib.sha256(data).hexdigest() != REVIEWED_IMAGES[name]:
                raise ValueError(f"Review changed image and metadata before packaging {name}")
            result[name] = data
            continue
        if len(data) > 256_000 or b"\0" in data:
            raise ValueError(f"Binary or large file in {name}")
        text = data.decode("utf-8")
        for label, pattern in RULES.items():
            if re.search(pattern, text):
                raise ValueError(f"Possible {label} in {name}")
        result[name] = data
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    sources = checked()
    print(f"Checked {len(sources)} source files")
    if args.zip:
        if ROOT in args.zip.resolve().parents:
            raise ValueError("Write archives outside the project")
        with ZipFile(args.zip, "x") as archive:
            for name, raw in sources.items():
                info = ZipInfo("PaperPulse/" + name)
                info.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
                archive.writestr(info, raw, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    main()
