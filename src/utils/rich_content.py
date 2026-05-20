"""
Detect and convert equations, algorithms, subscripts, and PDF layout artifacts
into IEEE-style LaTeX.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from enum import Enum

from src.utils.text_clean import escape_latex, split_paragraphs


class BlockKind(str, Enum):
    """Structured block in section body."""

    PARAGRAPH = "paragraph"
    EQUATION = "equation"
    ALGORITHM = "algorithm"


@dataclass
class ContentBlock:
    """One segment (paragraph, display equation, or algorithm)."""

    kind: BlockKind
    text: str = ""
    latex: str = ""
    caption: str = ""
    lines: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# PDF reflow: join broken lines into paragraphs while keeping "hard" lines
# ---------------------------------------------------------------------------

_ROMAN_HEADING = re.compile(
    r"^(?:[IVXLCM]{1,8})\.\s+[A-Z][A-Z\s\-/,\.&'()]+(?:\s+[A-Z][a-z]+)*\s*$"
)
_LETTER_SUBSECTION = re.compile(r"^[A-Z]\.\s+[A-Za-z].+")
# Only bullets here — do NOT treat "8. Step" as a new paragraph (algorithms)
_BULLET_ONLY = re.compile(r"^(?:•|\u2022)\s+")
_ALGO_LINE = re.compile(r"^(?:Input|Output|Algorithm)\b", re.I)
_ALGO_HEAD = re.compile(r"^Algorithm\s+\d+\b", re.I)


def _is_hard_line_break(line: str) -> bool:
    """Line should start a new paragraph/block when reflowing PDF text."""
    s = line.strip()
    if not s:
        return True
    if _ALGO_LINE.search(s):
        return True
    if _ALGO_HEAD.match(s):
        return True
    if _LETTER_SUBSECTION.match(s) and len(s) < 200:
        return True
    if _ROMAN_HEADING.match(s) and len(s) < 120:
        return True
    if _BULLET_ONLY.match(s):
        return True
    if s.isupper() and 5 <= len(s) <= 100 and " " in s:
        return True
    if s.startswith("#"):
        return True
    if len(s) < 90 and "=" in s and _looks_like_equation_line(s):
        return True
    return False


def reflow_pdf_extracted_text(text: str) -> str:
    """
    Join soft line breaks in pdfplumber/PyMuPDF output into real paragraphs.

    Without this, body text is one long line per column row with single \\n,
    so split_paragraphs() never fires and equations/algorithms are lost in a blob.
    """
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    buf: list[str] = []

    def flush_buf() -> None:
        nonlocal buf
        if buf:
            out.append(" ".join(buf))
            buf = []

    for raw in lines:
        line = raw.strip()
        if not line:
            flush_buf()
            continue
        if _is_hard_line_break(line):
            flush_buf()
            out.append(line)
        else:
            buf.append(line)
    flush_buf()
    return "\n\n".join(p for p in out if p)


# ---------------------------------------------------------------------------
# Word spacing artifacts ("DeepfakeD etection", CamelCase glues)
# ---------------------------------------------------------------------------


def fix_pdf_word_spacing_artifacts(text: str) -> str:
    """Repair common PDF extraction joins."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"\b([A-Z])\s+([a-z]{3,})\b", r"\1\2", text)
    text = re.sub(r" {2,}", " ", text)
    return text


# ---------------------------------------------------------------------------
# Unicode math hints → LaTeX-friendly (before equation / subscript wrapping)
# ---------------------------------------------------------------------------


def normalize_unicode_math_symbols(text: str) -> str:
    """Normalize Unicode operators and subscript digits for later TeX."""
    reps = {
        "×": " × ",
        "·": " · ",
        "−": "-",
        "–": "-",
        "—": "-",
        "∈": " \\in ",
        "≤": " \\leq ",
        "≥": " \\geq ",
        "≠": " \\neq ",
        "→": " \\rightarrow ",
    }
    for k, v in reps.items():
        text = text.replace(k, v)
    digit_sub = dict(zip("₀₁₂₃₄₅₆₇₈₉", "0123456789"))

    def _sub_digits(m: re.Match[str]) -> str:
        base, subs = m.group(1), m.group(2)
        digits = "".join(digit_sub[c] for c in subs)
        return f"{base}_{digits}"

    text = re.sub(r"([A-Za-z])([₀₁₂₃₄₅₆₇₈₉]+)", _sub_digits, text)
    return text


# ---------------------------------------------------------------------------


def _looks_like_equation_line(line: str) -> bool:
    """Heuristic: display-math line (not a numbered prose step)."""
    s = line.strip()
    if re.match(r"^\d+\.\s+", s):
        return False
    if "=" not in s or len(s) > 320:
        return False
    wordy = len(
        re.findall(
            r"\b(?:the|and|for|with|that|from|are|was|were|this|they)\b", s, re.I
        )
    )
    if wordy >= 4:
        return False
    if re.search(r"[×∈·*/^|]|S_[a-z]|\\in|\\times|\bw_\d", s):
        return True
    if re.search(r"\b[A-Za-z]_[a-z][a-z0-9]*\b", s) and s.count("=") <= 3:
        return True
    return False


