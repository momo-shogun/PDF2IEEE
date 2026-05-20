# IEEE Paper Converter

Production-grade Python tool that converts thesis-style papers, reports, DOCX, TXT, and PDF documents into **IEEE conference format PDFs** using `IEEEtran`, Pandoc-compatible workflows, and automated LaTeX compilation.

## Features

| Feature | Description |
|--------|-------------|
| **Input formats** | `.docx`, `.txt`, `.md`, `.pdf` |
| **Section detection** | Title, authors, abstract, keywords, intro, methods, results, conclusion, references |
| **IEEE output** | Two-column `IEEEtran` conference layout, compact typography |
| **LaTeX artifacts** | `main.tex`, `references.bib`, compiled PDF |
| **Cross-platform** | Windows, Linux, macOS with LaTeX install detection |
| **Optional AI** | Ollama (Mistral, DeepSeek, etc.) for section correction & citations |
| **Streamlit GUI** | Drag-and-drop upload, PDF preview, download |

## Requirements

- **Python 3.11+** recommended (3.9+ supported)
- **LaTeX** with `pdflatex` and `bibtex` (TeX Live or MiKTeX)
- **IEEEtran** (included in `texlive-publishers` / TeX Live full)
- Optional: **Pandoc** (not required for core pipeline)
- Optional: **Ollama** for AI features

## Quick Start

```bash
# Clone / enter project
cd pdfToResearchPaper

# Virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Check LaTeX
python run.py --check-latex

# Convert sample paper (LaTeX-only if pdflatex missing)
python run.py input/sample.txt

# Full PDF output
python run.py input/sample.txt -o output/final_ieee_paper.pdf
```

## CLI Usage

```bash
python run.py <input_file> [options]

Options:
  -o, --output PATH     Output PDF path
  --ai                  Enable Ollama enhancement
  --tex-only            Generate LaTeX without compiling PDF
  --stem NAME           LaTeX file stem
  --check-latex         Show LaTeX install status
  -q, --quiet           Less terminal output
  -v, --verbose         Debug logging
```

### Examples

```bash
python run.py input/thesis.docx
python run.py input/report.pdf -o output/ieee_paper.pdf
python run.py input/notes.txt --ai --tex-only
```

## Streamlit GUI

```bash
pip install streamlit
streamlit run streamlit_app.py
```

Open the local URL, upload a document, and download the IEEE PDF.

## Project Structure

```
pdfToResearchPaper/
├── input/              # Place source documents here
├── output/             # Generated PDFs and logs
├── templates/          # Jinja2 LaTeX templates (IEEEtran)
├── src/
│   ├── parser/         # DOCX, TXT, PDF extraction
│   ├── formatter/      # Section detection & IEEE rules
│   ├── latex/          # LaTeX generation & compilation
│   ├── ai/             # Optional Ollama integration
│   ├── utils/          # Config, logging, LaTeX checks
│   └── main.py         # Conversion pipeline
├── config.yaml         # Application settings
├── run.py              # CLI entry point
├── streamlit_app.py    # Web UI
└── requirements.txt
```

## LaTeX Installation

### macOS

```bash
brew install --cask mactex-no-gui
# Restart terminal
pdflatex --version
```

### Linux (Ubuntu/Debian)

```bash
sudo apt-get update
sudo apt-get install -y texlive-latex-extra texlive-fonts-recommended texlive-publishers
```

### Windows

Install [MiKTeX](https://miktex.org/download) or [TeX Live](https://tug.org/texlive/) and add `pdflatex` to your PATH.

Run `python run.py --check-latex` for platform-specific guidance.

## Configuration

Edit `config.yaml`:

```yaml
paths:
  input_dir: input
  output_dir: output

ai:
  enabled: false
  base_url: http://localhost:11434
  model: mistral
```

Enable AI via CLI: `python run.py input/sample.txt --ai`

## How It Works

1. **Parse** — Extract text and structure from DOCX/TXT/PDF.
2. **Detect sections** — Regex + heuristics identify IEEE sections.
3. **Format** — Apply IEEE ordering, abstract limits, keyword normalization.
4. **Generate LaTeX** — Jinja2 renders `IEEEtran` `main.tex` and `references.bib`.
5. **Compile** — `pdflatex` + `bibtex` produce the final two-column PDF.

## Output

| Artifact | Location |
|----------|----------|
| Final PDF | `output/final_ieee_paper.pdf` (default) |
| LaTeX build | `output/build/<stem>/` |
| Log file | `output/converter.log` |

## Advanced / Optional AI

With [Ollama](https://ollama.ai) running locally:

```bash
ollama pull mistral
python run.py input/sample.txt --ai
```

Features (in `config.yaml` → `ai.features`):

- Section title correction
- Abstract rewriting
- Grammar cleanup
- Citation normalization

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `pdflatex not found` | Install TeX Live; run `--check-latex` |
| Empty PDF text | PDF may be scanned; OCR not included |
| Missing `IEEEtran.cls` | Install `texlive-publishers` |
| BibTeX warnings | Use `--tex-only` and inspect `output/build/` logs |

## License

MIT — use freely for research and education.
