"""Text normalization and LaTeX escaping utilities."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

# Characters that must be escaped in LaTeX body text
_LATEX_SPECIAL = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

# Common Unicode replacements for IEEE-friendly ASCII
_UNICODE_MAP = {
    "\u2013": "--",  # en-dash
    "\u2014": "---",  # em-dash
    "\u2018": "`",
    "\u2019": "'",
    "\u201c": "``",
    "\u201d": "''",
    "\u2026": "...",
    "\u00a0": " ",
    "\u2212": "-",
    # Keep × as Unicode here; rich_content / equation builder emits proper \\times in math
    "\u00d7": "\u00d7",
    "\u03b1": r"$\alpha$",
    "\u03b2": r"$\beta$",
    "\u03b3": r"$\gamma$",
}


def normalize_whitespace(text: str) -> str:
    """Collapse excessive whitespace while preserving paragraph breaks."""
    text = unicodedata.normalize("NFKC", text)
    for src, dst in _UNICODE_MAP.items():
        text = text.replace(src, dst)
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Trim trailing spaces per line
    lines = [ln.rstrip() for ln in text.split("\n")]
    # Collapse 3+ newlines to 2 (paragraph)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def escape_latex(text: str, preserve_math: bool = True) -> str:
    """
    Escape special LaTeX characters in plain text.
    If preserve_math is True, content between $...$ is left untouched.
    """
    if not text:
        return ""

    if preserve_math:
        parts: list[str] = []
        pattern = re.compile(r"(\$[^$]+\$)")
        last = 0
        for m in pattern.finditer(text):
            if m.start() > last:
                parts.append(_escape_plain(text[last : m.start()]))
            parts.append(m.group(1))
            last = m.end()
        if last < len(text):
            parts.append(_escape_plain(text[last:]))
        return "".join(parts)
    return _escape_plain(text)


def _escape_plain(text: str) -> str:
    result = []
    for ch in text:
        result.append(_LATEX_SPECIAL.get(ch, ch))
    return "".join(result)


def slugify_key(text: str, index: int = 0) -> str:
    """Generate a BibTeX-safe citation key."""
    base = re.sub(r"[^a-zA-Z0-9]", "", text.lower())[:20] or "ref"
    return f"{base}{index}"


def split_paragraphs(text: str) -> list[str]:
    """Split text into paragraphs on blank lines."""
    text = normalize_whitespace(text)
    if not text:
        return []
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def truncate_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + "..."
