from __future__ import annotations

import sys
from pathlib import Path

# Make the package importable as `soundslikeme` when tests run from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "soundslikeme" / "scripts"))
