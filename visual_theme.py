"""Tema visual opcional da dashboard, sem alterar dados ou regras."""
from pathlib import Path
from html import escape
import re
import streamlit as st

MILVUS_LOGO = "https://framerusercontent.com/images/L0Go27UwqaPN1MKKsB5baltpRI.png?height=100&width=332"


def apply_theme():
    css = Path(__file__).with_name("visual_theme.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    st.sidebar.markdown(
        f'<div class="milvus-sidebar-brand"><img src="{MILVUS_LOGO}" alt="Milvus">'
        '<span>QUALITY ANALYTICS</span></div>', unsafe_allow_html=True
    )


def render_hero(source, count):
    title = escape(source.replace("??", "").strip())
    st.markdown(
        '<div class="dash-hero">'
        f'<div class="dash-brand-row"><img src="{MILVUS_LOGO}" alt="Milvus">'
        '<span>QUALITY INTELLIGENCE <b>•</b> RETROSPECTIVE</span></div>'
        '<div class="dash-hero-line"><div>'
        '<h1>Dados que movem<br>a qualidade.</h1>'
        '<p>Sprint retrospective · indicadores, tendências e decisões em um só lugar.</p>'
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
    pie_chart = any(getattr(trace, "type", None) == "pie" for trace in fig.data)
    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": "DM Sans, sans-serif", "color": "#263b50"},
        title_font={"family": "Manrope, sans-serif", "size": 16, "color": "#182c43"},
        margin={"l": 28, "r": 28, "t": 42, "b": 58 if pie_chart else 30},
        colorway=["#7147dc", "#9b6df0", "#3b7fd5", "#ed9a68", "#db618c"],
        legend={"bgcolor": "#ffffff", "orientation": "h" if pie_chart else "v",
                "x": 0, "y": -.12 if pie_chart else 1},
        height=320 if pie_chart else 360,
        autosize=True,
    )
    if pie_chart:
        fig.update_traces(textinfo="percent", textposition="outside",
                          textfont={"color": "#263b50", "size": 13}, automargin=True,
                          selector={"type": "pie"})
