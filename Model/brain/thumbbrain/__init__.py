"""thumbbrain: the Roblox thumbnail assistant ("brain") behind the Generator app.

It talks with the user (Portuguese, English and more), reads references and the
place, searches the web, plans the thumbnail, calls the image engine (thumbengine),
reviews the result and keeps per-image context for edits and A/B tests.
"""

import sys
from pathlib import Path

BRAIN_DIR = Path(__file__).resolve().parent.parent  # .../Model/brain
MODEL_DIR = BRAIN_DIR.parent
PROJECT_DIR = MODEL_DIR.parent
ENGINE_DIR = MODEL_DIR / "engine"

if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

__version__ = "1.0.0"
