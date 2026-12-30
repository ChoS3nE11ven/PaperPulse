"""Explicit opt-in download of two versioned public files."""
from pathlib import Path
import os, shutil, sys, tempfile, urllib.request

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from paperpulse.model import BASE, FILES, check


def main():
    os.umask(0o077)
    directory = root / "models" / "minilm"
    if (root / "models").is_symlink() or directory.is_symlink():
        raise ValueError("Model directory must be local")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, digest in FILES.items():
        target = directory / Path(name).name
        if target.exists():
            check(target, digest)
            continue
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            part = Path(tmp) / "download"
            with urllib.request.urlopen(BASE + name, timeout=90) as src, part.open("xb") as stream:
                shutil.copyfileobj(src, stream)
            check(part, digest)
            part.replace(target)
    print("Verified MiniLM files in models/minilm")


if __name__ == "__main__":
    main()
