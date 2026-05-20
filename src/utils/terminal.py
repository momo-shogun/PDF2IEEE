"""Colored terminal output for CLI progress."""

from __future__ import annotations

import sys
from typing import Optional

try:
    from colorama import Fore, Style, init as colorama_init

    colorama_init(autoreset=True)
    _HAS_COLORAMA = True
except ImportError:
    _HAS_COLORAMA = False


class Colors:
    """ANSI color helpers with fallback when colorama is missing."""

    @staticmethod
    def _c(code: str, text: str) -> str:
        if not _HAS_COLORAMA:
            return text
        return f"{code}{text}{Style.RESET_ALL}"

    @classmethod
    def success(cls, text: str) -> str:
        return cls._c(getattr(Fore, "GREEN", ""), text) if _HAS_COLORAMA else text

    @classmethod
    def error(cls, text: str) -> str:
        return cls._c(getattr(Fore, "RED", ""), text) if _HAS_COLORAMA else text

    @classmethod
    def warning(cls, text: str) -> str:
        return cls._c(getattr(Fore, "YELLOW", ""), text) if _HAS_COLORAMA else text

    @classmethod
    def info(cls, text: str) -> str:
        return cls._c(getattr(Fore, "CYAN", ""), text) if _HAS_COLORAMA else text

    @classmethod
    def step(cls, text: str) -> str:
        return cls._c(getattr(Fore, "MAGENTA", ""), text) if _HAS_COLORAMA else text


def print_step(message: str, enabled: bool = True) -> None:
    if enabled:
        print(Colors.step(f"▸ {message}"), file=sys.stderr)


def print_success(message: str, enabled: bool = True) -> None:
    if enabled:
        print(Colors.success(f"✓ {message}"), file=sys.stderr)


def print_error(message: str, enabled: bool = True) -> None:
    if enabled:
        print(Colors.error(f"✗ {message}"), file=sys.stderr)


def print_warning(message: str, enabled: bool = True) -> None:
    if enabled:
        print(Colors.warning(f"! {message}"), file=sys.stderr)


def print_info(message: str, enabled: bool = True) -> None:
    if enabled:
        print(Colors.info(f"  {message}"), file=sys.stderr)
