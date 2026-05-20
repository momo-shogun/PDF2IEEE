"""Heuristic section detection using regex and document structure."""

from __future__ import annotations

import re
from typing import Optional

from src.formatter.document_model import (
    Author,
    ParsedDocument,
    Reference,
    Section,
    SectionType,
)
from src.utils.text_clean import normalize_whitespace

# Markdown-style heading from txt/docx pipeline
_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+)$")

# Common academic section headings (case-insensitive)
_SECTION_PATTERNS: list[tuple[re.Pattern[str], SectionType, int]] = [
    (re.compile(r"^abstract\s*$", re.I), SectionType.ABSTRACT, 1),
    (re.compile(r"^(index\s+)?terms\s*$|^keywords?\s*$", re.I), SectionType.KEYWORDS, 1),
    (re.compile(r"^introduction\s*$", re.I), SectionType.INTRODUCTION, 1),
    (re.compile(r"^literature\s+review\s*$", re.I), SectionType.LITERATURE_REVIEW, 1),
    (re.compile(r"^related\s+work\s*$", re.I), SectionType.RELATED_WORK, 1),
    (re.compile(r"^background\s*$", re.I), SectionType.LITERATURE_REVIEW, 1),
    (re.compile(r"^methodology\s*$|^methods?\s*$", re.I), SectionType.METHODOLOGY, 1),
    (re.compile(r"^experimental\s+(setup|design|evaluation)\s*$", re.I), SectionType.EXPERIMENTAL, 1),
    (re.compile(r"^results?\s*(and\s+discussion)?\s*$", re.I), SectionType.RESULTS, 1),
    (re.compile(r"^discussion\s*$", re.I), SectionType.DISCUSSION, 1),
    (re.compile(r"^conclusion(s)?\s*$", re.I), SectionType.CONCLUSION, 1),
    (re.compile(r"^references?\s*$|^bibliography\s*$", re.I), SectionType.REFERENCES, 1),
    (re.compile(r"^acknowledgm?ents?\s*$", re.I), SectionType.ACKNOWLEDGMENT, 1),
    (re.compile(r"^appendix\s", re.I), SectionType.APPENDIX, 1),
    # Numbered headings: "1. Introduction", "II. RELATED WORK"
    (re.compile(r"^(?:\d+\.|\d+\.\d+\s+|[IVXLC]+\.\s+)(introduction)\s*$", re.I), SectionType.INTRODUCTION, 1),
    (re.compile(r"^(?:\d+\.|\d+\.\d+\s+)(literature\s+review|related\s+work)\s*$", re.I), SectionType.LITERATURE_REVIEW, 1),
    (re.compile(r"^(?:\d+\.|\d+\.\d+\s+)(methodology|methods?)\s*$", re.I), SectionType.METHODOLOGY, 1),
    (re.compile(r"^(?:\d+\.|\d+\.\d+\s+)(results?)\s*$", re.I), SectionType.RESULTS, 1),
    (re.compile(r"^(?:\d+\.|\d+\.\d+\s+)(conclusion)s?\s*$", re.I), SectionType.CONCLUSION, 1),
]

# Title often first non-empty line; authors follow
_AUTHOR_LINE = re.compile(
    r"^([\w\s\.\-]+(?:,\s*[\w\s\.\-]+){0,10})(?:\s*[\|\-]\s*[\w\s\.,@]+)?$"
)
_EMAIL = re.compile(r"[\w.\-+]+@[\w.\-]+\.\w+")
_KEYWORD_LINE = re.compile(r"^(?:keywords?|index\s+terms)\s*[:\-]\s*(.+)$", re.I)
# Thesis / dissertation cover text often glued to the real title on one line after PDF reflow
_THESIS_TITLE_TAIL = re.compile(
    r"(?i)\s+submitted in partial fulfillment of\b.*"
    r"|\s+in partial fulfillment of the requirements\b.*"
    r"|\s+a thesis submitted to\b.*",
)


