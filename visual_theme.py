"""Tema visual opcional da dashboard, sem alterar dados ou regras."""
from pathlib import Path
import streamlit as st


def apply_theme():
    css = Path(__file__).with_name("visual_theme.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
