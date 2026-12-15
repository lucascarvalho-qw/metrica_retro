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
        '<span>INDICADORES DE QUALIDADE</span></div>', unsafe_allow_html=True
    )


def render_hero(source):
    title = escape(
        source.replace("Dashboard Retrospective: ", "Fonte: ")
        .replace("Dados para Retro", "dados da retrospectiva")
        .replace("??", "").strip()
    )
    st.markdown(
        '<div class="dash-hero">'
        f'<div class="dash-brand-row"><img src="{MILVUS_LOGO}" alt="Milvus">'
        '<span>QUALIDADE <b>•</b> RETROSPECTIVA</span></div>'
        '<div class="dash-hero-line"><div>'
        '<h1>Qualidade em foco.</h1>'
        '<p>Indicadores e tendências para a retrospectiva da sprint.</p>'
        '</div></div>'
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
        paper_bgcolor="#171b2c",
        plot_bgcolor="#171b2c",
        font={"family": "DM Sans, sans-serif", "color": "#edf0ff"},
        title_font={"family": "Manrope, sans-serif", "size": 16, "color": "#f4f1ff"},
        margin={"l": 28, "r": 28, "t": 42, "b": 58 if pie_chart else 30},
        colorway=["#7147dc", "#9b6df0", "#3b7fd5", "#ed9a68", "#db618c"],
        legend={"bgcolor": "#171b2c", "font": {"color": "#edf0ff"},
                "orientation": "h" if pie_chart else "v",
                "x": 0, "y": -.12 if pie_chart else 1},
        height=320 if pie_chart else 360,
        autosize=True,
    )
    if pie_chart:
        fig.update_traces(textinfo="percent", textposition="outside",
                          textfont={"color": "#f4f1ff", "size": 13}, automargin=True,
                          selector={"type": "pie"})
    fig.update_xaxes(color="#d3d9ed", gridcolor="#343b55", zerolinecolor="#343b55")
    fig.update_yaxes(color="#d3d9ed", gridcolor="#343b55", zerolinecolor="#343b55", automargin=True)
    fig.update_traces(marker_line_color="#171b2c", selector={"type": "bar"})
