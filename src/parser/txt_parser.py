"""Plain text file parser."""

from __future__ import annotations

from pathlib import Path

from src.formatter.document_model import ParsedDocument
from src.formatter.section_detector import SectionDetector
from src.parser.base import BaseParser
from src.utils.text_clean import normalize_whitespace


class TxtParser(BaseParser):
    """Parse .txt files with heuristic section detection."""

    supported_extensions = (".txt", ".text", ".md")

    def __init__(self) -> None:
        self._detector = SectionDetector()

    def parse(self, path: Path) -> ParsedDocument:
        raw = path.read_text(encoding="utf-8", errors="replace")
        raw = normalize_whitespace(raw)
        doc = self._detector.detect_from_text(raw)
        doc.source_path = str(path)
        doc.raw_text = raw
        return doc
