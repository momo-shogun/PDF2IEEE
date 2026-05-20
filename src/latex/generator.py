"""Generate main.tex and references.bib from Jinja2 templates."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape

from src.formatter.document_model import ParsedDocument, SectionType
from src.utils.config import AppConfig
from src.utils.rich_content import blocks_to_template_dicts, segment_content_blocks
from src.utils.text_clean import escape_latex

logger = logging.getLogger("ieee_converter.latex")


class LatexGenerator:
    """Render IEEEtran LaTeX sources."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        template_dir = config.templates_dir
        if not template_dir.exists():
            raise FileNotFoundError(f"Templates directory not found: {template_dir}")
        self._env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(default=False),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def generate(
        self,
        doc: ParsedDocument,
        build_dir: Path,
        stem: str = "main",
    ) -> tuple[Path, Path]:
        """
        Write main.tex and references.bib to build_dir.
        Returns (main_tex_path, bib_path).
        """
        build_dir.mkdir(parents=True, exist_ok=True)

        # Escape for LaTeX unless already done
        ctx = self._build_context(doc)

        main_tpl = self._env.get_template("ieee_main.tex.j2")
        bib_tpl = self._env.get_template("references.bib.j2")

        main_tex = build_dir / f"{stem}.tex"
        bib_path = build_dir / "references.bib"

        main_tex.write_text(main_tpl.render(**ctx), encoding="utf-8")
        bib_path.write_text(bib_tpl.render(**ctx), encoding="utf-8")

        logger.info("Wrote %s and %s", main_tex, bib_path)
        return main_tex, bib_path

    def _build_context(self, doc: ParsedDocument) -> dict:
        class_opts = ",".join(self.config.class_options)
        authors_latex = self._format_authors(doc)
        keywords_str = ", ".join(doc.keywords)
        sections = []
        for sec in doc.sections:
            if sec.section_type in (SectionType.ABSTRACT, SectionType.KEYWORDS):
                continue
            blocks = segment_content_blocks(sec.content)
            sections.append(
                {
                    "title": escape_latex(sec.title),
                    "content_blocks": blocks_to_template_dicts(blocks),
                    "level": sec.level,
                    "section_type": sec.section_type.value,
                    "unnumbered": sec.section_type
                    in (SectionType.ACKNOWLEDGMENT, SectionType.APPENDIX),
                    "omit_section_heading": sec.section_type == SectionType.REFERENCES,
                }
            )

        references = [
            {
                "key": r.key,
                "text": escape_latex(r.text),
                "note_json": json.dumps(r.text),
            }
            for r in doc.references
        ]

        doc_class = self.config.document_class
        documentclass_declaration = f"\\documentclass[{class_opts}]{{{doc_class}}}"

        return {
            "document_class": doc_class,
            "class_options": class_opts,
            "documentclass_declaration": documentclass_declaration,
            "title": escape_latex(doc.title),
            "authors_latex": authors_latex,
            "abstract": escape_latex(doc.abstract),
            "keywords": escape_latex(keywords_str),
            "sections": sections,
            "references": references,
        }

    @staticmethod
    def _format_authors(doc: ParsedDocument) -> str:
        """Build IEEEauthorblockN markup."""
        if not doc.authors:
            return r"\IEEEauthorblockN{Anonymous Author}"

        blocks: list[str] = []
        for i, author in enumerate(doc.authors[:6]):
            name = escape_latex(author.name)
            aff = escape_latex(author.affiliation) if author.affiliation else ""
            email = escape_latex(author.email) if author.email else ""
            block = f"\\IEEEauthorblockN{{{name}}}"
            if aff:
                block += f"\\\\\n\\IEEEauthorblockA{{{aff}"
                if email:
                    block += f"\\\\\nEmail: {email}"
                block += "}"
            elif email:
                block += f"\\\\\n\\IEEEauthorblockA{{Email: {email}}}"
            blocks.append(block)

        if len(doc.authors) > 6:
            blocks.append(
                r"\IEEEauthorblockN{\textit{et al.}}"
            )
        return "\n\\and\n".join(blocks)
