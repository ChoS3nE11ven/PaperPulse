"""Checkout launcher. The offline demo requires only Python 3.9+."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from paperpulse.cli import main

    sys.exit(main())
