"""Detect LaTeX / Pandoc installation across platforms."""

from __future__ import annotations

import platform
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LatexEnvironment:
    """Status of external tools required for PDF generation."""

    pdflatex: bool = False
    bibtex: bool = False
    pandoc: bool = False
    pdflatex_path: Optional[str] = None
    bibtex_path: Optional[str] = None
    pandoc_path: Optional[str] = None
    platform: str = field(default_factory=platform.system)

    @property
    def ready_for_pdf(self) -> bool:
        return self.pdflatex

    @property
    def ready_full(self) -> bool:
        return self.pdflatex and self.bibtex


def _which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)


def check_latex_environment() -> LatexEnvironment:
    """Check availability of pdflatex, bibtex, and pandoc."""
    env = LatexEnvironment()
    env.pdflatex_path = _which("pdflatex")
    env.bibtex_path = _which("bibtex")
    env.pandoc_path = _which("pandoc")
    env.pdflatex = env.pdflatex_path is not None
    env.bibtex = env.bibtex_path is not None
    env.pandoc = env.pandoc_path is not None
    return env


def latex_install_instructions(env: Optional[LatexEnvironment] = None) -> str:
    """Return platform-specific install instructions."""
    env = env or check_latex_environment()
    system = env.platform.lower()

    lines = [
        "LaTeX toolchain is required to generate IEEE PDF output.",
        "",
    ]

    if system == "darwin":
        lines.extend(
            [
                "macOS:",
                "  brew install --cask mactex-no-gui",
                "  # or full: brew install --cask mactex",
                "  # then restart terminal and verify: pdflatex --version",
                "",
                "Optional Pandoc:",
                "  brew install pandoc",
            ]
        )
    elif system == "linux":
        lines.extend(
            [
                "Linux (Debian/Ubuntu):",
                "  sudo apt-get update",
                "  sudo apt-get install -y texlive-latex-extra texlive-fonts-recommended",
                "  sudo apt-get install -y texlive-publishers bibtex-extra",
                "",
                "Linux (Fedora):",
                "  sudo dnf install texlive-scheme-medium",
                "",
                "Optional Pandoc:",
                "  sudo apt-get install pandoc",
            ]
        )
    elif system == "windows":
        lines.extend(
            [
                "Windows:",
                "  Install MiKTeX: https://miktex.org/download",
                "  or TeX Live: https://tug.org/texlive/acquire-netinstall.html",
                "  Add MiKTeX/TeX Live bin folder to PATH",
                "",
                "Optional Pandoc:",
                "  winget install JohnMacFarlane.Pandoc",
            ]
        )
    else:
        lines.append("Install TeX Live or MiKTeX and ensure pdflatex is on PATH.")

    if not env.pdflatex:
        lines.append("")
        lines.append("Status: pdflatex NOT FOUND")
    else:
        lines.append("")
        lines.append(f"Status: pdflatex found at {env.pdflatex_path}")

    if not env.bibtex:
        lines.append("Status: bibtex NOT FOUND (references may use manual thebibliography)")
    else:
        lines.append(f"Status: bibtex found at {env.bibtex_path}")

    return "\n".join(lines)


def verify_pdflatex_runs() -> bool:
    """Run pdflatex --version to confirm it executes."""
    path = shutil.which("pdflatex")
    if not path:
        return False
    try:
        subprocess.run(
            [path, "--version"],
            capture_output=True,
            timeout=15,
            check=False,
        )
        return True
    except (OSError, subprocess.TimeoutExpired):
        return False
