"""Load and validate application configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml


def _project_root() -> Path:
    """Resolve project root (directory containing config.yaml)."""
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        if (parent / "config.yaml").exists():
            return parent
    return Path.cwd()


@dataclass
class AppConfig:
    """Runtime configuration."""

    root: Path
    input_dir: Path
    output_dir: Path
    templates_dir: Path
    build_dir: Path
    document_class: str = "IEEEtran"
    class_options: list[str] = field(default_factory=lambda: ["conference"])
    compiler: str = "pdflatex"
    use_bibtex: bool = True
    compile_passes: int = 2
    log_level: str = "INFO"
    color_logs: bool = True
    log_file: Optional[Path] = None
    ai_enabled: bool = False
    ai_provider: str = "ollama"
    ai_base_url: str = "http://localhost:11434"
    ai_model: str = "mistral"
    ai_timeout: int = 120
    ai_features: dict[str, bool] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, root: Path, data: dict[str, Any]) -> AppConfig:
        paths = data.get("paths", {})
        latex = data.get("latex", {})
        logging_cfg = data.get("logging", {})
        ai = data.get("ai", {})

        return cls(
            root=root,
            input_dir=root / paths.get("input_dir", "input"),
            output_dir=root / paths.get("output_dir", "output"),
            templates_dir=root / paths.get("templates_dir", "templates"),
            build_dir=root / paths.get("build_dir", "output/build"),
            document_class=latex.get("document_class", "IEEEtran"),
            class_options=list(latex.get("class_options", ["conference"])),
            compiler=latex.get("compiler", "pdflatex"),
            use_bibtex=bool(latex.get("bibtex", True)),
            compile_passes=int(latex.get("compile_passes", 2)),
            log_level=str(logging_cfg.get("level", "INFO")),
            color_logs=bool(logging_cfg.get("color", True)),
            log_file=root / logging_cfg["file"] if logging_cfg.get("file") else None,
            ai_enabled=bool(ai.get("enabled", False)),
            ai_provider=str(ai.get("provider", "ollama")),
            ai_base_url=str(ai.get("base_url", "http://localhost:11434")),
            ai_model=str(ai.get("model", "mistral")),
            ai_timeout=int(ai.get("timeout_seconds", 120)),
            ai_features=dict(ai.get("features", {})),
        )

    def ensure_dirs(self) -> None:
        """Create required directories."""
        for d in (self.input_dir, self.output_dir, self.build_dir, self.templates_dir):
            d.mkdir(parents=True, exist_ok=True)
        if self.log_file:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)


def load_config(config_path: Optional[Path] = None) -> AppConfig:
    """Load config.yaml from project root or explicit path."""
    root = _project_root()
    path = config_path or (root / "config.yaml")
    if not path.exists():
        cfg = AppConfig.from_dict(root, {})
        cfg.ensure_dirs()
        return cfg
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    cfg = AppConfig.from_dict(root, data)
    cfg.ensure_dirs()
    return cfg
