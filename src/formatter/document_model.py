"""Structured document model for IEEE paper generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SectionType(str, Enum):
    """Canonical section types detected from source documents."""

    TITLE = "title"
    AUTHORS = "authors"
    ABSTRACT = "abstract"
    KEYWORDS = "keywords"
    INTRODUCTION = "introduction"
    LITERATURE_REVIEW = "literature_review"
    RELATED_WORK = "related_work"
    METHODOLOGY = "methodology"
    METHODS = "methods"
    EXPERIMENTAL = "experimental"
    RESULTS = "results"
    DISCUSSION = "discussion"
    CONCLUSION = "conclusion"
    REFERENCES = "references"
    ACKNOWLEDGMENT = "acknowledgment"
    APPENDIX = "appendix"
    GENERIC = "generic"


@dataclass
class Author:
    """Paper author with optional affiliation."""

    name: str
    affiliation: str = ""
    email: str = ""

    def display(self) -> str:
        if self.affiliation:
            return f"{self.name}, {self.affiliation}"
        return self.name


@dataclass
class Section:
    """A document section with heading level and body text."""

    title: str
    content: str
    section_type: SectionType = SectionType.GENERIC
    level: int = 1  # 1 = section, 2 = subsection, 3 = subsubsection

    @property
    def is_numbered(self) -> bool:
        return self.section_type not in (
            SectionType.ABSTRACT,
            SectionType.KEYWORDS,
            SectionType.REFERENCES,
            SectionType.ACKNOWLEDGMENT,
        )


@dataclass
class Reference:
    """Bibliography entry (parsed or generated)."""

    key: str
    text: str
    authors: str = ""
    title: str = ""
    year: str = ""
    venue: str = ""


@dataclass
class ParsedDocument:
    """Full parsed document ready for IEEE formatting."""

    title: str = "Untitled Research Paper"
    authors: list[Author] = field(default_factory=list)
    abstract: str = ""
    keywords: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    references: list[Reference] = field(default_factory=list)
    source_path: Optional[str] = None
    raw_text: str = ""

    def ensure_defaults(self) -> None:
        """Fill missing mandatory fields with sensible defaults."""
        if not self.authors:
            self.authors = [Author(name="Anonymous Author")]
        if not self.abstract and self.sections:
            first = self.sections[0]
            if first.section_type == SectionType.INTRODUCTION:
                preview = first.content[:500].strip()
                self.abstract = preview + ("..." if len(first.content) > 500 else "")
        if not self.keywords:
            self.keywords = ["research", "analysis", "methodology"]
        if not any(s.section_type == SectionType.INTRODUCTION for s in self.sections):
            body = self._fallback_body()
            if body:
                self.sections.insert(
                    0,
                    Section(
                        title="Introduction",
                        content=body,
                        section_type=SectionType.INTRODUCTION,
                        level=1,
                    ),
                )

    def _fallback_body(self) -> str:
        if self.raw_text:
            return self.raw_text[:3000].strip()
        return ""
