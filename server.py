"""Where Vercel starts the app. To run it on your own computer, see the README."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "backend"))

from main import app  # noqa: E402, F401
