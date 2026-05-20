"""Apply IEEE conference paper formatting rules to parsed documents."""

from __future__ import annotations

import logging
import re

from src.formatter.document_model import (
    ParsedDocument,
    Section,
    SectionType,
)
from src.utils.rich_content import fix_pdf_word_spacing_artifacts, normalize_unicode_math_symbols
from src.utils.text_clean import escape_latex, normalize_whitespace, truncate_words

logger = logging.getLogger("ieee_converter.formatter")

# IEEE section ordering preference
_SECTION_ORDER = [
    SectionType.INTRODUCTION,
    SectionType.LITERATURE_REVIEW,
    SectionType.RELATED_WORK,
    SectionType.METHODOLOGY,
    SectionType.METHODS,
    SectionType.EXPERIMENTAL,
    SectionType.RESULTS,
    SectionType.DISCUSSION,
    SectionType.CONCLUSION,
    SectionType.ACKNOWLEDGMENT,
    SectionType.APPENDIX,
    SectionType.GENERIC,
    SectionType.REFERENCES,
]


class IEEEFormatter:
    """Normalize document for IEEEtran LaTeX output."""

    def __init__(self, abstract_max_words: int = 250) -> None:
        self.abstract_max_words = abstract_max_words

    def format(self, doc: ParsedDocument) -> ParsedDocument:
        """Return a copy-like mutation with IEEE-ready fields."""
        doc.title = self._format_title(doc.title)
        doc.abstract = self._format_abstract(doc.abstract)
        doc.keywords = self._format_keywords(doc.keywords)
        doc.sections = self._order_and_clean_sections(doc.sections)
        return doc

    def _format_title(self, title: str) -> str:
        title = normalize_whitespace(title)
        # Title case for short words handled lightly
        return title.strip() or "Untitled Research Paper"

    def _format_abstract(self, abstract: str) -> str:
        abstract = normalize_whitespace(abstract)
        abstract = re.sub(r"^(abstract[:\s]*)+", "", abstract, flags=re.I)
        return truncate_words(abstract, self.abstract_max_words)

    def _format_keywords(self, keywords: list[str]) -> list[str]:
        cleaned = []
        for kw in keywords:
            kw = kw.strip().lower() if len(kw) > 3 else kw.strip()
            if kw and kw not in cleaned:
                cleaned.append(kw)
        return cleaned[:10]

    def _order_and_clean_sections(self, sections: list[Section]) -> list[Section]:
        def sort_key(s: Section) -> tuple[int, int]:
            try:
                idx = _SECTION_ORDER.index(s.section_type)
            except ValueError:
                idx = len(_SECTION_ORDER)
            return (idx, 0)

        ordered = sorted(sections, key=sort_key)
        result: list[Section] = []
        seen_types: set[SectionType] = set()

        for sec in ordered:
            # Skip duplicate abstract/keywords in body
            if sec.section_type in (SectionType.ABSTRACT, SectionType.KEYWORDS):
                continue
            title = self._canonical_title(sec)
            content = self._clean_section_content(sec.content)
            if not content and sec.section_type == SectionType.GENERIC:
                continue
            st = sec.section_type
            if st != SectionType.GENERIC and st in seen_types and st != SectionType.GENERIC:
                # Allow multiple generic; merge duplicate typed sections
                for existing in result:
                    if existing.section_type == st:
                        existing.content += "\n\n" + content
                        break
                else:
                    result.append(
                        Section(title=title, content=content, section_type=st, level=sec.level)
                    )
                continue
            seen_types.add(st)
            result.append(
                Section(title=title, content=content, section_type=st, level=sec.level)
            )
        return result

    @staticmethod
    def _canonical_title(sec: Section) -> str:
        mapping = {
            SectionType.INTRODUCTION: "Introduction",
            SectionType.LITERATURE_REVIEW: "Literature Review",
            SectionType.RELATED_WORK: "Related Work",
            SectionType.METHODOLOGY: "Methodology",
            SectionType.METHODS: "Methodology",
            SectionType.EXPERIMENTAL: "Experimental Setup",
            SectionType.RESULTS: "Results",
            SectionType.DISCUSSION: "Discussion",
            SectionType.CONCLUSION: "Conclusion",
            SectionType.ACKNOWLEDGMENT: "Acknowledgment",
            # Render citation list without a \\section title (avoids empty IEEE \\bibliography header).
            SectionType.REFERENCES: "",
        }
        t = mapping.get(sec.section_type, sec.title.strip())
        return fix_pdf_word_spacing_artifacts(t)

    @staticmethod
    def _clean_section_content(content: str) -> str:
        content = normalize_whitespace(content)
        content = fix_pdf_word_spacing_artifacts(content)
        content = normalize_unicode_math_symbols(content)
        # Normalize figure/table references for LaTeX
        content = re.sub(r"\bFig\.\s*(\d+)", r"Fig.~\1", content)
        content = re.sub(r"\bTable\.\s*(\d+)", r"Table~\1", content)
        content = re.sub(r"\bEq\.\s*\((\d+)\)", r"(\1)", content)
        return content

    @staticmethod
    def latex_escape_document(doc: ParsedDocument) -> ParsedDocument:
        """Escape LaTeX special chars in all text fields (in-place)."""
        doc.title = escape_latex(doc.title)
        doc.abstract = escape_latex(doc.abstract)
        doc.keywords = [escape_latex(k) for k in doc.keywords]
        for author in doc.authors:
            author.name = escape_latex(author.name)
            author.affiliation = escape_latex(author.affiliation)
        for sec in doc.sections:
            sec.title = escape_latex(sec.title)
            sec.content = escape_latex(sec.content)
        for ref in doc.references:
            ref.text = escape_latex(ref.text)
        return doc
