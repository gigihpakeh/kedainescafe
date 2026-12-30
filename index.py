"""Entry point for Vercel. The other deployments do not use this file."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from app.main import app  # noqa: E402

__all__ = ["app"]
