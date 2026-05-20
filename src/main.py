"""Core conversion pipeline: parse → format → LaTeX → PDF."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Optional

from src.ai.ollama_client import OllamaEnhancer
from src.formatter.document_model import ParsedDocument
from src.formatter.ieee_formatter import IEEEFormatter
from src.latex.compiler import LatexCompileError, LatexCompiler
from src.latex.generator import LatexGenerator
from src.parser.factory import parse_document
from src.utils.config import AppConfig, load_config
from src.utils.latex_check import check_latex_environment, latex_install_instructions
from src.utils.logging_setup import setup_logging
from src.utils.terminal import (
    print_error,
    print_info,
    print_step,
    print_success,
    print_warning,
)

logger = logging.getLogger("ieee_converter")


class ConversionResult:
    """Outcome of a full conversion run."""

    def __init__(
        self,
        success: bool,
        output_pdf: Optional[Path] = None,
        main_tex: Optional[Path] = None,
        build_dir: Optional[Path] = None,
        document: Optional[ParsedDocument] = None,
        error: Optional[str] = None,
        latex_only: bool = False,
    ) -> None:
        self.success = success
        self.output_pdf = output_pdf
        self.main_tex = main_tex
        self.build_dir = build_dir
        self.document = document
        self.error = error
        self.latex_only = latex_only


def convert(
    input_path: Path,
    output_pdf: Optional[Path] = None,
    config: Optional[AppConfig] = None,
    *,
    use_ai: Optional[bool] = None,
    skip_pdf: bool = False,
    stem: Optional[str] = None,
    verbose: bool = True,
) -> ConversionResult:
    """
    Full pipeline: parse input, format for IEEE, generate LaTeX, compile PDF.

    Args:
        input_path: DOCX, TXT, or PDF file.
        output_pdf: Destination PDF (default: output/final_ieee_paper.pdf).
        config: Application config (loads config.yaml if None).
        use_ai: Override AI enabled flag.
        skip_pdf: Generate LaTeX only without compiling.
        stem: LaTeX file stem (default: input stem).
        verbose: Print colored progress to stderr.
    """
    cfg = config or load_config()
    setup_logging(cfg.log_level, cfg.log_file)

    input_path = input_path.resolve()
    if use_ai is not None:
        cfg.ai_enabled = use_ai

    if output_pdf is None:
        output_pdf = cfg.output_dir / "final_ieee_paper.pdf"
    else:
        output_pdf = output_pdf.resolve()

    stem = stem or input_path.stem
    build_dir = cfg.build_dir / stem
    build_dir.mkdir(parents=True, exist_ok=True)

    latex_env = check_latex_environment()
    if not skip_pdf and not latex_env.pdflatex:
        print_warning("LaTeX not installed — will generate .tex only", verbose)
        print_info(latex_install_instructions(latex_env), verbose)
        skip_pdf = True

    try:
        print_step(f"Parsing {input_path.name}", verbose)
        doc = parse_document(input_path)
        title_preview = doc.title if len(doc.title) <= 60 else doc.title[:60] + "..."
        print_success(f"Parsed: title='{title_preview}'", verbose)

        print_step("Applying IEEE formatting", verbose)
        formatter = IEEEFormatter()
        doc = formatter.format(doc)

        if cfg.ai_enabled:
            print_step("AI enhancement (Ollama)", verbose)
            enhancer = OllamaEnhancer(cfg)
            doc = enhancer.enhance(doc)

        print_step("Generating LaTeX", verbose)
        generator = LatexGenerator(cfg)
        main_tex, bib_path = generator.generate(doc, build_dir, stem=stem)
        print_success(f"LaTeX: {main_tex}", verbose)

        if skip_pdf:
            return ConversionResult(
                success=True,
                main_tex=main_tex,
                build_dir=build_dir,
                document=doc,
                latex_only=True,
            )

        print_step("Compiling PDF (pdflatex + bibtex)", verbose)
        compiler = LatexCompiler(cfg)
        pdf_path = compiler.compile(main_tex, output_pdf=output_pdf)
        print_success(f"PDF: {pdf_path}", verbose)

        # Copy artifacts to output for inspection
        for ext in (".tex", ".bib", ".log"):
            src = build_dir / f"{stem}{ext}" if ext != ".bib" else build_dir / "references.bib"
            if src.exists() and ext == ".tex":
                shutil.copy2(src, cfg.output_dir / f"{stem}.tex")
            elif src.exists() and ext == ".bib":
                shutil.copy2(src, cfg.output_dir / "references.bib")

        return ConversionResult(
            success=True,
            output_pdf=pdf_path,
            main_tex=main_tex,
            build_dir=build_dir,
            document=doc,
        )

    except FileNotFoundError as exc:
        print_error(str(exc), verbose)
        return ConversionResult(success=False, error=str(exc))
    except ValueError as exc:
        print_error(str(exc), verbose)
        return ConversionResult(success=False, error=str(exc))
    except LatexCompileError as exc:
        print_error(str(exc), verbose)
        return ConversionResult(success=False, error=str(exc))
    except Exception as exc:
        logger.exception("Conversion failed")
        print_error(f"Unexpected error: {exc}", verbose)
        return ConversionResult(success=False, error=str(exc))
