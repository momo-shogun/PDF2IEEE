"""Microsoft Word DOCX parser using python-docx."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterator

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.text.paragraph import Paragraph

from src.formatter.document_model import ParsedDocument
from src.formatter.section_detector import SectionDetector
from src.parser.base import BaseParser
from src.utils.text_clean import normalize_whitespace

logger = logging.getLogger("ieee_converter.parser.docx")


class DocxParser(BaseParser):
    """Parse .docx with heading style awareness."""

    supported_extensions = (".docx",)

    def __init__(self) -> None:
        self._detector = SectionDetector()

    def parse(self, path: Path) -> ParsedDocument:
        document = Document(str(path))
        lines: list[str] = []
        structured_blocks: list[tuple[str, int]] = []  # (text, heading_level 0=body)

        for para in document.paragraphs:
            text = para.text.strip()
            if not text:
                lines.append("")
                continue
            level = self._heading_level(para)
            if level > 0:
                prefix = "#" * level + " "
                lines.append(f"{prefix}{text}")
                structured_blocks.append((text, level))
            else:
                lines.append(text)
                structured_blocks.append((text, 0))

        # Tables as plain text blocks
        for table in document.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                row_text = " | ".join(c for c in cells if c)
                if row_text:
                    lines.append(row_text)

        raw = normalize_whitespace("\n".join(lines))
        doc = self._detector.detect_from_text(raw)

        # Prefer first large centered/bold paragraph as title if missing
        if doc.title == "Untitled Research Paper":
            title = self._guess_title(document)
            if title:
                doc.title = title

        doc.source_path = str(path)
        doc.raw_text = raw
        return doc

    @staticmethod
    def _heading_level(para: Paragraph) -> int:
        style_name = (para.style.name or "").lower()
        if style_name.startswith("heading"):
            try:
                return int(style_name.replace("heading", "").strip() or "1")
            except ValueError:
                return 1
        if style_name in ("title", "subtitle"):
            return 1 if style_name == "title" else 2
        # Outline level via XML
        pPr = para._p.pPr  # noqa: SLF001
        if pPr is not None and pPr.outlineLvl is not None:
            return int(pPr.outlineLvl.val) + 1
        return 0

    @staticmethod
    def _guess_title(document: Document) -> str:
        for para in document.paragraphs[:5]:
            text = para.text.strip()
            if not text or len(text) > 200:
                continue
            if para.style and para.style.name and "title" in para.style.name.lower():
                return text
            if para.runs and all(r.bold for r in para.runs if r.text.strip()):
                return text
            if para.alignment == WD_PARAGRAPH_ALIGNMENT.CENTER:
                return text
        first = next((p.text.strip() for p in document.paragraphs if p.text.strip()), "")
        return first[:200] if first else ""
