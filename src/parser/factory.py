"""Parser factory — select parser by file extension."""

from __future__ import annotations

from pathlib import Path
from typing import Type

from src.formatter.document_model import ParsedDocument
from src.parser.base import BaseParser
from src.parser.docx_parser import DocxParser
from src.parser.pdf_parser import PdfParser
from src.parser.txt_parser import TxtParser

_PARSERS: list[Type[BaseParser]] = [DocxParser, TxtParser, PdfParser]


def get_parser(path: Path) -> BaseParser:
    """Return appropriate parser for file extension."""
    ext = path.suffix.lower()
    for cls in _PARSERS:
        parser = cls()
        if ext in parser.supported_extensions:
            return parser
    supported = ", ".join(sorted({e for c in _PARSERS for e in c.supported_extensions}))
    raise ValueError(
        f"Unsupported file type '{ext}' for {path.name}. Supported: {supported}"
    )


def parse_document(path: Path) -> ParsedDocument:
    """Parse any supported document."""
    path = path.resolve()
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    parser = get_parser(path)
    return parser.parse(path)