def _prepare_equation_latex(line: str) -> str:
    """One equation line → amsmath equation environment."""
    s = normalize_unicode_math_symbols(line.strip())
    s = fix_pdf_word_spacing_artifacts(s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\bAI\s*-\s*X\b", r"\\text{AI-X}", s, flags=re.I)

    def _sub_fn(m: re.Match[str]) -> str:
        base, sub = m.group(1), m.group(2)
        return f"\\text{{{base}}}_{{\\text{{{sub}}}}}"

    s = re.sub(r"\b([A-Za-z])_([a-z][a-z0-9]*)\b", _sub_fn, s)
    s = re.sub(r"\bw_(\d)\b", r"w_{\1}", s)
    s = re.sub(r"\s+x\s+", r" \\times ", s, flags=re.I)
    s = s.replace("×", r" \times ").replace("\u00d7", r" \times ")
    # Plain w1, w2 from PDF (no unicode subscript)
    s = re.sub(r"\bw(\d+)\b", r"w_{\1}", s)
    s = re.sub(r"\$\s*\\times\s*\$", r"\\times", s)
    return "\\begin{equation}\n" + s.strip() + "\n\\end{equation}\n"


_ALGO_CAPTION = re.compile(r"^(Algorithm\s+\d+)\s*(.*)$", re.I)


def _split_into_blocks_from_lines(lines: list[str]) -> list[ContentBlock]:
    """Split non-empty lines inside one merged paragraph into blocks."""
    blocks: list[ContentBlock] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if _looks_like_equation_line(line):
            blocks.append(ContentBlock(kind=BlockKind.EQUATION, latex=_prepare_equation_latex(line)))
            i += 1
            continue

        algo_entry = _ALGO_HEAD.match(line) or (
            _ALGO_CAPTION.match(line)
            and i + 1 < len(lines)
            and re.match(r"^(?:Input|Output):", lines[i + 1].strip(), re.I)
        )
        if algo_entry:
            m = _ALGO_CAPTION.match(line)
            if m:
                cap = m.group(1).strip()
                if m.group(2).strip():
                    cap = f"{cap} — {m.group(2).strip()}"
            else:
                cap = line.strip()
            i += 1
            algo_lines: list[str] = []
            while i < len(lines):
                ln = lines[i]
                if _looks_like_equation_line(ln):
                    break
                if _ROMAN_HEADING.match(ln.strip()):
                    break
                if _LETTER_SUBSECTION.match(ln) and not re.match(
                    r"^(?:Input|Output|\d+\.)", ln.strip(), re.I
                ):
                    break
                if (
                    len(algo_lines) >= 2
                    and re.match(r"^[A-Z][a-z].+\.$", ln.strip())
                    and not re.match(
                        r"^(?:If|When|Let|Set|Return|Compute|Pass)\b", ln.strip()
                    )
                ):
                    break
                algo_lines.append(ln)
                i += 1
            if algo_lines:
                blocks.append(
                    ContentBlock(
                        kind=BlockKind.ALGORITHM,
                        caption=cap or "Algorithm",
                        lines=algo_lines,
                    )
                )
            continue

        prose: list[str] = [line]
        i += 1
        while i < len(lines):
            ln = lines[i]
            if _looks_like_equation_line(ln) or _ALGO_HEAD.match(ln) or (
                _ALGO_CAPTION.match(ln) and i + 1 < len(lines) and _ALGO_LINE.match(lines[i + 1])
            ):
                break
            if _ALGO_LINE.match(ln):
                break
            prose.append(ln)
            i += 1
        merged = " ".join(prose)
        merged = fix_pdf_word_spacing_artifacts(merged)
        merged = wrap_subscripts_for_latex(merged)
        blocks.append(ContentBlock(kind=BlockKind.PARAGRAPH, text=merged))
    return blocks


def wrap_subscripts_for_latex(text: str) -> str:
    """Turn S_sig into inline math so underscores are legal."""

    def replace_plain(part: str) -> str:

        def _sub(m: re.Match[str]) -> str:
            return "$\\text{" + m.group(1) + "}_{\\text{" + m.group(2) + "}}$"

        return re.sub(r"\b([A-Za-z]{1,6})_([a-z][a-z0-9]{0,8})\b", _sub, part)

    parts = re.split(r"(\$[^$]+\$)", text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            out.append(replace_plain(part))
    return "".join(out)


def _merge_algorithm_paragraphs(paras: list[str]) -> list[str]:
    """
    Join 'Algorithm …' + 'Input:' + 'Output:' + numbered steps split across paragraphs.
    """
    merged: list[str] = []
    i = 0
    while i < len(paras):
        p = paras[i].strip()
        has_input_next = i + 1 < len(paras) and re.match(
            r"^Input:", paras[i + 1].strip(), re.I
        )
        if has_input_next and (_ALGO_HEAD.match(p) or _ALGO_CAPTION.match(p)):
            chunk = [paras[i], paras[i + 1]]
            j = i + 2
            while j < len(paras):
                t = paras[j].strip()
                if re.match(r"^(?:Input|Output):", t, re.I):
                    chunk.append(paras[j])
                    j += 1
                    continue
                if re.match(r"^\d+\.\s+", t):
                    chunk.append(paras[j])
                    j += 1
                    continue
                if re.match(
                    r"^(?:If|When|Let|Set|Return|Compute|Pass)\b",
                    t,
                ):
                    chunk.append(paras[j])
                    j += 1
                    continue
                break
            merged.append("\n".join(chunk))
            i = j
            continue
        merged.append(paras[i])
        i += 1
    return merged


def segment_content_blocks(section_text: str) -> list[ContentBlock]:
    """Split section body into renderable blocks."""
    text = fix_pdf_word_spacing_artifacts(section_text)
    text = normalize_unicode_math_symbols(text)
    paras = split_paragraphs(text)
    paras = _merge_algorithm_paragraphs(paras)

    all_blocks: list[ContentBlock] = []
    for para in paras:
        lines = [ln.strip() for ln in para.split("\n") if ln.strip()]
        if not lines:
            continue
        all_blocks.extend(_split_into_blocks_from_lines(lines))
    return _merge_adjacent_paragraphs(all_blocks)


def _merge_adjacent_paragraphs(blocks: list[ContentBlock]) -> list[ContentBlock]:
    if not blocks:
        return []
    merged: list[ContentBlock] = []
    for b in blocks:
        if b.kind == BlockKind.PARAGRAPH and merged and merged[-1].kind == BlockKind.PARAGRAPH:
            merged[-1].text = merged[-1].text.rstrip() + " " + b.text.lstrip()
        else:
            merged.append(b)
    return merged


def _escape_algo_fragment(text: str) -> str:
    """Escape for \\STATE; preserve \\in for set membership."""
    ph = "@@@IN@@@"
    ph_times = "@@@TIM@@@"
    t = unicodedata.normalize("NFKC", wrap_subscripts_for_latex(text))
    t = re.sub(r"[×\u00d7]", ph_times, t)
    t = re.sub(r"[∈∊⋹]|\\in\b", ph, t)
    t = escape_latex(t)
    return t.replace(ph, r"$\in$").replace(ph_times, r"$\times$")


def _expand_numbered_steps(line: str) -> list[str]:
    """Turn '8. a. 9. b' and trailing prose after the last step into separate lines."""
    line = line.strip()
    if not line:
        return []
    pieces = re.split(r"(?<=[\.\]])\s+(?=\d+\.\s+)", line)
    result: list[str] = []
    for p in pieces:
        result.extend(_split_prose_after_numbered_step(p))
    return [r for r in result if r]


def _split_prose_after_numbered_step(chunk: str) -> list[str]:
    chunk = chunk.strip()
    if not chunk:
        return []
    m = re.search(
        r"\.\s+(For |When |The results|This |Additionally |However )",
        chunk,
    )
    if m and re.match(r"^\d+\.", chunk):
        head = chunk[: m.start() + 1].strip()
        tail = chunk[m.start() + 2 :].strip()
        return [head, tail] if tail else [head]
    return [chunk]


def algorithm_block_to_latex(block: ContentBlock) -> str:
    """algorithmic package (compatible with IEEEtran + algorithmic)."""
    cap = escape_latex(block.caption) if block.caption else "Algorithm"
    lines_out: list[str] = [
        f"\\noindent\\textbf{{{cap}}}\\\\",
        r"\begin{algorithmic}[1]",
    ]
    expanded_lines: list[str] = []
    for ln in block.lines:
        expanded_lines.extend(_expand_numbered_steps(ln))

    for ln in expanded_lines:
        body = ln.strip()
        if body.lower().startswith("input:"):
            rest = _escape_algo_fragment(body.split(":", 1)[1].strip())
            lines_out.append(f"\\STATE \\textbf{{Input:}} {rest}")
        elif body.lower().startswith("output:"):
            rest = _escape_algo_fragment(body.split(":", 1)[1].strip())
            lines_out.append(f"\\STATE \\textbf{{Output:}} {rest}")
        else:
            lines_out.append(f"\\STATE {_escape_algo_fragment(body)}")
    lines_out.append(r"\end{algorithmic}")
    return "\n".join(lines_out) + "\n"


def blocks_to_template_dicts(blocks: list[ContentBlock]) -> list[dict[str, str]]:
    """Serialise for Jinja (equation/algorithm raw LaTeX is marked safe)."""
    out: list[dict[str, str]] = []
    for b in blocks:
        if b.kind == BlockKind.PARAGRAPH:
            out.append({"kind": "paragraph", "text": escape_latex(b.text)})
        elif b.kind == BlockKind.EQUATION:
            out.append({"kind": "equation", "latex": b.latex})
        elif b.kind == BlockKind.ALGORITHM:
            out.append({"kind": "algorithm", "latex": algorithm_block_to_latex(b)})
    return out
