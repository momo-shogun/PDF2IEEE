"""Abstract base parser interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from src.formatter.document_model import ParsedDocument


class BaseParser(ABC):
    """Parse a source file into a ParsedDocument."""

    supported_extensions: tuple[str, ...] = ()

    @abstractmethod
    def parse(self, path: Path) -> ParsedDocument:
        """Extract structured content from path."""

    def can_parse(self, path: Path) -> bool:
        return path.suffix.lower() in self.supported_extensions
