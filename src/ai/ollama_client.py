"""Ollama local LLM integration for section correction and cleanup."""

from __future__ import annotations

import json
import logging
import re
from typing import Optional

from src.formatter.document_model import ParsedDocument, Section, SectionType
from src.utils.config import AppConfig

logger = logging.getLogger("ieee_converter.ai")


class OllamaEnhancer:
    """Enhance parsed documents using a local Ollama model."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.base_url = config.ai_base_url.rstrip("/")
        self.model = config.ai_model
        self.timeout = config.ai_timeout
        self.features = config.ai_features

    def available(self) -> bool:
        try:
            import httpx

            r = httpx.get(f"{self.base_url}/api/tags", timeout=5.0)
            return r.status_code == 200
        except Exception:
            return False

    def enhance(self, doc: ParsedDocument) -> ParsedDocument:
        """Apply enabled AI features to document."""
        if not self.config.ai_enabled:
            return doc
        if not self.available():
            logger.warning("Ollama not reachable at %s; skipping AI enhancement", self.base_url)
            return doc

        if self.features.get("section_correction", True):
            doc = self._correct_sections(doc)
        if self.features.get("abstract_rewrite", False) and doc.abstract:
            doc.abstract = self._rewrite_abstract(doc.abstract)
        if self.features.get("grammar_cleanup", False):
            doc = self._grammar_cleanup(doc)
        if self.features.get("citation_cleanup", True) and doc.references:
            doc = self._cleanup_citations(doc)
        return doc

    def _chat(self, prompt: str, system: str = "") -> str:
        import httpx

        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system or "You are an academic writing assistant for IEEE conference papers.",
            "stream": False,
        }
        try:
            r = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=float(self.timeout),
            )
            r.raise_for_status()
            data = r.json()
            return (data.get("response") or "").strip()
        except Exception as exc:
            logger.error("Ollama request failed: %s", exc)
            return ""

    def _correct_sections(self, doc: ParsedDocument) -> ParsedDocument:
        """Suggest IEEE-standard section titles."""
        prompt = (
            "Given these section titles from a research paper, return a JSON object mapping "
            "each original title to an IEEE-style title (Introduction, Related Work, "
            "Methodology, Results, Conclusion, etc.). Only return valid JSON.\n\n"
            f"Titles: {[s.title for s in doc.sections]}"
        )
        raw = self._chat(prompt)
        mapping = self._parse_json(raw)
        if not mapping:
            return doc
        for sec in doc.sections:
            new_title = mapping.get(sec.title)
            if new_title:
                sec.title = str(new_title)
        return doc

    def _rewrite_abstract(self, abstract: str) -> str:
        prompt = (
            "Rewrite this abstract for an IEEE conference paper. Keep it under 200 words, "
            "formal tone, third person. Return only the abstract text.\n\n"
            f"{abstract}"
        )
        result = self._chat(prompt)
        return result or abstract

    def _grammar_cleanup(self, doc: ParsedDocument) -> ParsedDocument:
        for sec in doc.sections:
            if len(sec.content) > 4000:
                continue
            prompt = (
                "Fix grammar and academic style. Return only the corrected text:\n\n"
                f"{sec.content[:3000]}"
            )
            fixed = self._chat(prompt)
            if fixed:
                sec.content = fixed
        return doc

    def _cleanup_citations(self, doc: ParsedDocument) -> ParsedDocument:
        for ref in doc.references:
            prompt = (
                "Normalize this reference to IEEE style. Return only the reference line:\n\n"
                f"{ref.text}"
            )
            cleaned = self._chat(prompt)
            if cleaned:
                ref.text = cleaned
        return doc

    @staticmethod
    def _parse_json(text: str) -> dict:
        text = text.strip()
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            return {}
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return {}
