"""Document parsers for DOCX, TXT, and PDF."""

from src.parser.factory import parse_document
from src.parser.base import BaseParser

__all__ = ["parse_document", "BaseParser"]
