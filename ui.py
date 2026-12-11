"""Componentes visuales compartidos de la suite Streamlit."""

from __future__ import annotations

import base64
from html import escape
from pathlib import Path

import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
LOGO_PATH = BASE_DIR / "assets" / "logo.png"


def _logo_b64() -> str:
    if not LOGO_PATH.exists():
        return ""
    return base64.b64encode(LOGO_PATH.read_bytes()).decode()


LOGO_B64 = _logo_b64()
LOGO_IMG = (
    f'<img src="data:image/png;base64,{LOGO_B64}" alt="Logo UCACUE" class="logo-img">'
    if LOGO_B64
    else '<div class="logo-fallback">UCACUE</div>'
)


def inject_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header {background: transparent !important;}

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        }

        .stApp {
            background:
                radial-gradient(circle at 15% 0%, rgba(59,130,246,0.10), transparent 32rem),
                radial-gradient(circle at 85% 10%, rgba(139,92,246,0.08), transparent 30rem),
                #0b1120;
            color: #e2e8f0;
        }

        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }

        [data-testid="stSidebar"] {
            background: #0f172a;
            border-right: 1px solid #1e293b;
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1.5rem;
        }

        /* ===== NAVBAR ===== */
        .navbar {
            background: linear-gradient(135deg, rgba(15,23,42,0.96) 0%, rgba(30,41,59,0.96) 100%);
            border: 1px solid #1e293b;
            border-radius: 16px;
            padding: 0.85rem 1.15rem;
            margin-bottom: 1.4rem;
            display: flex;
            align-items: center;
            gap: 0.85rem;
            box-shadow: 0 12px 30px rgba(0,0,0,0.25);
        }
        .navbar-brand {
            font-size: 1.05rem;
            font-weight: 800;
            color: #f8fafc;
            letter-spacing: -0.02em;
            display: flex;
            align-items: center;
            gap: 0.6rem;
        }
        .navbar-brand span { color: #60a5fa; }
        .navbar-sub {
            font-size: 0.72rem;
            color: #94a3b8;
            margin-left: auto;
            font-weight: 500;
            letter-spacing: 0.03em;
            text-align: right;
        }
        .logo-img {
            width: 38px;
            height: 38px;
            border-radius: 9px;
            object-fit: cover;
            box-shadow: 0 4px 12px rgba(0,0,0,0.45);
            background: #ffffff;
        }
        .logo-fallback {
            width: 38px; height: 38px; border-radius: 9px;
            background: #3b82f6; display: flex; align-items: center;
            justify-content: center; color: #fff; font-weight: 800; font-size: 0.7rem;
        }

        /* ===== HERO ===== */
        .hero {
            background: linear-gradient(135deg, rgba(17,24,39,0.92) 0%, rgba(15,23,42,0.92) 100%);
            border: 1px solid #1f2937;
            border-radius: 22px;
            padding: 2rem 2.2rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 18px 45px rgba(0,0,0,0.32);
            position: relative;
            overflow: hidden;
        }
        .hero::after {
            content: "";
            position: absolute;
            width: 280px; height: 280px;
            border-radius: 50%;
            background: radial-gradient(circle, rgba(59,130,246,0.18), transparent 70%);
            right: -80px; top: -120px;
        }
        .hero-kicker {
            font-size: 0.72rem;
            font-weight: 800;
            letter-spacing: 0.12em;
            text-transform: uppercase;
            color: #60a5fa;
            margin-bottom: 0.7rem;
        }
        .hero h1 {
            font-size: 2.15rem;
            font-weight: 800;
            color: #f8fafc;
            margin: 0 0 0.7rem 0;
            letter-spacing: -0.03em;
            line-height: 1.1;
        }
        .hero h1 .accent {
            background: linear-gradient(90deg, #60a5fa, #a78bfa);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .hero p {
            font-size: 0.98rem;
            color: #cbd5e1;
            margin: 0;
            line-height: 1.65;
            max-width: 900px;
        }
        .hero-formula {
            display: inline-block;
            margin-top: 1rem;
            background: #0b1120;
            border: 1px solid #334155;
            border-radius: 10px;
            padding: 0.55rem 0.85rem;
            color: #93c5fd;
            font-family: "DejaVu Sans Mono", monospace;
            font-size: 0.85rem;
        }
        .hero-meta {
            margin-top: 1.1rem;
            font-size: 0.74rem;
            color: #64748b;
            letter-spacing: 0.02em;
        }

        /* ===== CARDS ===== */
        .card {
            background: #111827;
            border-radius: 16px;
            padding: 1.5rem 1.4rem;
            box-shadow: 0 8px 24px rgba(0,0,0,0.22);
            border: 1px solid #1f2937;
            margin-bottom: 1.25rem;
        }
        .card-title {
            font-size: 0.76rem;
            font-weight: 800;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: #94a3b8;
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }
        .card-title-icon { font-size: 1rem; }

        /* ===== BADGES ===== */
        .badge {
            display: inline-flex; align-items: center; gap: 0.4rem;
            padding: 0.32rem 0.9rem; border-radius: 999px;
            font-size: 0.72rem; font-weight: 800;
            text-transform: uppercase; letter-spacing: 0.05em;
        }
        .badge-ok {
            background: rgba(6,78,59,0.75); color: #34d399;
            border: 1px solid #10b981;
            box-shadow: 0 0 18px rgba(16,185,129,0.18);
        }
        .badge-ko {
            background: rgba(127,29,29,0.75); color: #f87171;
            border: 1px solid #ef4444;
            box-shadow: 0 0 18px rgba(239,68,68,0.15);
        }
        .badge-warn {
            background: rgba(120,53,15,0.75); color: #fbbf24;
            border: 1px solid #f59e0b;
        }
        .badge-info {
            background: rgba(30,58,138,0.65); color: #93c5fd;
            border: 1px solid #3b82f6;
        }

        /* ===== METRIC GRID ===== */
        .metric-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 0.85rem;
            margin-bottom: 0.5rem;
        }
        .metric {
            background: linear-gradient(180deg, #111827 0%, #0f172a 100%);
            border: 1px solid #1f2937;
            border-radius: 14px;
            padding: 1.1rem 0.9rem;
            text-align: center;
            position: relative;
            overflow: hidden;
        }
        .metric::before {
            content: "";
            position: absolute; top: 0; left: 0; right: 0; height: 3px;
            background: linear-gradient(90deg, #3b82f6, #8b5cf6);
        }
        .metric-label {
            font-size: 0.66rem; font-weight: 700; color: #64748b;
            text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 0.45rem;
        }
        .metric-value {
            font-size: 1.55rem; font-weight: 800; color: #f8fafc; line-height: 1.1;
        }
        .metric-value small { font-size: 0.8rem; color: #94a3b8; font-weight: 600; }

        /* ===== TABLES / TABS ===== */
        .stDataFrame {
            border: 1px solid #1f2937;
            border-radius: 12px;
            overflow: hidden;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
            border-bottom: 1px solid #1f2937;
        }
        .stTabs [data-baseweb="tab"] {
            background: #0f172a;
            border: 1px solid #1f2937;
            border-bottom: none;
            border-radius: 10px 10px 0 0;
            padding: 0.55rem 0.9rem;
            color: #cbd5e1;
            font-weight: 600;
            font-size: 0.82rem;
        }
        .stTabs [aria-selected="true"] {
            background: #111827;
            color: #93c5fd;
            border-color: #3b82f6;
        }

        /* ===== INPUTS / BUTTONS ===== */
        .stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] {
            background: #0f172a !important;
            color: #e2e8f0 !important;
            border-color: #334155 !important;
        }
        .stFileUploader {
            background: #0f172a;
            border: 1.5px dashed #334155;
            border-radius: 14px;
            padding: 0.4rem;
        }
        .stFileUploader:hover { border-color: #3b82f6; }
        .stDownloadButton button, .stButton button {
            background: #1d4ed8;
            color: #fff;
            border: 1px solid #2563eb;
            border-radius: 10px;
            font-weight: 700;
        }
        .stDownloadButton button:hover, .stButton button:hover {
            background: #2563eb;
            border-color: #60a5fa;
        }
        .stExpander {
            border: 1px solid #1f2937 !important;
            border-radius: 12px !important;
            background: #0f172a !important;
        }
        .stAlert { border-radius: 12px !important; border: 1px solid #334155 !important; }

        /* ===== SIDEBAR ===== */
        .side-brand {
            display: flex; align-items: center; gap: 0.7rem;
            padding: 0.2rem 0 1rem 0;
            border-bottom: 1px solid #1e293b;
            margin-bottom: 1rem;
        }
        .side-brand-text { font-weight: 800; color: #f8fafc; font-size: 0.95rem; line-height: 1.15; }
        .side-brand-text small { display: block; color: #64748b; font-size: 0.68rem; font-weight: 500; margin-top: 0.2rem; }
        .side-note {
            font-size: 0.72rem; color: #64748b; line-height: 1.5;
            padding: 0.8rem; border: 1px solid #1e293b; border-radius: 10px;
            background: #0b1120; margin-top: 1rem;
        }

        /* ===== FOOTER ===== */
        .footer {
            border-top: 1px solid #1f2937;
            padding: 1.6rem 0 0.5rem 0;
            margin-top: 2.5rem;
            color: #64748b;
            font-size: 0.72rem;
            text-align: center;
            letter-spacing: 0.03em;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def sidebar_brand() -> None:
    st.markdown(
        f"""
        <div class="side-brand">
            {LOGO_IMG}
            <div class="side-brand-text">Suite ABP<small>Vigas · Cerchas</small></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def navbar(subtitulo: str) -> None:
    st.markdown(
        f"""
        <div class="navbar">
            {LOGO_IMG}
            <div class="navbar-brand">Suite de Análisis <span>Estructural Plano</span></div>
            <div class="navbar-sub">{escape(subtitulo)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def hero(kicker: str, titulo: str, acento: str, descripcion: str, formula: str) -> None:
    st.markdown(
        f"""
        <div class="hero">
            <div class="hero-kicker">{escape(kicker)}</div>
            <h1>{escape(titulo)} <span class="accent">{escape(acento)}</span></h1>
            <p>{escape(descripcion)}</p>
            <div class="hero-formula">{escape(formula)}</div>
            <div class="hero-meta">Universidad Católica de Cuenca · Ingeniería Civil · Programación Orientada al Cálculo Científico</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def badge(texto: str, tipo: str = "ok") -> str:
    clase = {"ok": "badge-ok", "ko": "badge-ko", "warn": "badge-warn", "info": "badge-info"}.get(tipo, "badge-info")
    return f'<span class="badge {clase}">{escape(texto)}</span>'


def metric_grid(items) -> None:
    celdas = []
    for etiqueta, valor, color in items:
        estilo = f' style="color:{color};"' if color else ""
        celdas.append(
            f'<div class="metric"><div class="metric-label">{escape(str(etiqueta))}</div>'
            f'<div class="metric-value"{estilo}>{valor}</div></div>'
        )
    st.markdown('<div class="metric-grid">' + "".join(celdas) + "</div>", unsafe_allow_html=True)


def card_title(icono: str, texto: str) -> None:
    st.markdown(
        f'<div class="card-title"><span class="card-title-icon">{icono}</span>{escape(texto)}</div>',
        unsafe_allow_html=True,
    )


def error_card(titulo: str, detalle: str) -> None:
    st.markdown(
        f"""
        <div class="card" style="border-color:#7f1d1d;">
            <div style="margin-bottom:0.7rem;">{badge("PARADA DE CÁLCULO", "ko")}</div>
            <div style="font-weight:800;color:#fecaca;margin-bottom:0.4rem;">{escape(titulo)}</div>
            <div style="font-size:0.9rem;color:#cbd5e1;line-height:1.6;">{escape(detalle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def footer() -> None:
    st.markdown(
        '<div class="footer">Proyecto ABP · Suite de Análisis Estructural Plano · Fase 1 y Fase 2 · UCACUE</div>',
        unsafe_allow_html=True,
    )
