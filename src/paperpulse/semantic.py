"""Start the optional, offline Paperfind backend with a temporary home."""
from pathlib import Path
import os, subprocess, sys, tempfile
from .model import verify
from .support import ensure, read, save


def select(model, config, groups, library, docs, profile):
    ensure(sys.version_info >= (3, 11), "Use Python 3.11 for the semantic backend")
    model = Path(model).expanduser().resolve(strict=True)
    verify(model)
    with tempfile.TemporaryDirectory(prefix="paperpulse-rank-") as scratch:
        home = Path(scratch)
        env = dict(
            HOME=scratch,
            PATH=os.defpath,
            TMPDIR=scratch,
            XDG_CACHE_HOME=scratch,
            PAPERFIND_DATA_DIR=scratch,
            ZOTERO_USER_ID="offline",
            ZOTERO_LIBRARY_TYPE="user",
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            HF_HUB_DISABLE_TELEMETRY="1",
            EMBEDDING_PROVIDER="huggingface",
            EMBEDDING_MODEL=str(model),
            ANONYMIZED_TELEMETRY="FALSE",
            TOKENIZERS_PARALLELISM="false",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            RAYON_NUM_THREADS="1",
        )
        save(home / "input.json", [config, groups, library, docs, profile])
        r = subprocess.run(
            [sys.executable, "-I", "-B", str(Path(__file__).with_name("worker.py"))],
            cwd=scratch,
            env=env,
            capture_output=True,
            timeout=720,
        )
        if r.returncode:
            reason = (
                "Install semantic dependencies first"
                if b"ModuleNotFoundError" in r.stderr
                else "Check model, collection names and dependency versions"
            )
            raise RuntimeError("Local retrieval failed. " + reason)
        return read(home / "hits.json")
