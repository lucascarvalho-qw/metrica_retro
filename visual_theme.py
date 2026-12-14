"""Tema visual opcional da dashboard, sem alterar dados ou regras."""
from pathlib import Path
from html import escape
import re
import streamlit as st


def apply_theme():
    css = Path(__file__).with_name("visual_theme.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_hero(source, count):
    title = escape(source.replace("??", "").strip())
    st.markdown(
        '<div class="dash-hero">'
        '<div class="dash-hero-kicker">MILVUS / QUALITY INTELLIGENCE</div>'
        '<div class="dash-hero-line"><div>'
        '<h1>Qualidade em foco.</h1>'
        '<p>Uma leitura clara dos sinais da sprint, dos bugs à evolução do produto.</p>'
        '</div><div class="dash-hero-count">'
        f'<strong>{count:,}</strong><span>itens na fonte</span></div></div>'
        f'<div class="dash-hero-source"><span class="dash-pulse"></span>{title}</div>'
        '</div>', unsafe_allow_html=True
    )


def render_section(title):
    clean = re.sub(r'^[^\wÀ-ÿ]+', '', title).strip()
    st.markdown(
        '<div class="dash-section"><span class="dash-section-mark"></span>'
        f'<h2>{escape(clean)}</h2></div>', unsafe_allow_html=True
    )


def style_chart(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "DM Sans, sans-serif", "color": "#263b50"},
        title_font={"family": "Manrope, sans-serif", "size": 16, "color": "#182c43"},
        margin={"l": 25, "r": 24, "t": 64, "b": 35},
        colorway=["#19ad9e", "#345de3", "#f3a44c", "#7756d9", "#e36d78"],
        legend={"bgcolor": "rgba(0,0,0,0)"},
    )
