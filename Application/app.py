"""Thumbnail AI: Gerador. Rode com `python app.py` (ou o .exe empacotado)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from thumbapp.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