class SectionDetector:
    """Detect paper structure from raw text."""

    def detect_from_text(self, raw: str) -> ParsedDocument:
        raw = normalize_whitespace(raw)
        lines = raw.split("\n")
        doc = ParsedDocument(raw_text=raw)

        # Pass 1: extract title, authors, abstract block from preamble
        body_start = 0
        doc.title, body_start = self._extract_title(lines, body_start)
        doc.authors, body_start = self._extract_authors(lines, body_start)
        doc.abstract, body_start = self._extract_abstract_block(lines, body_start)
        doc.keywords, body_start = self._extract_keywords(lines, body_start)

        # Pass 2: split into sections by headings
        remaining = "\n".join(lines[body_start:])
        remaining = self._detach_references_heading(remaining)
        doc.sections = self._split_sections(remaining)
        doc.references = self._extract_references(doc.sections)
        # Keep REFERENCES in the section list; they are rendered as body text (no BibTeX header).

        doc.ensure_defaults()
        return doc

    @staticmethod
    def _strip_thesis_title_boilerplate(line: str) -> str:
        """Remove degree / submission boilerplate often concatenated with the title in PDFs."""
        line = line.strip()
        parts = _THESIS_TITLE_TAIL.split(line, maxsplit=1)
        line = parts[0].strip()
        line = re.sub(r"\s+", " ", line)
        return line.strip()

    @staticmethod
    def _detach_references_heading(text: str) -> str:
        """
        PDF extraction often glues the bibliography heading to the first citation:
        - Start of line: 'REFERENCES [1] Author...'
        - Mid-sentence: '... conclusions. REFERENCES [1] Author...'
        Split so REFERENCES becomes its own section heading.
        """
        text = re.sub(r"(?mi)^(\s*REFERENCES)\s+(?=\[)", r"\1\n", text)
        text = re.sub(r"(?mi)^(\s*BIBLIOGRAPHY)\s+(?=\[)", r"\1\n", text)
        text = re.sub(
            r"(?i)\.\s+REFERENCES\s+(?=\[)",
            ".\nREFERENCES\n",
            text,
        )
        text = re.sub(
            r"(?i)\.\s+BIBLIOGRAPHY\s+(?=\[)",
            ".\nBIBLIOGRAPHY\n",
            text,
        )
        return text

    def _extract_title(self, lines: list[str], start: int) -> tuple[str, int]:
        for i in range(start, min(start + 12, len(lines))):
            line = lines[i].strip()
            if not line or _MD_HEADING.match(line):
                continue
            line = self._strip_thesis_title_boilerplate(line)
            # Allow long titles after stripping boilerplate (thesis PDFs reflow into one line)
            if line and len(line) < 500 and not self._is_section_heading(line):
                return line, i + 1
        return "Untitled Research Paper", start

    def _extract_authors(
        self, lines: list[str], start: int
    ) -> tuple[list[Author], int]:
        authors: list[Author] = []
        i = start
        while i < min(start + 5, len(lines)):
            line = lines[i].strip()
            if not line:
                i += 1
                continue
            if self._is_section_heading(line) or line.lower().startswith("abstract"):
                break
            if _EMAIL.search(line) or "," in line or " and " in line.lower():
                names = re.split(r",|\band\b", line, flags=re.I)
                for n in names:
                    n = n.strip()
                    if n and len(n) < 80:
                        email = ""
                        em = _EMAIL.search(n)
                        if em:
                            email = em.group(0)
                            n = n.replace(email, "").strip(" ,;")
                        authors.append(Author(name=n, email=email))
                i += 1
                break
            if _AUTHOR_LINE.match(line) and len(line) < 120:
                authors.append(Author(name=line))
                i += 1
                break
            break
        return authors, i

    def _extract_abstract_block(self, lines: list[str], start: int) -> tuple[str, int]:
        for i in range(start, len(lines)):
            line = lines[i].strip()
            if re.match(r"^abstract\s*$", line, re.I):
                parts: list[str] = []
                j = i + 1
                while j < len(lines):
                    nxt = lines[j].strip()
                    if not nxt:
                        if parts:
                            break
                        j += 1
                        continue
                    if self._is_section_heading(nxt) and parts:
                        break
                    parts.append(nxt)
                    j += 1
                return " ".join(parts), j
            if re.match(r"^abstract\s*[:\-]\s*", line, re.I):
                text = re.sub(r"^abstract\s*[:\-]\s*", "", line, flags=re.I)
                return text, i + 1
        return "", start

    def _extract_keywords(self, lines: list[str], start: int) -> tuple[list[str], int]:
        for i in range(start, min(start + 30, len(lines))):
            line = lines[i].strip()
            m = _KEYWORD_LINE.match(line)
            if m:
                kws = [k.strip() for k in re.split(r"[,;]", m.group(1)) if k.strip()]
                return kws[:10], i + 1
            if re.match(r"^keywords?\s*$", line, re.I) and i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                kws = [k.strip() for k in re.split(r"[,;]", nxt) if k.strip()]
                return kws[:10], i + 2
        return [], start

    def _split_sections(self, text: str) -> list[Section]:
        if not text.strip():
            return []

        lines = text.split("\n")
        sections: list[Section] = []
        current_title: Optional[str] = None
        current_type = SectionType.GENERIC
        current_level = 1
        buffer: list[str] = []

        def flush() -> None:
            nonlocal buffer, current_title
            if current_title is None and not buffer:
                return
            body = "\n".join(buffer).strip()
            if current_title or body:
                title = current_title or "Body"
                st = current_type
                if st == SectionType.GENERIC and title:
                    st = self._classify_heading(title)
                sections.append(
                    Section(
                        title=title,
                        content=body,
                        section_type=st,
                        level=current_level,
                    )
                )
            buffer = []

        for line in lines:
            stripped = line.strip()
            md = _MD_HEADING.match(stripped)
            if md or self._is_section_heading(stripped):
                flush()
                if md:
                    current_level = len(md.group(1))
                    current_title = md.group(2).strip()
                else:
                    current_title = self._clean_heading(stripped)
                    current_level = (
                        2 if self._is_letter_subsection(stripped) else 1
                    )
                current_type = self._classify_heading(current_title)
                buffer = []
            else:
                buffer.append(line)

        flush()

        if not sections and text.strip():
            sections.append(
                Section(
                    title="Introduction",
                    content=text.strip(),
                    section_type=SectionType.INTRODUCTION,
                    level=1,
                )
            )
        return sections

    def _extract_references(self, sections: list[Section]) -> list[Reference]:
        """Parse IEEE-style [n] entries (possibly many in one PDF line)."""
        refs: list[Reference] = []
        ieee_entry = re.compile(r"^\[(\d+)\]\s*(.*)$", re.DOTALL)
        for sec in sections:
            if sec.section_type != SectionType.REFERENCES:
                continue
            blob = normalize_whitespace(sec.content).strip()
            if not blob:
                continue
            # Split before each [n] marker (one blob or reflowed paragraph)
            pieces = re.split(r"(?=\[\d+\]\s*)", blob)
            for piece in pieces:
                piece = piece.strip()
                if not piece:
                    continue
                m = ieee_entry.match(piece)
                if m:
                    num, body = m.group(1), m.group(2).strip()
                    text = body
                else:
                    num, text = str(len(refs) + 1), re.sub(
                        r"^\[\d+\]\s*",
                        "",
                        piece,
                    ).strip()
                text = re.sub(r"^\d+\.\s+", "", text).strip()
                if len(text) < 10:
                    continue
                key = f"r{num}"
                refs.append(Reference(key=key, text=text))
        return refs

    @staticmethod
    def _is_section_heading(line: str) -> bool:
        if _MD_HEADING.match(line):
            return True
        clean = SectionDetector._clean_heading(line)
        for pat, _, _ in _SECTION_PATTERNS:
            if pat.match(clean):
                return True
        # ALL CAPS short lines
        if len(line) < 60 and line.isupper() and len(line.split()) <= 8:
            return True
        if SectionDetector._is_letter_subsection(line):
            return True
        if re.match(r"^(?:[IVXLCM]{1,8})\.\s+[A-Z]", line.strip()):
            return True
        return False

    @staticmethod
    def _clean_heading(line: str) -> str:
        line = line.strip()
        line = re.sub(r"^(?:\d+\.|\d+\.\d+\s+|[IVXLCM]+\.\s+)", "", line)
        line = re.sub(r"^[A-Z]\.\s*", "", line)
        return line.strip()

    @staticmethod
    def _is_letter_subsection(line: str) -> bool:
        return bool(re.match(r"^[A-Z]\.\s+[A-Za-z]", line.strip()) and len(line.strip()) < 160)

    @staticmethod
    def _classify_heading(title: str) -> SectionType:
        clean = SectionDetector._clean_heading(title)
        for pat, stype, _ in _SECTION_PATTERNS:
            if pat.match(clean) or pat.match(title.strip()):
                return stype
        return SectionType.GENERIC
