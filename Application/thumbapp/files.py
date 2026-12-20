"""URLs locais para arquivos de imagem, miniaturas em cache e ações no Explorer."""
from __future__ import annotations

import base64
import hashlib
import os
import subprocess
from pathlib import Path
from urllib.parse import quote

from . import paths

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def file_url(path: str | Path | None, version: int | str | None = None, width: int | None = None) -> str | None:
    if not path:
        return None
    p = str(path)
    token = base64.urlsafe_b64encode(p.encode("utf-8")).decode("ascii").rstrip("=")
    url = "/f/" + token + "/" + quote(Path(p).name)
    q = []
    if width:
        q.append("w=%d" % width)
    if version is not None:
        q.append("v=%s" % version)
    return url + ("?" + "&".join(q) if q else "")


def decode_token(token: str) -> Path | None:
    try:
        pad = "=" * (-len(token) % 4)
        return Path(base64.urlsafe_b64decode(token + pad).decode("utf-8"))
    except Exception:
        return None


def servable(path: Path) -> bool:
    return path.suffix.lower() in IMAGE_EXT and path.is_file() and paths.is_allowed(path)


def thumbnail(path: Path, width: int) -> Path:
    """Miniatura JPEG em cache (para grades da Biblioteca)."""
    width = max(64, min(int(width), 1600))
    st = path.stat()
    key = hashlib.sha1(f"{path}|{st.st_mtime_ns}|{st.st_size}|{width}".encode("utf-8")).hexdigest()
    out = paths.cache_dir() / "thumbs" / (key + ".jpg")
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    from PIL import Image  # import tardio: Pillow só é carregado quando necessário

    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width > width:
            im.thumbnail((width, width * 4))
        tmp = out.with_suffix(".tmp")
        im.save(tmp, "JPEG", quality=86, optimize=True)
    os.replace(tmp, out)
    return out


def image_size(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image

        with Image.open(path) as im:
            return im.width, im.height
    except Exception:
        return 0, 0


def open_path(path: Path, reveal: bool = False) -> None:
    if not path.exists() or not paths.is_allowed(path):
        raise FileNotFoundError(str(path))
    if os.name != "nt":
        return
    if reveal and path.is_file():
        subprocess.Popen('explorer /select,"%s"' % str(path.resolve()), creationflags=CREATE_NO_WINDOW)
    elif path.is_dir() or path.suffix.lower() in IMAGE_EXT:
        os.startfile(str(path))  # noqa: S606 (pasta ou imagem dentro das pastas permitidas)
    else:
        raise PermissionError(str(path))


def copy_image_to_clipboard(path: Path) -> None:
    """Cópia de imagem pelo Windows Forms (usado quando o navegador não consegue copiar)."""
    if not servable(path):
        raise FileNotFoundError(str(path))
    script = ("Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; "
              "$img = [System.Drawing.Image]::FromFile($env:THUMBAPP_IMG); "
              "[System.Windows.Forms.Clipboard]::SetImage($img); $img.Dispose()")
    env = dict(os.environ, THUMBAPP_IMG=str(path.resolve()))
    subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", script], env=env, timeout=20,
                   creationflags=CREATE_NO_WINDOW, check=True, capture_output=True)
