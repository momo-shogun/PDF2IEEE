"""Compile LaTeX to PDF using pdflatex and bibtex."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from src.utils.config import AppConfig
from src.utils.latex_check import check_latex_environment, latex_install_instructions

logger = logging.getLogger("ieee_converter.latex.compiler")


class LatexCompileError(RuntimeError):
    """Raised when LaTeX compilation fails."""


class LatexCompiler:
    """Run pdflatex/bibtex in the build directory."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.env = check_latex_environment()

    def compile(
        self,
        main_tex: Path,
        output_pdf: Optional[Path] = None,
    ) -> Path:
        """
        Compile main.tex to PDF.
        Returns path to generated PDF.
        """
        if not self.env.pdflatex:
            raise LatexCompileError(
                "pdflatex not found.\n\n" + latex_install_instructions(self.env)
            )

        build_dir = main_tex.parent
        stem = main_tex.stem
        compiler = self.config.compiler
        passes = max(1, self.config.compile_passes)

        log_output = self._run(compiler, ["-interaction=nonstopmode", f"{stem}.tex"], build_dir)

        # Only run BibTeX when the .tex actually references a .bib (avoids exit code 2 noise).
        aux_path = build_dir / f"{stem}.aux"
        run_bibtex = False
        if self.config.use_bibtex and self.env.bibtex and aux_path.exists():
            aux_t = aux_path.read_text(encoding="utf-8", errors="replace")
            if "\\bibdata{" in aux_t and "\\bibstyle{" in aux_t:
                run_bibtex = True
        if run_bibtex:
            self._run("bibtex", [stem], build_dir)
            passes += 1

        for i in range(1, passes):
            log_output = self._run(
                compiler, ["-interaction=nonstopmode", f"{stem}.tex"], build_dir
            )

        pdf_path = build_dir / f"{stem}.pdf"
        if not pdf_path.exists():
            log_tail = "\n".join(log_output.splitlines()[-40:])
            raise LatexCompileError(
                f"PDF was not created at {pdf_path}. Last log output:\n{log_tail}"
            )

        if output_pdf:
            output_pdf.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(pdf_path, output_pdf)
            logger.info("Copied PDF to %s", output_pdf)
            return output_pdf

        return pdf_path

    @staticmethod
    def _run(cmd: str, args: list[str], cwd: Path) -> str:
        executable = shutil.which(cmd)
        if not executable:
            raise LatexCompileError(f"Command not found: {cmd}")
        logger.info("Running: %s %s (cwd=%s)", cmd, " ".join(args), cwd)
        try:
            result = subprocess.run(
                [executable, *args],
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise LatexCompileError(f"{cmd} timed out") from exc

        combined = (result.stdout or "") + (result.stderr or "")
        log_path = cwd / f"{cmd}.log"
        log_path.write_text(combined, encoding="utf-8")

        if result.returncode != 0:
            logger.warning("%s returned %s", cmd, result.returncode)
        return combined
