"""Thumbnail AI: Estúdio de treino. Rode com `python studio.py` (ou o .exe empacotado)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from thumbapp.main import main  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    if "--run-mock" not in args[:1] and "--studio" not in args:
        args = ["--studio"] + args
    raise SystemExit(main(args))
