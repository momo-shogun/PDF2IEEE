#!/usr/bin/env python3
"""
IEEE Paper Converter — CLI entry point.

Usage:
    python run.py input/sample.txt
    python run.py input/paper.docx -o output/my_paper.pdf
    python run.py input/paper.pdf --ai --tex-only
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure project root is on sys.path
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.main import convert
from src.utils.config import load_config
from src.utils.latex_check import check_latex_environment, latex_install_instructions
from src.utils.terminal import Colors, print_error, print_info


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Convert DOCX/TXT/PDF research documents to IEEE conference PDFs.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py input/sample.txt
  python run.py input/thesis.docx -o output/final_ieee_paper.pdf
  python run.py input/report.pdf --ai
  python run.py input/draft.txt --tex-only
  python run.py --check-latex
        """,
    )
    parser.add_argument(
        "input",
        nargs="?",
        type=Path,
        help="Input file (.docx, .txt, .pdf)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output PDF path (default: output/final_ieee_paper.pdf)",
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=None,
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--ai",
        action="store_true",
        help="Enable Ollama AI enhancement",
    )
    parser.add_argument(
        "--tex-only",
        action="store_true",
        help="Generate LaTeX only; skip PDF compilation",
    )
    parser.add_argument(
        "--stem",
        type=str,
        default=None,
        help="LaTeX file stem name",
    )
    parser.add_argument(
        "--check-latex",
        action="store_true",
        help="Check LaTeX installation and exit",
    )
    parser.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Minimal terminal output",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.check_latex:
        env = check_latex_environment()
        print(latex_install_instructions(env))
        return 0 if env.pdflatex else 1

    if not args.input:
        parser.print_help()
        return 1

    cfg = load_config(args.config)
    if args.verbose:
        cfg.log_level = "DEBUG"

    input_path = args.input
    if not input_path.is_absolute():
        candidate = _ROOT / input_path
        if candidate.exists():
            input_path = candidate

    print(Colors.info("IEEE Paper Converter"))
    print_info(f"Input:  {input_path}")
    out = args.output or cfg.output_dir / "final_ieee_paper.pdf"
    print_info(f"Output: {out}")

    result = convert(
        input_path,
        output_pdf=out,
        config=cfg,
        use_ai=args.ai,
        skip_pdf=args.tex_only,
        stem=args.stem,
        verbose=not args.quiet,
    )

    if result.success:
        if result.latex_only:
            print_info(f"LaTeX sources: {result.main_tex}")
        else:
            print_info(f"Done: {result.output_pdf}")
        return 0

    print_error(result.error or "Conversion failed")
    return 1


if __name__ == "__main__":
    sys.exit(main())
