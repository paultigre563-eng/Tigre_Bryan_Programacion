"""Suite ABP: Fase 1 (vigas) y Fase 2 (cerchas) en una sola interfaz Streamlit."""

from __future__ import annotations

import streamlit as st

from ui import footer, inject_css, navbar, sidebar_brand
from views import cerchas, vigas

st.set_page_config(
    page_title="Suite ABP · Vigas y Cerchas",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

with st.sidebar:
    sidebar_brand()
    modulo = st.radio(
        "Módulo de análisis",
        ["Fase 1 · Vigas", "Fase 2 · Cerchas"],
        index=1,
        label_visibility="collapsed",
    )
    st.markdown(
        """
        <div class="side-note">
            <b style="color:#cbd5e1;">Entrada obligatoria</b><br>
            La aplicación solo calcula con el archivo <code>.txt</code> que subas.
            Descarga los ejemplos desde cada módulo.<br><br>
            <b style="color:#cbd5e1;">Convención</b><br>
            X → derecha · Y ↑ · momentos antihorarios (+).<br>
            Tracción (+) · compresión (−).
        </div>
        """,
        unsafe_allow_html=True,
    )

if modulo.startswith("Fase 1"):
    navbar("Fase 1 · Reacciones en vigas")
    vigas.render()
else:
    navbar("Fase 2 · Análisis matricial de cerchas")
    cerchas.render()

footer()
