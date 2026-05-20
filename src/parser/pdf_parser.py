"""PDF text extraction via pdfplumber with PyMuPDF fallback."""

from __future__ import annotations

import logging
from pathlib import Path

from src.formatter.document_model import ParsedDocument
from src.formatter.section_detector import SectionDetector
from src.parser.base import BaseParser
from src.utils.rich_content import reflow_pdf_extracted_text
from src.utils.text_clean import normalize_whitespace

logger = logging.getLogger("ieee_converter.parser.pdf")


def _suppress_pdfminer_font_bbox_warnings() -> None:
    """
    pdfminer logs a WARNING when a font descriptor has no valid FontBBox (common in real PDFs).
    Text extraction still works; raising this logger's level keeps the terminal clean.
    """
    logging.getLogger("pdfminer.pdffont").setLevel(logging.ERROR)


class PdfParser(BaseParser):
    """Extract text from PDF preserving rough layout order."""

    supported_extensions = (".pdf",)

    def __init__(self) -> None:
        self._detector = SectionDetector()

    def parse(self, path: Path) -> ParsedDocument:
        raw = self._extract_text(path)
        if not raw.strip():
            logger.warning("PDF yielded little text; OCR not included in this build.")
            raw = f"[PDF extraction produced minimal text from {path.name}]"
        # Reflow column-wrapped lines into real paragraphs (equations / algorithms / prose).
        raw = reflow_pdf_extracted_text(raw)
        raw = normalize_whitespace(raw)
        doc = self._detector.detect_from_text(raw)
        doc.source_path = str(path)
        doc.raw_text = raw
        return doc

    def _extract_text(self, path: Path) -> str:
        text = self._extract_pdfplumber(path)
        if len(text.strip()) < 100:
            fallback = self._extract_pymupdf(path)
            if len(fallback.strip()) > len(text.strip()):
                text = fallback
        return text

    @staticmethod
    def _extract_pdfplumber(path: Path) -> str:
        try:
            import pdfplumber
        except ImportError:
            return ""
        _suppress_pdfminer_font_bbox_warnings()
        parts: list[str] = []
        try:
            with pdfplumber.open(str(path)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text() or ""
                    if page_text.strip():
                        parts.append(page_text)
        except Exception as exc:
            logger.debug("pdfplumber failed: %s", exc)
        return "\n\n".join(parts)

    @staticmethod
    def _extract_pymupdf(path: Path) -> str:
        try:
            import fitz  # PyMuPDF
        except ImportError:
            return ""
        parts: list[str] = []
        try:
            with fitz.open(str(path)) as doc:
                for page in doc:
                    parts.append(page.get_text("text"))
        except Exception as exc:
            logger.debug("pymupdf failed: %s", exc)
        return "\n\n".join(parts)
