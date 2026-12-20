"""thumbtrain: dataset building and LoRA training for FLUX 3 Image Klein (contract 3 in ARCHITECTURE.md)."""

import sys
from pathlib import Path

TRAINING_DIR = Path(__file__).resolve().parent.parent  # .../Model/training
MODEL_DIR = TRAINING_DIR.parent
PROJECT_DIR = MODEL_DIR.parent
ENGINE_DIR = MODEL_DIR / "engine"

# reuse the engine's JSON-lines event writer
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

__version__ = "1.0.0"
