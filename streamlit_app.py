#!/usr/bin/env python3
"""
Streamlit GUI for IEEE Paper Converter.

Run: streamlit run streamlit_app.py
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import streamlit as st

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.main import convert
from src.utils.config import load_config
from src.utils.latex_check import check_latex_environment, latex_install_instructions

st.set_page_config(
    page_title="IEEE Paper Converter",
    page_icon="📄",
    layout="wide",
    initial_sidebar_expanded=True,
)

# Custom styling
st.markdown(
    """
    <style>
    .main-header { font-size: 2rem; font-weight: 700; color: #1a1a2e; }
    .sub-header { color: #4a4a6a; margin-bottom: 1.5rem; }
    .stDownloadButton button { width: 100%; }
    div[data-testid="stFileUploader"] {
        border: 2px dashed #4f46e5;
        border-radius: 12px;
        padding: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown('<p class="main-header">IEEE Conference Paper Converter</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="sub-header">Upload DOCX, TXT, or PDF — get a two-column IEEE conference PDF.</p>',
    unsafe_allow_html=True,
)

cfg = load_config()
latex_env = check_latex_environment()

with st.sidebar:
    st.header("Settings")
    use_ai = st.checkbox("AI enhancement (Ollama)", value=False)
    tex_only = st.checkbox("LaTeX only (skip PDF)", value=not latex_env.pdflatex)
    output_name = st.text_input("Output filename", value="final_ieee_paper.pdf")

    st.divider()
    st.subheader("LaTeX Status")
    if latex_env.pdflatex:
        st.success("pdflatex found")
    else:
        st.error("pdflatex not found")
        with st.expander("Install instructions"):
            st.code(latex_install_instructions(latex_env))

col_upload, col_preview = st.columns([1, 1])

with col_upload:
    st.subheader("Upload document")
    uploaded = st.file_uploader(
        "Drag and drop or browse",
        type=["docx", "txt", "md", "pdf"],
        help="Supported: .docx, .txt, .md, .pdf",
    )

    convert_btn = st.button("Convert to IEEE PDF", type="primary", use_container_width=True)

with col_preview:
    st.subheader("Preview")

    if "result_pdf" in st.session_state and st.session_state.result_pdf:
        pdf_bytes = st.session_state.result_pdf
        st.pdf(pdf_bytes)
    elif "result_tex" in st.session_state and st.session_state.result_tex:
        st.code(st.session_state.result_tex[:8000], language="latex")
    else:
        st.info("Upload a file and click Convert to see the IEEE PDF preview.")

if convert_btn and uploaded:
    suffix = Path(uploaded.name).suffix.lower()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp) / uploaded.name
        tmp_path.write_bytes(uploaded.getvalue())

        out_pdf = Path(tmp) / output_name
        progress = st.progress(0, text="Parsing document...")
        progress.progress(25, text="Formatting for IEEE...")

        result = convert(
            tmp_path,
            output_pdf=out_pdf,
            config=cfg,
            use_ai=use_ai,
            skip_pdf=tex_only,
            verbose=False,
        )

        progress.progress(100, text="Done")

        if result.success:
            st.session_state.pop("result_tex", None)
            st.session_state.pop("result_pdf", None)

            if result.latex_only and result.main_tex:
                tex = result.main_tex.read_text(encoding="utf-8")
                st.session_state.result_tex = tex
                st.success("LaTeX generated (PDF compilation skipped).")
                st.download_button(
                    "Download main.tex",
                    data=tex,
                    file_name=f"{tmp_path.stem}.tex",
                    mime="application/x-tex",
                    use_container_width=True,
                )
            elif result.output_pdf and result.output_pdf.exists():
                pdf_bytes = result.output_pdf.read_bytes()
                st.session_state.result_pdf = pdf_bytes
                st.success("IEEE PDF ready!")
                st.download_button(
                    "Download IEEE PDF",
                    data=pdf_bytes,
                    file_name=output_name,
                    mime="application/pdf",
                    use_container_width=True,
                )
                if result.main_tex:
                    st.download_button(
                        "Download LaTeX source",
                        data=result.main_tex.read_text(encoding="utf-8"),
                        file_name=f"{tmp_path.stem}.tex",
                        mime="application/x-tex",
                        use_container_width=True,
                    )
            st.rerun()
        else:
            st.error(result.error or "Conversion failed")

elif convert_btn:
    st.warning("Please upload a document first.")
