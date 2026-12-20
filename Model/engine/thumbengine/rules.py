"""Reads the owner's CTR rules from References/rules/*.md|*.txt on every run.

The folder belongs to the References agent and may be missing or empty; that is
not an error. Files are mapped to modes by name:

- names containing "thumb" apply only to thumbnails;
- names containing "icon" or "icone" apply only to icons;
- everything else (ctr_alto, ctr_baixo, avoid_ai_look, ...) applies to both.

The References format (see References/rules/ctr_alto.md) is parsed into:

- rules: `**A1. Title**` blocks with optional `- Teste: ...` and
  ``- Prompt: `english snippet` `` lines. Snippets are a library, not orders:
  prompt_template.json picks which rule ids the template caption uses
  ("rule_snippets"); the LLM caption writer reads the full texts.
- genre rows: table rows whose last cell holds a backtick prompt.
- checklist: `- [ ] ...` lines, used by the review pass of the brain.
"""

from __future__ import annotations

import fnmatch
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

RULE_EXTENSIONS = (".md", ".txt")
_RULE_START = re.compile(r"^\s*\*\*\s*([A-Z]{1,3}\d{1,3})\s*[.)]\s*(.+?)\s*\*\*")
_PROMPT_LINE = re.compile(r"^\s*[-*]?\s*prompt\s*:\s*`([^`]+)`", re.IGNORECASE)
_TEST_LINE = re.compile(r"^\s*[-*]?\s*teste?\s*:\s*(.+)$", re.IGNORECASE)
_HEADING = re.compile(r"^\s*#{1,6}\s")
_TABLE_PROMPT = re.compile(r"^\s*\|\s*([^|]+?)\s*\|.*`([^`]+)`[^|]*\|\s*$")
_CHECK = re.compile(r"^\s*[-*]\s*\[\s?\]\s*(.+)$")
_PLACEHOLDER = re.compile(r"<([^<>]{1,60})>")


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


@dataclass
class Rule:
    id: str
    title: str
    file: str
    prompt: str | None = None
    test: str | None = None


@dataclass
class GenreRow:
    label: str
    prompt: str
    file: str


@dataclass
class RuleFile:
    name: str
    path: Path
    text: str
    scope: str  # "both" | "thumbnail" | "icon"


@dataclass
class RuleSet:
    files: list[RuleFile] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    genre_rows: list[GenreRow] = field(default_factory=list)
    checklist: list[str] = field(default_factory=list)
    missing_dir: bool = False

    @property
    def names(self) -> list[str]:
        return [f.name for f in self.files]

    def by_patterns(self, patterns: list[str]) -> list[Rule]:
        """Rules whose id matches any pattern (fnmatch, e.g. "A1", "AI*"), in pattern order."""
        out: list[Rule] = []
        seen: set[str] = set()
        for pat in patterns:
            for r in self.rules:
                if r.id not in seen and fnmatch.fnmatchcase(r.id, pat):
                    out.append(r)
                    seen.add(r.id)
        return out

    def file_text(self, name_contains: str) -> str:
        for f in self.files:
            if name_contains in fold(f.name):
                return f.text
        return ""

    def excerpt(self, max_chars: int, prefer: tuple[str, ...] = ()) -> str:
        """Rule texts for an LLM, trimmed to a budget. Files whose name contains a
        `prefer` word come first and get a larger share."""
        if not self.files or max_chars <= 0:
            return ""
        files = sorted(self.files, key=lambda f: 0 if any(p in fold(f.name) for p in prefer) else 1)
        per_file = max(400, max_chars // max(1, len(files)))
        parts = []
        for f in files:
            body = _compact(f.text)
            if len(body) > per_file:
                body = body[:per_file].rsplit(" ", 1)[0] + " [...]"
            parts.append(f"[{f.name}]\n{body}")
        return "\n\n".join(parts)[:max_chars]


def _compact(text: str) -> str:
    out: list[str] = []
    blank = False
    for ln in (line.rstrip() for line in text.splitlines()):
        if not ln.strip():
            if not blank and out:
                out.append("")
            blank = True
            continue
        blank = False
        out.append(ln)
    return "\n".join(out).strip()


def _scope_for(name: str) -> str:
    folded = fold(name)
    if "thumb" in folded:
        return "thumbnail"
    if "icon" in folded:
        return "icon"
    return "both"


def parse_rule_text(text: str, file_name: str) -> tuple[list[Rule], list[GenreRow], list[str]]:
    rules: list[Rule] = []
    rows: list[GenreRow] = []
    checks: list[str] = []
    current: Rule | None = None
    for line in text.splitlines():
        m = _RULE_START.match(line)
        if m:
            current = Rule(id=m.group(1), title=m.group(2).strip().rstrip("."), file=file_name)
            rules.append(current)
            continue
        if _HEADING.match(line):
            current = None
        m = _TABLE_PROMPT.match(line)
        if m and not set(m.group(1).strip()) <= set("-: "):
            rows.append(GenreRow(label=m.group(1).strip(), prompt=m.group(2).strip(), file=file_name))
            continue
        m = _CHECK.match(line)
        if m:
            checks.append(m.group(1).strip())
            continue
        if current is not None:
            m = _PROMPT_LINE.match(line)
            if m and current.prompt is None:
                current.prompt = m.group(1).strip()
                continue
            m = _TEST_LINE.match(line)
            if m and current.test is None:
                current.test = m.group(1).strip()
    return rules, rows, checks


def fill_placeholders(snippet: str, values: dict[str, str]) -> str | None:
    """Replace <placeholders> using `values` (keys are folded keywords). None if one stays unknown."""

    def repl(m: re.Match) -> str:
        key = fold(m.group(1))
        for k, v in values.items():
            if v and k in key:
                return v
        raise KeyError(key)

    try:
        return _PLACEHOLDER.sub(repl, snippet)
    except KeyError:
        return None


def load_rules(rules_dir: Path | None, mode: str) -> RuleSet:
    rs = RuleSet()
    if rules_dir is None or not rules_dir.is_dir():
        rs.missing_dir = True
        return rs
    for path in sorted(rules_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in RULE_EXTENSIONS:
            continue
        if path.name.lower().startswith("readme"):
            continue
        scope = _scope_for(path.stem)
        if scope != "both" and scope != mode:
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if not text.strip():
            continue
        rs.files.append(RuleFile(name=path.name, path=path, text=text, scope=scope))
        rules, rows, checks = parse_rule_text(text, path.name)
        rs.rules.extend(rules)
        rs.genre_rows.extend(rows)
        rs.checklist.extend(checks)
    return rs
