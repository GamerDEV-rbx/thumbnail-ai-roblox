"""Roblox place reader and analyser (no Roblox Studio needed).

    from rbxl import analyze_place, read_place
    brief = analyze_place("C:/.../meujogo.rbxl", "C:/.../saida")

Command line (inside References\\tools):
    python -m rbxl <arquivo.rbxl|.rbxlx> <pasta_de_saida> [--thumbs]
"""

from .analyze import analyze_place
from .reader import Instance, Place, RbxlError, read_place

__all__ = ["analyze_place", "read_place", "Place", "Instance", "RbxlError"]
