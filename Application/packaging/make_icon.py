"""Gera packaging/icon.ico e icon.png a partir da marca (retângulo 16:9 + quadrado argila)."""
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent


def mark(size: int) -> Image.Image:
    s = size / 24
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=int(5 * s), fill="#1A1917")
    w = max(1, round(1.6 * s))
    d.rounded_rectangle([3.5 * s, 5.5 * s, 21 * s, 15.5 * s], radius=2.2 * s, outline="#ECEAE4", width=w)
    d.rounded_rectangle([2.6 * s, 10.6 * s, 11.6 * s, 19.6 * s], radius=2.2 * s, fill="#D97757", outline="#1A1917", width=w)
    return im


if __name__ == "__main__":
    big = mark(256)
    big.save(HERE / "icon.png")
    big.save(HERE / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok", HERE / "icon.ico")
